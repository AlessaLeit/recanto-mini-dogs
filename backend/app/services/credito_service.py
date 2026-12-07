"""
Serviço de créditos do cliente.

Crédito é dinheiro que o cliente já pagou e que ainda não pertence a nenhum
pacote. Ele nasce de duas formas:

- Adiantamento: o cliente paga sem ter pacote aberto para receber o valor
  (típico de quem paga atrasado e aproveita para deixar o próximo adiantado).
- Sobra: pagou mais do que o pacote custava; a diferença vira crédito em vez
  de ficar escondida como "saldo a favor" dentro de um pacote já quitado.

E é consumido quando um pacote novo nasce, virando um Pagamento de verdade no
histórico dele — preservando forma de pagamento e data originais.
"""
import logging
from datetime import date
from typing import List, Optional

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.models import CreditoCliente, Pacote, Cachorro
from app.models.pacote import Pagamento

logger = logging.getLogger(__name__)


def _cliente_id_do_pacote(pacote: Pacote) -> Optional[int]:
    """Cliente dono do pacote, via cachorro principal."""
    if pacote.cachorro and pacote.cachorro.cliente_id:
        return pacote.cachorro.cliente_id
    return None


def listar_creditos_disponiveis(db: Session, cliente_id: int) -> List[CreditoCliente]:
    """
    Créditos com saldo, mais antigos primeiro (FIFO): o dinheiro que entrou
    antes é gasto antes, o que mantém a ordem cronológica do histórico.
    """
    creditos = (
        db.query(CreditoCliente)
        .filter(CreditoCliente.cliente_id == cliente_id)
        .order_by(CreditoCliente.data_pagamento, CreditoCliente.id)
        .all()
    )
    return [c for c in creditos if c.saldo > 0.001]


def saldo_disponivel(db: Session, cliente_id: int) -> float:
    """Total de crédito que o cliente tem para usar."""
    return round(sum(c.saldo for c in listar_creditos_disponiveis(db, cliente_id)), 2)


def registrar_credito(
    db: Session,
    cliente_id: int,
    valor: float,
    data_pagamento: date,
    tipo_pagamento: str = "pix",
    observacao: Optional[str] = None,
    origem_pacote_id: Optional[int] = None,
    origem: Optional[str] = None,
) -> CreditoCliente:
    """
    Guarda um valor como crédito do cliente. origem: "adiantado" (padrão sem
    pacote), "sobra_pagamento" (padrão com pacote: pagou a mais) ou "falta"
    (sobra convertida ao fechar; não é dinheiro novo no caixa).
    """
    if origem is None:
        origem = "sobra_pagamento" if origem_pacote_id else "adiantado"
    credito = CreditoCliente(
        origem=origem,
        cliente_id=cliente_id,
        valor=valor,
        valor_consumido=0.0,
        data_pagamento=data_pagamento,
        tipo_pagamento=tipo_pagamento,
        observacao=observacao,
        origem_pacote_id=origem_pacote_id,
    )
    db.add(credito)
    db.commit()
    db.refresh(credito)
    return credito


_MESES = [
    "Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho",
    "Julho", "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro",
]


def mes_do_pacote(pacote: Optional[Pacote]) -> Optional[str]:
    """'Dezembro/2026': mês do primeiro banho do pacote (o mesmo exibido nas telas)."""
    if not pacote:
        return None
    datas = sorted(ag.data_banho for ag in (pacote.agendamentos or []) if ag.data_banho)
    ref = datas[0] if datas else (pacote.criado_em.date() if pacote.criado_em else None)
    return f"{_MESES[ref.month - 1]}/{ref.year}" if ref else None


def _observacao_uso(db: Session, credito: CreditoCliente) -> str:
    """Texto do pagamento gerado pelo crédito no histórico do pacote que o recebe."""
    if credito.origem_pacote_id:
        mes = mes_do_pacote(db.get(Pacote, credito.origem_pacote_id))
        origem = f"do pacote de {mes}" if mes else f"do pacote #{credito.origem_pacote_id}"
        return f"Crédito da sobra {origem} (pago em {credito.data_pagamento.strftime('%d/%m/%Y')})"
    return f"Crédito adiantado de {credito.data_pagamento.strftime('%d/%m/%Y')}"


def sobra_do_pacote(pacote: Pacote) -> float:
    """Quanto foi pago além do valor devido (ex.: pago adiantado e o cachorro faltou)."""
    return round((pacote.valor_pago_total or 0.0) - (pacote.valor_devido or 0.0), 2)


def converter_sobra_em_credito(db: Session, pacote: Pacote) -> float:
    """
    Banho com falta não é cobrado: se o cliente pagou mais do que o pacote
    ficou devendo, a diferença sai do pacote (lançamento negativo, para o
    histórico mostrar o movimento) e vira crédito, descontado no próximo
    pacote. Só para pacote sem banho pendente. Devolve o valor convertido.
    """
    if any(
        (ag.status_presenca.value if hasattr(ag.status_presenca, "value") else ag.status_presenca) == "pendente"
        for ag in (pacote.agendamentos or [])
    ):
        return 0.0
    sobra = sobra_do_pacote(pacote)
    cliente_id = _cliente_id_do_pacote(pacote)
    if sobra < 0.01 or not cliente_id:
        return 0.0

    ultimo = max(pacote.pagamentos or [], key=lambda p: (p.data_pagamento, p.id), default=None)
    tipo = ultimo.tipo_pagamento if ultimo else "pix"
    tipo = tipo.value if hasattr(tipo, "value") else tipo
    hoje = date.today()
    ajustes = pacote.ajustes_banhos
    motivo = (
        f"{ajustes['qtd_faltas']} banho(s) com falta não cobrado(s)"
        if ajustes["qtd_faltas"] else "valor final menor que o pago"
    )
    db.add(Pagamento(
        pacote_id=pacote.id,
        valor_pago=-sobra,
        data_pagamento=hoje,
        tipo_pagamento=tipo,
        observacao=f"Sobra virou crédito ({motivo})",
        origem="sobra",
    ))
    db.commit()
    db.refresh(pacote)

    registrar_credito(
        db,
        cliente_id=cliente_id,
        valor=sobra,
        data_pagamento=hoje,
        tipo_pagamento=tipo,
        observacao=f"Sobra do pacote de {mes_do_pacote(pacote) or '#' + str(pacote.id)} ({motivo})",
        origem_pacote_id=pacote.id,
        origem="falta",
    )
    aplicar_em_pacotes_seguintes(db, pacote)
    return sobra


def aplicar_creditos(db: Session, pacote: Pacote) -> float:
    """
    Usa o crédito disponível do cliente para pagar o pacote informado.

    Consome parcialmente: um crédito maior que o pacote paga o que couber e
    mantém o restante para o mês seguinte. Devolve quanto foi aplicado.

    Best-effort: qualquer falha aqui não pode impedir a criação do pacote, que
    é a operação principal de quem chamou.
    """
    try:
        cliente_id = _cliente_id_do_pacote(pacote)
        if not cliente_id:
            return 0.0

        restante = round((pacote.valor_devido or 0.0) - (pacote.valor_pago_total or 0.0), 2)
        if restante <= 0:
            return 0.0

        aplicado_total = 0.0
        for credito in listar_creditos_disponiveis(db, cliente_id):
            if restante <= 0.001:
                break

            usar = min(credito.saldo, restante)
            db.add(Pagamento(
                pacote_id=pacote.id,
                valor_pago=usar,
                data_pagamento=credito.data_pagamento,
                tipo_pagamento=credito.tipo_pagamento,
                observacao=_observacao_uso(db, credito),
                origem="credito",
            ))
            credito.valor_consumido = round((credito.valor_consumido or 0.0) + usar, 2)

            restante = round(restante - usar, 2)
            aplicado_total = round(aplicado_total + usar, 2)

        if aplicado_total > 0:
            db.commit()
            db.refresh(pacote)
            logger.info(
                f"Crédito de R$ {aplicado_total:.2f} aplicado ao pacote {pacote.id} "
                f"(cliente {cliente_id})."
            )
        return aplicado_total
    except Exception as e:
        db.rollback()
        logger.warning(f"Falha ao aplicar crédito no pacote {getattr(pacote, 'id', '?')}: {e}")
        return 0.0


def aplicar_em_pacotes_seguintes(db: Session, pacote_origem: Pacote) -> float:
    """
    Desconta o crédito do cliente nos pacotes que vêm DEPOIS do pacote informado
    (mesmo pet), quando eles já existem.

    É o caso normal da sobra: ao fechar um pacote o próximo já é criado, e a
    cliente costuma pagar o anterior depois disso. Sem esta etapa o crédito
    ficaria parado até nascer o pacote seguinte, um mês depois.
    """
    ids_pets = [c.id for c in pacote_origem.cachorros_todos]
    if not ids_pets:
        return 0.0
    seguintes = (
        db.query(Pacote)
        .filter(
            Pacote.ativo.is_(True),
            # Só os criados depois do pacote de origem (o id cresce a cada pacote).
            Pacote.id > pacote_origem.id,
            or_(
                Pacote.cachorro_id.in_(ids_pets),
                Pacote.cachorros_adicionais.any(Cachorro.id.in_(ids_pets)),
            ),
        )
        .order_by(Pacote.id)
        .all()
    )
    aplicado = 0.0
    for pacote in seguintes:
        aplicado = round(aplicado + aplicar_creditos(db, pacote), 2)
    return aplicado
