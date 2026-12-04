"""
Model Configuracao - Pares chave/valor de configurações do sistema que o dono
altera pela interface (ex.: envio automático de comandas por WhatsApp).
"""
from sqlalchemy import String, Text
from sqlalchemy.orm import Mapped, mapped_column
from app.database import Base


class Configuracao(Base):
    __tablename__ = "configuracoes"

    chave: Mapped[str] = mapped_column(String(80), primary_key=True)
    valor: Mapped[str] = mapped_column(Text, nullable=False, default="")

    def __repr__(self) -> str:
        return f"<Configuracao({self.chave}={self.valor!r})>"
