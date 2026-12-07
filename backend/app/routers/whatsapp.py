"""
Router WhatsApp - Endpoints administrativos para conectar e monitorar a
instância do Evolution API. Protegidos pelo mesmo JWT do resto do app, então
o Evolution API em si não precisa expor porta pública nenhuma.
"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from app.models import ComandaWhatsapp
from app.services import whatsapp_service, comanda_whatsapp_service

router = APIRouter(
    tags=["WhatsApp"],
    redirect_slashes=True,
    dependencies=[Depends(get_current_user)],
)


@router.get("/qrcode")
def obter_qrcode():
    """Retorna o QR code para conectar o WhatsApp (se ainda não conectado)."""
    try:
        return whatsapp_service.obter_qrcode()
    except whatsapp_service.WhatsAppNaoConfigurado:
        raise HTTPException(status_code=503, detail="Integração com WhatsApp não configurada.")
    except whatsapp_service.WhatsAppError as e:
        raise HTTPException(status_code=502, detail=str(e))


@router.get("/status")
def obter_status():
    """Retorna o estado de conexão da instância do WhatsApp."""
    try:
        return whatsapp_service.obter_status()
    except whatsapp_service.WhatsAppNaoConfigurado:
        raise HTTPException(status_code=503, detail="Integração com WhatsApp não configurada.")
    except whatsapp_service.WhatsAppError as e:
        raise HTTPException(status_code=502, detail=str(e))


# ── Configuração do envio de comandas ─────────────────────────────────────

class ConfiguracoesWhatsApp(BaseModel):
    comanda_automatica: bool


@router.get("/configuracoes", response_model=ConfiguracoesWhatsApp)
def obter_configuracoes(db: Session = Depends(get_db)):
    """Configurações do envio de comandas por WhatsApp."""
    return {"comanda_automatica": comanda_whatsapp_service.comanda_automatica(db)}


@router.put("/configuracoes", response_model=ConfiguracoesWhatsApp)
def salvar_configuracoes(dados: ConfiguracoesWhatsApp, db: Session = Depends(get_db)):
    """
    Liga/desliga o envio automático da comanda ao fechar o pacote. Desligado
    (padrão), as comandas ficam na lista "Comandas para Enviar".
    """
    return {"comanda_automatica": comanda_whatsapp_service.definir_comanda_automatica(db, dados.comanda_automatica)}


# ── Comandas para enviar ──────────────────────────────────────────────────

@router.get("/comandas-pendentes")
def listar_comandas_pendentes(db: Session = Depends(get_db)):
    """Pacotes fechados com a comanda pronta para enviar por WhatsApp."""
    itens = comanda_whatsapp_service.listar_pendentes(db)
    return [
        {
            "id": item.id,
            "pacote_id": item.pacote_id,
            "cliente_id": item.pacote.cachorro.cliente_id if item.pacote.cachorro else None,
            "cliente_nome": item.pacote.cliente_nome,
            "pet_nome": item.pacote.pet_nome,
            "cliente_whatsapp": item.pacote.cliente_whatsapp,
            "sem_whatsapp": not item.pacote.cliente_whatsapp,
            "total": item.pacote.valor_cobrado,
            "criado_em": item.criado_em,
            "ultimo_erro": item.ultimo_erro,
        }
        for item in itens
    ]


@router.get("/comandas-enviadas")
def buscar_comandas_enviadas(busca: str = "", db: Session = Depends(get_db)):
    """Histórico de comandas enviadas por WhatsApp, buscando por cliente ou pet."""
    itens = comanda_whatsapp_service.buscar_enviadas(db, busca)
    return [
        {
            "id": item.id,
            "pacote_id": item.pacote_id,
            "cliente_nome": item.pacote.cliente_nome,
            "pet_nome": item.pacote.pet_nome,
            "total": item.pacote.valor_cobrado,
            "enviado_em": item.enviado_em,
        }
        for item in itens
    ]


@router.post("/comandas-pendentes/{comanda_id}/enviar")
def enviar_comanda_pendente(comanda_id: int, db: Session = Depends(get_db)):
    """
    Envia uma comanda da lista por WhatsApp e dá baixa. A tela envia as
    selecionadas chamando esta rota uma a uma, na ordem.
    """
    item = db.get(ComandaWhatsapp, comanda_id)
    if not item:
        raise HTTPException(status_code=404, detail="Comanda não encontrada.")
    comanda_whatsapp_service.enviar_item(db, item)
    return {"enviado": True, "id": item.id}
