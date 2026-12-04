"""
Model ComandaWhatsapp - Fila de comandas de pacotes fechados de clientes com
envio_comanda='whatsapp'.

Cada pacote fechado gera um item na fila. Se o envio automático estiver
ligado, o sistema tenta enviar na hora; se estiver desligado (ou se o envio
falhar), o item fica pendente (enviado_em vazio) para ser enviado depois, pela
lista "Comandas para Enviar" da tela do WhatsApp.
"""
from sqlalchemy import ForeignKey, DateTime, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base
from typing import Optional
from datetime import datetime


class ComandaWhatsapp(Base):
    __tablename__ = "comandas_whatsapp"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)

    pacote_id: Mapped[int] = mapped_column(ForeignKey("pacotes.id", ondelete="CASCADE"), nullable=False)

    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    enviado_em: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    # Motivo da última tentativa que falhou (vazio se nunca falhou).
    ultimo_erro: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    pacote: Mapped["Pacote"] = relationship()

    def __repr__(self) -> str:
        return f"<ComandaWhatsapp(id={self.id}, pacote_id={self.pacote_id}, enviado={self.enviado_em is not None})>"
