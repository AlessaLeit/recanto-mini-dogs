"""
Model Pacote - Representa um plano de banhos contratado.
Um pacote pode ter múltiplos banhos e pagamentos registrados.
"""
from sqlalchemy import String, Text, Float, ForeignKey, Boolean, DateTime, Date, func, Enum, Table, Column, Integer, JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base
from typing import List, Optional, Literal, Dict
from datetime import datetime, date
import enum


# Tabela associativa: cachorros adicionais de um pacote (além do cachorro
# principal em Pacote.cachorro_id). Permite fechar um único pacote/pagamento
# para vários cachorros da mesma família.
pacote_cachorros_extras = Table(
    "pacote_cachorros_extras",
    Base.metadata,
    Column("pacote_id", Integer, ForeignKey("pacotes.id", ondelete="CASCADE"), primary_key=True),
    Column("cachorro_id", Integer, ForeignKey("cachorros.id", ondelete="CASCADE"), primary_key=True),
)


class TipoPlano(str, enum.Enum):
    """Tipos de plano disponíveis"""
    SEMANAL = "semanal"      # Até 4 banhos/mês
    QUINZENAL = "quinzenal"  # Até 2 banhos/mês
    MENSAL = "mensal"        # Até 1 banho/mês


class DiaSemana(str, enum.Enum):
    """Dias da semana aceitos para criação de agendamentos automáticos."""
    TERCA = "terca"
    QUARTA = "quarta"
    QUINTA = "quinta"
    SEXTA = "sexta"
    SABADO = "sabado"

class TipoPagamento(str, enum.Enum):
    """Métodos de pagamento aceitos."""
    PIX = "pix"
    DINHEIRO = "dinheiro"
    CARTAO_DEBITO = "cartao_debito"
    CARTAO_CREDITO = "cartao_credito"
    OUTRO = "outro"


class Pacote(Base):
    __tablename__ = "pacotes"
    
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    
    # Foreign Key para cachorro (obrigatório)
    cachorro_id: Mapped[int] = mapped_column(
        ForeignKey("cachorros.id", ondelete="CASCADE"),
        nullable=False
    )
    
    # Tipo do plano contratado
    tipo_plano: Mapped[TipoPlano] = mapped_column(
        Enum(TipoPlano, values_callable=lambda obj: [e.value for e in obj]),
        nullable=False
    )
    
    # Valor base por banho (exibido no detalhe do pacote)
    valor_banho_base: Mapped[float] = mapped_column(Float, nullable=False)

    # Valor acordado para o pacote (valor_banho_base * quantidade do plano)
    valor_cobrado: Mapped[float] = mapped_column(Float, nullable=False)

    # Valor de transporte para o pacote
    valor_transporte: Mapped[float] = mapped_column(Float, default=0.0, server_default="0.0", nullable=False)

    # Precisa buscar o cachorro (leva e traz). Usado no filtro do painel do motorista.
    busca: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false", nullable=False)

    # Valor do banho por cachorro adicional (pacotes multi-cachorro), chave = id
    # do cachorro (string) e valor = preço do banho dele. Cachorros sem entrada
    # aqui usam valor_banho_base como padrão. O cachorro principal sempre usa
    # valor_banho_base diretamente (nunca entra neste dicionário).
    valores_cachorros: Mapped[Optional[Dict[str, float]]] = mapped_column(JSON, nullable=True)


    # Dia da semana escolhido para gerar agendamentos automáticos
    dia_da_semana: Mapped[DiaSemana] = mapped_column(
        Enum(DiaSemana, values_callable=lambda obj: [e.value for e in obj]),
        nullable=False,
    )

    # Período do dia em que o cachorro vem: "manha" ou "tarde" (os banhos do pacote nascem com ele)
    turno: Mapped[str] = mapped_column(String(10), default="manha", server_default="manha", nullable=False)

    # Indica se o ciclo de banhos do mês foi encerrado manualmente
    fechado: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    
    # Status do pacote
    ativo: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    
    # Timestamp
    criado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )
    
    # Relacionamentos
    cachorro: Mapped["Cachorro"] = relationship(back_populates="pacotes", foreign_keys=[cachorro_id])

    # Cachorros adicionais (além do principal) incluídos neste pacote — permite
    # fechar/pagar de uma vez só vários cachorros da mesma família.
    cachorros_adicionais: Mapped[List["Cachorro"]] = relationship(
        secondary=pacote_cachorros_extras,
        lazy="selectin"
    )

    # Um pacote contém múltiplos agendamentos, pagamentos e banhos (legado)
    agendamentos: Mapped[List["Agendamento"]] = relationship(
        back_populates="pacote",
        cascade="all, delete-orphan",
        lazy="selectin",
        order_by="Agendamento.data_banho"  # Ordena por data_banho
    )
    banhos: Mapped[List["Banho"]] = relationship(  # Mantém compatibilidade legada
        back_populates="pacote",
        cascade="all, delete-orphan",
        lazy="selectin"
    )
    pagamentos: Mapped[List["Pagamento"]] = relationship(
        back_populates="pacote",
        cascade="all, delete-orphan",
        lazy="selectin"
    )
    # Créditos que nasceram da sobra de pagamento deste pacote (histórico).
    creditos_gerados: Mapped[List["CreditoCliente"]] = relationship(
        "CreditoCliente",
        primaryjoin="Pacote.id == foreign(CreditoCliente.origem_pacote_id)",
        viewonly=True,
        lazy="selectin",
        order_by="CreditoCliente.id",
    )

    @property
    def cliente_credito_aberto(self) -> float:
        """Crédito do cliente ainda não descontado em nenhum pacote."""
        cliente = self.cachorro.cliente if self.cachorro else None
        return cliente.saldo_credito if cliente else 0.0
    
    # Propriedade calculada: limite de banhos baseado no plano
    @property
    def limite_banhos_mes(self) -> int:
        """Retorna o limite de banhos permitidos por mês baseado no tipo de plano"""
        limites = {
            TipoPlano.SEMANAL: 4,
            TipoPlano.QUINZENAL: 2,
            TipoPlano.MENSAL: 1
        }
        return limites.get(self.tipo_plano, 1)
    
    @property
    def valor_pago_total(self) -> float:
        """Soma todos os pagamentos registrados para este pacote."""
        if not self.pagamentos:
            return 0.0
        return sum(p.valor_pago for p in self.pagamentos)

    @property
    def ajustes_banhos(self) -> Dict[str, float]:
        """
        Regra: banho com falta não é cobrado e extra de banho feito é cobrado.
        Compara cada dia já resolvido com o valor previsto do dia:
        - faltas: valor dos pets que não vieram (dia inteiro, se ninguém veio);
        - extras: valor_extra dos dias concluídos.
        Dias pendentes ainda contam pelo valor previsto (sem ajuste).
        """
        previsto_dia = self.valor_banho_equivalente
        faltas = 0.0
        extras = 0.0
        qtd_faltas = 0
        for ag in self.agendamentos or []:
            status = ag.status_presenca.value if hasattr(ag.status_presenca, "value") else ag.status_presenca
            if status == "pendente":
                continue
            nao_feito = round(previsto_dia - ag.valor_banho_dia, 2)
            if nao_feito > 0:
                faltas += nao_feito
                qtd_faltas += 1
            if status == "concluido":
                extras += float((ag.extras or {}).get("valor_extra") or 0)
        return {"faltas": round(faltas, 2), "extras": round(extras, 2), "qtd_faltas": qtd_faltas}

    @property
    def valor_devido(self) -> float:
        """
        Quanto o cliente deve por este pacote: o valor combinado (que pode ter
        desconto negociado) menos as faltas e mais os extras dos banhos feitos.
        É a base de saldo, status de pagamento e crédito.
        """
        ajustes = self.ajustes_banhos
        return round(max(0.0, (self.valor_cobrado or 0.0) - ajustes["faltas"] + ajustes["extras"]), 2)

    # Propriedade calculada: status de pagamento
    @property
    def status_pagamento(self) -> str:
        """Retorna o status do pagamento do pacote"""
        pago_total = self.valor_pago_total

        if pago_total >= self.valor_devido - 0.001:
            return "pago"

        # Atrasado: já existe um pacote mais novo (ativo) do mesmo cachorro
        # e este pacote ainda tem saldo devedor (em aberto ou parcial).
        if self.cachorro and self.cachorro.pacotes:
            pacotes_ativos = [p for p in self.cachorro.pacotes if p.ativo]
            if pacotes_ativos:
                mais_recente = max(pacotes_ativos, key=lambda p: p.criado_em)
                if mais_recente.id != self.id and mais_recente.criado_em > self.criado_em:
                    return "atrasado"

        if pago_total == 0:
            return "fechado" if self.fechado else "em_aberto"

        return "parcial" # Se pago_total > 0 e < valor_devido
    
    @property
    def total_agendamentos(self) -> int:
        """Retorna o total de agendamentos vinculados"""
        return len(self.agendamentos) if self.agendamentos else 0

    @property
    def cachorros_todos(self) -> List["Cachorro"]:
        """Cachorro principal + cachorros adicionais (pacotes multi-cachorro)."""
        todos = [self.cachorro] if self.cachorro else []
        principal_id = self.cachorro.id if self.cachorro else None
        todos += [c for c in (self.cachorros_adicionais or []) if c.id != principal_id]
        return todos

    @property
    def valor_banho_equivalente(self) -> float:
        """
        Valor do banho do dia somando todos os cachorros do pacote. O principal
        sempre usa valor_banho_base; cada adicional usa seu valor customizado em
        valores_cachorros, ou valor_banho_base como padrão (dobra o valor) se não
        houver customização para ele.
        """
        total = self.valor_banho_base or 0.0
        valores = self.valores_cachorros or {}
        principal_id = self.cachorro.id if self.cachorro else None
        for c in (self.cachorros_adicionais or []):
            if c.id == principal_id:
                continue
            valor_custom = valores.get(str(c.id))
            total += valor_custom if valor_custom is not None else (self.valor_banho_base or 0.0)
        return total

    @property
    def valor_banho_por_cachorro(self) -> Dict[str, float]:
        """
        Valor do banho de cada cachorro do pacote (chave = id em string). O
        principal usa valor_banho_base; os adicionais usam o valor customizado
        em valores_cachorros ou valor_banho_base como padrão.
        """
        base = self.valor_banho_base or 0.0
        valores = self.valores_cachorros or {}
        principal_id = self.cachorro.id if self.cachorro else None
        resultado: Dict[str, float] = {}
        for c in self.cachorros_todos:
            if c.id == principal_id:
                resultado[str(c.id)] = base
            else:
                valor_custom = valores.get(str(c.id))
                resultado[str(c.id)] = valor_custom if valor_custom is not None else base
        return resultado

    @property
    def pet_nome(self) -> Optional[str]:
        """Retorna o(s) nome(s) do(s) pet(s) vinculado(s), separados por vírgula"""
        nomes = [c.nome for c in self.cachorros_todos if c and c.nome]
        return ", ".join(nomes) if nomes else None

    @property
    def cliente_nome(self) -> Optional[str]:
        """Retorna o nome do cliente vinculado"""
        return self.cachorro.cliente.nome if self.cachorro and self.cachorro.cliente else None

    @property
    def cliente_whatsapp(self) -> Optional[str]:
        """Retorna o WhatsApp do cliente vinculado (usado para envio de comanda)."""
        return self.cachorro.cliente.whatsapp if self.cachorro and self.cachorro.cliente else None

    @property
    def cliente_envio_comanda(self) -> Optional[str]:
        """Retorna a preferência de envio de comanda do cliente ('whatsapp' ou 'impresso')."""
        return self.cachorro.cliente.envio_comanda if self.cachorro and self.cachorro.cliente else None

    def to_dict(self) -> dict:
        """Serialização completa incluindo pet nome e agendamentos para frontend."""
        return {
            "id": self.id,
            "cachorro_id": self.cachorro_id,
            "tipo_plano": self.tipo_plano.value if self.tipo_plano else None,
            "dia_da_semana": self.dia_da_semana.value if self.dia_da_semana else None,

            "valor_banho_base": self.valor_banho_base,
            "valor_cobrado": self.valor_cobrado,
            "valor_devido": self.valor_devido,
            "valor_transporte": self.valor_transporte,
            "busca": bool(self.busca),
            "valores_cachorros": self.valores_cachorros or {},
            "valor_banho_equivalente": self.valor_banho_equivalente,
            "valor_banho_por_cachorro": self.valor_banho_por_cachorro,
            "valor_pago": self.valor_pago_total, # Mantém compatibilidade com UI que espera 'valor_pago'
            "fechado": self.fechado,
            "ativo": self.ativo,
            "criado_em": self.criado_em.isoformat() if self.criado_em else None,
            "pet_nome": self.pet_nome,
            "cliente_nome": self.cliente_nome,
            "cliente_whatsapp": self.cliente_whatsapp,
            "cliente_envio_comanda": self.cliente_envio_comanda,
            "cachorros": [{"id": c.id, "nome": c.nome} for c in self.cachorros_todos],
            "status_pagamento": self.status_pagamento,
            "limite_banhos_mes": self.limite_banhos_mes,
            "total_agendamentos": self.total_agendamentos,
            "agendamentos": [ag.to_dict() for ag in self.agendamentos] if self.agendamentos else [],
            "pagamentos": [p.to_dict() for p in self.pagamentos] if self.pagamentos else []
        }
    
    def __repr__(self) -> str:
        return (
            f"<Pacote(id={self.id}, tipo='{self.tipo_plano.value}', "
            f"dia='{self.dia_da_semana.value}', ativo={self.ativo})>"
        )

class Pagamento(Base):
    __tablename__ = "pagamentos"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    pacote_id: Mapped[int] = mapped_column(ForeignKey("pacotes.id", ondelete="CASCADE"), nullable=False)
    
    valor_pago: Mapped[float] = mapped_column(Float, nullable=False)
    data_pagamento: Mapped[date] = mapped_column(Date, nullable=False)
    tipo_pagamento: Mapped[TipoPagamento] = mapped_column(
        Enum(TipoPagamento, values_callable=lambda obj: [e.value for e in obj]),
        nullable=False,
        default=TipoPagamento.PIX,
        server_default=TipoPagamento.PIX.value
    )

    observacao: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # De onde veio o lançamento, para o caixa não contar o mesmo dinheiro duas
    # vezes: "pagamento" (dinheiro que entrou), "credito" (crédito do cliente
    # usado neste pacote; o dinheiro entrou quando o crédito nasceu) ou
    # "sobra" (valor tirado do pacote e transformado em crédito).
    origem: Mapped[Optional[str]] = mapped_column(String(20), default="pagamento", nullable=True)

    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    pacote: Mapped["Pacote"] = relationship(back_populates="pagamentos")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "pacote_id": self.pacote_id,
            "valor_pago": self.valor_pago,
            "data_pagamento": self.data_pagamento.isoformat(),
            "tipo_pagamento": self.tipo_pagamento.value,
            "observacao": self.observacao,
        }
