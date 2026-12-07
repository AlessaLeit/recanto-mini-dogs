"""
Router Comandas - Fila de comandas impressas (clientes com envio_comanda
= 'impresso'). Lista pendentes e gera o PDF em lote (4 comandas por A4),
marcando-as como impressas.
"""
from typing import List

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database import get_db
from app.auth import get_current_user
from app.services import comanda_service

router = APIRouter(
    tags=["Comandas"],
    redirect_slashes=True,
    dependencies=[Depends(get_current_user)],
)


def _resumo(item) -> dict:
    return {
        "id": item.id,
        "pacote_id": item.pacote_id,
        "pet_nome": item.pacote.pet_nome,
        "cliente_nome": item.pacote.cliente_nome,
        "total": item.pacote.valor_cobrado,
        "criado_em": item.criado_em,
        "impresso_em": item.impresso_em,
    }


class PedidoReimpressao(BaseModel):
    ids: List[int] = Field(..., min_length=1, max_length=200)


@router.get("/pendentes")
def listar_pendentes(db: Session = Depends(get_db)):
    """Lista as comandas na fila aguardando impressão."""
    return [_resumo(item) for item in comanda_service.listar_pendentes(db)]


@router.get("/impressas")
def listar_impressas(db: Session = Depends(get_db)):
    """Últimas comandas já impressas, para imprimir de novo se precisar."""
    return [_resumo(item) for item in comanda_service.listar_impressas(db)]


@router.post("/pdf/reimprimir")
def reimprimir_pdf(pedido: PedidoReimpressao, db: Session = Depends(get_db)):
    """Gera de novo o PDF das comandas escolhidas, sem mexer na fila."""
    itens = comanda_service.buscar_por_ids(db, pedido.ids)
    if not itens:
        raise HTTPException(status_code=404, detail="Comanda não encontrada.")
    return Response(
        content=comanda_service.gerar_pdf(itens),
        media_type="application/pdf",
        headers={"Content-Disposition": "attachment; filename=comandas.pdf"},
    )


@router.get("/pdf")
def gerar_pdf(db: Session = Depends(get_db)):
    """
    Gera o PDF com todas as comandas pendentes (4 por página A4) e marca
    todas como impressas.
    """
    pendentes = comanda_service.listar_pendentes(db)
    if not pendentes:
        return Response(status_code=204)

    pdf_bytes = comanda_service.gerar_pdf(pendentes)
    comanda_service.marcar_impressas(db, pendentes)

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": "attachment; filename=comandas.pdf"},
    )


@router.get("/pdf/exemplo")
def gerar_pdf_exemplo():
    """Gera uma página A4 com dados fictícios, só para visualizar o modelo da comanda."""
    pdf_bytes = comanda_service.gerar_pdf_exemplo()
    return Response(content=pdf_bytes, media_type="application/pdf")
