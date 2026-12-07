"""
Router Agendamentos - CRUD básico e edição status/extras.
Integra com pacote_service para validações.
"""
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from typing import List, Optional
from app.database import get_db
from app.auth import get_current_user
from app.models import Agendamento
from app.schemas import AgendamentoCreate, AgendamentoUpdate, AgendamentoResponse, AgendamentoAvulsoCreate
from app.services.pacote_service import PacoteService
from app.models import Pacote, Cachorro, Cliente
from datetime import date, datetime, timezone

router = APIRouter(
    tags=["Agendamentos"],
    redirect_slashes=True,
    dependencies=[Depends(get_current_user)],
)


def _bloquear_se_pacote_fechado(agendamento: Agendamento) -> None:
    """
    Impede alterações num agendamento vinculado a um pacote já fechado.
    Banhos avulsos (sem pacote) nunca são bloqueados por esta regra.
    """
    if agendamento.pacote_id is not None and agendamento.pacote and agendamento.pacote.fechado:
        raise HTTPException(
            status_code=400,
            detail="Este pacote está fechado. Reabra o pacote para editar os banhos."
        )

@router.post("/", response_model=AgendamentoResponse, status_code=status.HTTP_201_CREATED)
def criar_agendamento(agendamento: AgendamentoCreate, db: Session = Depends(get_db)):
    """
    Cria novo agendamento para pacote (valida limite).
    """
    service = PacoteService(db)
    service.validar_limite_agendamentos(agendamento.pacote_id, agendamento.data_banho)
    
    db_ag = Agendamento(**agendamento.model_dump())
    db.add(db_ag)
    db.commit()
    db.refresh(db_ag)
    return AgendamentoResponse.model_validate(db_ag).model_dump()

@router.get("/", response_model=List[AgendamentoResponse])
def listar_agendamentos(pacote_id: int, db: Session = Depends(get_db)):
    """
    Lista agendamentos de um pacote (ordenados por data_banho).
    """
    agendamentos = db.query(Agendamento).filter(
        Agendamento.pacote_id == pacote_id
    ).order_by(Agendamento.data_banho).all()
    return agendamentos


@router.post("/avulso", response_model=AgendamentoResponse, status_code=status.HTTP_201_CREATED)
def criar_banho_avulso(dados: AgendamentoAvulsoCreate, db: Session = Depends(get_db)):
    """
    Cria um banho avulso (sem pacote vinculado). Entra na agenda normalmente.
    """
    db_ag = Agendamento(
        pacote_id=None,
        data_banho=dados.data_banho,
        turno=dados.turno,
        status_presenca="pendente",
        pet_nome_avulso=dados.pet_nome_avulso.strip(),
        cliente_nome_avulso=dados.cliente_nome_avulso.strip(),
        valor_avulso=dados.valor_avulso,
        pago_avulso=dados.pago_avulso,
        pago_avulso_em=date.today() if dados.pago_avulso else None,
        forma_pagamento_avulso=dados.forma_pagamento_avulso if dados.pago_avulso else None,
        extras={"info": dados.observacao or "", "valor_extra": 0}
    )
    db.add(db_ag)
    db.commit()
    db.refresh(db_ag)
    return AgendamentoResponse.model_validate(db_ag).model_dump()


@router.get("/avulsos", response_model=List[AgendamentoResponse])
def listar_banhos_avulsos(db: Session = Depends(get_db)):
    """
    Lista todos os banhos avulsos (sem pacote), mais recentes primeiro.
    """
    agendamentos = db.query(Agendamento).filter(
        Agendamento.pacote_id.is_(None)
    ).order_by(Agendamento.data_banho.desc(), Agendamento.registrado_em.desc()).all()
    return agendamentos

@router.get("/dashboard/{data}")
def listar_agendamentos_data(
    data: str,
    turno: Optional[str] = Query(None, description="Filtra por turno: manha ou tarde"),
    db: Session = Depends(get_db)
):
    """
    Lista agendamentos de data específica (YYYY-MM-DD) para dashboard.
    Default: hoje se inválida. Inclui pet.nome, cliente.nome, pacote.id.
    """
    try:
        target_date = date.fromisoformat(data)
    except ValueError:
        target_date = date.today()

    query = (db.query(Agendamento)
        .outerjoin(Pacote, Agendamento.pacote_id == Pacote.id)
        .outerjoin(Cachorro, Pacote.cachorro_id == Cachorro.id)
        .filter(Agendamento.data_banho == target_date)
    )

    if turno in ("manha", "tarde"):
        query = query.filter(Agendamento.turno == turno)

    agendamentos = query.order_by(Agendamento.registrado_em.desc()).all()

    result = []
    for ag in agendamentos:
        avulso = ag.pacote_id is None

        # Cachorros do pacote com o valor de banho de cada um, para a agenda
        # poder marcar presença pet a pet (num pacote com mais de um cachorro,
        # um pode faltar e o outro não). O dict de valores é calculado uma vez
        # por agendamento — é uma property, chamá-la dentro do laço dos pets
        # recalcularia tudo a cada iteração.
        cachorros_pacote = []
        if not avulso and ag.pacote:
            valores = ag.pacote.valor_banho_por_cachorro
            cachorros_pacote = [
                {
                    "id": c.id,
                    "nome": c.nome,
                    "valor": valores.get(str(c.id), 0.0),
                    "status": ag.presenca_do_cachorro(c.id),
                }
                for c in ag.pacote.cachorros_todos
            ]

        # Endereço e WhatsApp do cliente: usados no painel do motorista
        cliente = ag.pacote.cachorro.cliente if (
            not avulso and ag.pacote and ag.pacote.cachorro
        ) else None

        ag_dict = {
            "id": ag.id,
            "pacote_id": ag.pacote_id,
            "cliente_endereco": cliente.endereco if cliente else None,
            "cliente_whatsapp": cliente.whatsapp if cliente else None,
            "avulso": avulso,
            "data_banho": ag.data_banho,
            "status_presenca": ag.status_presenca,
            "presencas": ag.presencas,
            "cachorros": cachorros_pacote,
            "turno": ag.turno,
            "extras": ag.extras,
            "valor_avulso": ag.valor_avulso,
            "registrado_em": ag.registrado_em,
            "atualizado_em": ag.atualizado_em,
            "pet_nome": (ag.pet_nome_avulso or "Avulso") if avulso else (
                ag.pacote.pet_nome if ag.pacote and ag.pacote.pet_nome else "Pet não encontrado"
            ),
            "cliente_nome": (ag.cliente_nome_avulso or "-") if avulso else (
                ag.pacote.cachorro.cliente.nome if ag.pacote
                    and ag.pacote.cachorro
                    and ag.pacote.cachorro.cliente
                    else "Cliente não encontrado"
            )
        }
        result.append(ag_dict)

    return result


@router.put("/{agendamento_id}", response_model=AgendamentoResponse)
def atualizar_agendamento(
    agendamento_id: int,
    update_data: AgendamentoUpdate,
    db: Session = Depends(get_db)
):
    """
    Edita status_presenca e extras (retroativo permitido, sem trava de data).
    """
    db_ag = db.query(Agendamento).filter(Agendamento.id == agendamento_id).first()
    if not db_ag:
        raise HTTPException(status_code=404, detail="Agendamento não encontrado")

    _bloquear_se_pacote_fechado(db_ag)

    update_dict = update_data.model_dump(exclude_unset=True)

    avisado = update_dict.pop("avisado", None)
    if avisado is not None:
        db_ag.avisado_em = datetime.now(timezone.utc).replace(tzinfo=None) if avisado else None

    campos_avulso = {"pet_nome_avulso", "cliente_nome_avulso", "valor_avulso", "data_banho",
                     "forma_pagamento_avulso", "pago_avulso_em"}
    for campo in campos_avulso:
        if campo in update_dict and update_dict[campo] is None:
            update_dict.pop(campo)  # null não apaga um campo obrigatório
    if db_ag.pacote_id is not None and campos_avulso & update_dict.keys():
        raise HTTPException(
            status_code=400,
            detail="Nome, valor e data só podem ser editados aqui em banhos avulsos."
        )
    for campo in ("pet_nome_avulso", "cliente_nome_avulso"):
        if update_dict.get(campo) is not None:
            update_dict[campo] = update_dict[campo].strip()
            if not update_dict[campo]:
                raise HTTPException(status_code=400, detail="Informe o nome do cachorro e do cliente.")

    # presencas é aplicado por último: grava o status individual de cada
    # cachorro dentro de extras e recalcula o status_presenca do dia.
    presencas = update_dict.pop("presencas", None)

    # Um extras enviado sem a chave "presencas" (payload antigo do formulário de
    # itens extras) não pode apagar o status individual já registrado.
    if presencas is None and isinstance(update_dict.get("extras"), dict):
        if "presencas" not in update_dict["extras"] and db_ag.presencas:
            update_dict["extras"] = {**update_dict["extras"], "presencas": db_ag.presencas}

    # Dia e forma do pagamento do avulso (caixa do mês)
    pago = update_dict.pop("pago_avulso", None)
    forma = update_dict.pop("forma_pagamento_avulso", None)
    pago_em = update_dict.pop("pago_avulso_em", None)
    if pago is False:
        db_ag.pago_avulso = False
        db_ag.pago_avulso_em = None
        db_ag.forma_pagamento_avulso = None
    elif pago or db_ag.pago_avulso:
        if pago and not db_ag.pago_avulso:
            db_ag.pago_avulso = True
            db_ag.pago_avulso_em = pago_em or date.today()
        elif pago_em:
            db_ag.pago_avulso_em = pago_em
        if forma:
            db_ag.forma_pagamento_avulso = forma

    for field, value in update_dict.items():
        setattr(db_ag, field, value)

    if presencas is not None:
        db_ag.definir_presencas(presencas)
    elif "status_presenca" in update_dict and db_ag.presencas:
        # Status definido para o dia inteiro (ex.: pela agenda do dashboard):
        # aplica o mesmo status a todos os pets do pacote.
        db_ag.definir_presencas({cid: update_dict["status_presenca"] for cid in db_ag.presencas})

    db.commit()
    db.refresh(db_ag)

    # Se o status de presença mudou, verifica se todos os agendamentos do
    # pacote já foram resolvidos (nenhum mais pendente) — se sim, fecha o
    # ciclo automaticamente e envia a comanda por WhatsApp, se configurado.
    if ("status_presenca" in update_dict or presencas is not None) and db_ag.pacote_id is not None:
        PacoteService(db).fechar_se_completo(db_ag.pacote_id)

    return AgendamentoResponse.model_validate(db_ag).model_dump()


@router.put("/{agendamento_id}/data", response_model=AgendamentoResponse)
def atualizar_data_agendamento(
    agendamento_id: int,
    data_banho: date,
    db: Session = Depends(get_db)
):
    """
    Edita APENAS a data_banho de um agendamento.
    Permite qualquer dia (retroativo ou futuro).
    """
    db_ag = db.query(Agendamento).filter(Agendamento.id == agendamento_id).first()
    if not db_ag:
        raise HTTPException(status_code=404, detail="Agendamento não encontrado")

    _bloquear_se_pacote_fechado(db_ag)

    db_ag.data_banho = data_banho

    db.commit()
    db.refresh(db_ag)
    return AgendamentoResponse.model_validate(db_ag).model_dump()


@router.delete("/{agendamento_id}", status_code=status.HTTP_204_NO_CONTENT)
def deletar_agendamento(agendamento_id: int, db: Session = Depends(get_db)):
    """
    Remove agendamento.
    """
    db_ag = db.query(Agendamento).filter(Agendamento.id == agendamento_id).first()
    if not db_ag:
        raise HTTPException(status_code=404, detail="Agendamento não encontrado")

    _bloquear_se_pacote_fechado(db_ag)

    db.delete(db_ag)
    db.commit()
    return None
