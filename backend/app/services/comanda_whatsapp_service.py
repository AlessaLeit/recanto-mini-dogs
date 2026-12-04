"""
Fila e envio das comandas por WhatsApp (clientes com envio_comanda='whatsapp').

Fluxo:
- Ao fechar um pacote, a comanda entra na fila (ComandaWhatsapp).
- Se a configuração "envio automático" estiver ligada, o sistema tenta enviar
  na hora. Se falhar (WhatsApp desconectado, número inválido...), o item
  continua pendente com o motivo da falha, para ser reenviado depois.
- Com o envio automático desligado (padrão), os itens ficam pendentes até o dono
  enviá-los pela lista "Comandas para Enviar".
"""
import logging
import unicodedata
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import HTTPException
from sqlalchemy.orm import Session, joinedload

from app.models import Cachorro, ComandaWhatsapp, Pacote
from app.models.configuracao import Configuracao
from app.services import whatsapp_service

logger = logging.getLogger(__name__)

CHAVE_AUTOMATICA = "comanda_whatsapp_automatica"


# ── Configuração ──────────────────────────────────────────────────────────

def comanda_automatica(db: Session) -> bool:
    """True se as comandas de WhatsApp devem ser enviadas sozinhas ao fechar o pacote."""
    cfg = db.get(Configuracao, CHAVE_AUTOMATICA)
    return bool(cfg and cfg.valor == "1")


def definir_comanda_automatica(db: Session, ligado: bool) -> bool:
    cfg = db.get(Configuracao, CHAVE_AUTOMATICA)
    if cfg is None:
        cfg = Configuracao(chave=CHAVE_AUTOMATICA, valor="1" if ligado else "0")
        db.add(cfg)
    else:
        cfg.valor = "1" if ligado else "0"
    db.commit()
    return ligado


# ── Fila ──────────────────────────────────────────────────────────────────

def _query_pendentes(db: Session):
    return (
        db.query(ComandaWhatsapp)
        .options(
            joinedload(ComandaWhatsapp.pacote).joinedload(Pacote.cachorro).joinedload(Cachorro.cliente),
            joinedload(ComandaWhatsapp.pacote).joinedload(Pacote.agendamentos),
        )
        .join(Pacote, ComandaWhatsapp.pacote_id == Pacote.id)
        .filter(
            ComandaWhatsapp.enviado_em.is_(None),
            # Só pacotes que continuam fechados: se o dono reabriu o pacote para
            # corrigir banhos, a comanda sai da lista até ele fechar de novo.
            Pacote.fechado.is_(True),
            Pacote.ativo.is_(True),
        )
    )


def listar_pendentes(db: Session) -> List[ComandaWhatsapp]:
    """Comandas aguardando envio, mais antigas primeiro."""
    return _query_pendentes(db).order_by(ComandaWhatsapp.criado_em, ComandaWhatsapp.id).all()


def enfileirar(db: Session, pacote: Pacote) -> ComandaWhatsapp:
    """
    Põe a comanda do pacote na fila. Se já há uma pendente para o mesmo pacote
    (ex.: fechar → reabrir → fechar), reaproveita em vez de duplicar.
    """
    existente = (
        db.query(ComandaWhatsapp)
        .filter(ComandaWhatsapp.pacote_id == pacote.id, ComandaWhatsapp.enviado_em.is_(None))
        .first()
    )
    if existente:
        return existente
    item = ComandaWhatsapp(pacote_id=pacote.id)
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


def marcar_enviada(db: Session, pacote_id: int) -> None:
    """Dá baixa nas comandas pendentes do pacote (usado quando enviada pelo botão do pacote)."""
    agora = datetime.now(timezone.utc)
    itens = (
        db.query(ComandaWhatsapp)
        .filter(ComandaWhatsapp.pacote_id == pacote_id, ComandaWhatsapp.enviado_em.is_(None))
        .all()
    )
    for item in itens:
        item.enviado_em = agora
        item.ultimo_erro = None
    if not itens:
        # Envio feito direto pelo pacote, sem item na fila: registra no histórico.
        db.add(ComandaWhatsapp(pacote_id=pacote_id, enviado_em=agora))
    db.commit()


def _normalizar(texto: Optional[str]) -> str:
    sem_acento = unicodedata.normalize("NFD", texto or "")
    return "".join(c for c in sem_acento if unicodedata.category(c) != "Mn").lower().strip()


def buscar_enviadas(db: Session, busca: str, limite: int = 50) -> List[ComandaWhatsapp]:
    """
    Histórico de comandas já enviadas por WhatsApp, das mais recentes para as mais
    antigas, filtrado pelo nome do cliente ou do pet (sem diferenciar acento/maiúscula).
    """
    termo = _normalizar(busca)
    if not termo:
        return []
    itens = (
        db.query(ComandaWhatsapp)
        .options(
            joinedload(ComandaWhatsapp.pacote).joinedload(Pacote.cachorro).joinedload(Cachorro.cliente),
        )
        .filter(ComandaWhatsapp.enviado_em.isnot(None))
        .order_by(ComandaWhatsapp.enviado_em.desc(), ComandaWhatsapp.id.desc())
        .all()
    )
    achados = [
        i for i in itens
        if i.pacote and (
            termo in _normalizar(i.pacote.cliente_nome) or termo in _normalizar(i.pacote.pet_nome)
        )
    ]
    return achados[:limite]


def enviar_item(db: Session, item: ComandaWhatsapp) -> None:
    """
    Envia a comanda do item por WhatsApp e dá baixa. Em caso de falha, grava o
    motivo no item (que segue pendente) e levanta HTTPException com o código
    adequado: 409 já enviada, 400 sem número/pacote não fechado, 503 integração
    não configurada, 502 falha do WhatsApp.
    """
    if item.enviado_em is not None:
        raise HTTPException(status_code=409, detail="Esta comanda já foi enviada.")

    pacote = item.pacote
    cliente = pacote.cachorro.cliente if pacote and pacote.cachorro else None

    erro: Optional[HTTPException] = None
    if not pacote or not pacote.fechado or not pacote.ativo:
        erro = HTTPException(status_code=400, detail="O pacote não está mais fechado.")
    elif not cliente or not cliente.whatsapp:
        erro = HTTPException(status_code=400, detail="Cliente não tem WhatsApp cadastrado.")

    if erro is None:
        try:
            whatsapp_service.enviar_texto(cliente.whatsapp, whatsapp_service.formatar_comanda_mensagem(pacote))
        except whatsapp_service.WhatsAppNaoConfigurado:
            erro = HTTPException(status_code=503, detail="Integração com WhatsApp não configurada.")
        except whatsapp_service.WhatsAppError as e:
            erro = HTTPException(status_code=502, detail=str(e))
        except Exception as e:  # rede, timeout etc.
            logger.warning("Falha inesperada ao enviar comanda (pacote %s): %s", item.pacote_id, e)
            erro = HTTPException(status_code=502, detail="Não foi possível se comunicar com o WhatsApp. Tente novamente.")

    if erro is not None:
        item.ultimo_erro = str(erro.detail)[:500]
        db.commit()
        raise erro

    item.enviado_em = datetime.now(timezone.utc)
    item.ultimo_erro = None
    db.commit()


def processar_fechamento(db: Session, pacote: Pacote) -> None:
    """
    Chamado ao fechar o pacote de um cliente de WhatsApp: enfileira a comanda e,
    com o envio automático ligado, tenta enviar. Nunca interrompe o fechamento.
    """
    try:
        item = enfileirar(db, pacote)
        if comanda_automatica(db):
            try:
                enviar_item(db, item)
            except HTTPException as e:
                logger.warning("Envio automático da comanda falhou (pacote %s): %s", pacote.id, e.detail)
    except Exception as e:
        db.rollback()
        logger.warning("Falha ao processar comanda de WhatsApp (pacote %s): %s", pacote.id, e)
