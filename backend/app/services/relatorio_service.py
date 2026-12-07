"""
Serviço de Relatórios - Gera métricas mensais do negócio.

O relatório olha para o trabalho do mês (competência): os pacotes do mês
(mês do primeiro banho, o mesmo exibido nas telas) e os banhos avulsos com
data no mês. Para cada um, compara quanto vale (valor final do pacote: falta
não é cobrada) com quanto já foi pago. Assim "Previsto", "Recebido" e
"A receber" sempre fecham entre si.
"""
from sqlalchemy.orm import Session, selectinload
from sqlalchemy import and_, or_
from typing import List, Dict, Any, Optional, Tuple
from datetime import date
import calendar
from app.models import Pacote, Cachorro, Agendamento


_MESES = [
    "Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho",
    "Julho", "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro",
]

_PLANOS = {"semanal": "Semanal", "quinzenal": "Quinzenal", "mensal": "Mensal"}


def _valor(enum_ou_str) -> Optional[str]:
    return enum_ou_str.value if hasattr(enum_ou_str, "value") else enum_ou_str


def _mes_ref(pacote: Pacote) -> Optional[Tuple[int, int]]:
    """(ano, mês) do pacote: mês do primeiro banho; sem banhos, mês de criação."""
    datas = [ag.data_banho for ag in (pacote.agendamentos or []) if ag.data_banho]
    ref = min(datas) if datas else (pacote.criado_em.date() if pacote.criado_em else None)
    return (ref.year, ref.month) if ref else None


def _rotulo_mes(ano_mes: Optional[Tuple[int, int]]) -> str:
    return f"{_MESES[ano_mes[1] - 1]}/{ano_mes[0]}" if ano_mes else ""


class RelatorioService:
    """
    Serviço para geração de relatórios mensais.
    """

    def __init__(self, db: Session):
        self.db = db

    def gerar_relatorio_mensal(self, ano: int, mes: int) -> Dict[str, Any]:
        """
        Gera relatório completo para um mês/ano específico.
        """
        inicio = date(ano, mes, 1)
        fim = date(ano, mes, calendar.monthrange(ano, mes)[1])

        pacotes = self._pacotes_ativos()
        pacotes_mes = [p for p in pacotes if _mes_ref(p) == (ano, mes)]
        avulsos_mes = self._avulsos(inicio, fim)

        banhos = self._contar_banhos(inicio, fim)

        prev_pacotes = round(sum(p.valor_devido for p in pacotes_mes), 2)
        rec_pacotes = round(sum(
            min(max(p.valor_pago_total or 0.0, 0.0), p.valor_devido) for p in pacotes_mes
        ), 2)

        avulsos_cobraveis = [a for a in avulsos_mes if _valor(a.status_presenca) != "faltou"]
        prev_avulsos = round(sum(a.valor_avulso or 0.0 for a in avulsos_cobraveis), 2)
        rec_avulsos = round(sum(a.valor_avulso or 0.0 for a in avulsos_cobraveis if a.pago_avulso), 2)

        receita_prevista = round(prev_pacotes + prev_avulsos, 2)
        receita_recebida = round(rec_pacotes + rec_avulsos, 2)

        cobrancas = self._cobrancas_pendentes(pacotes, (ano, mes), fim)

        return {
            "periodo": {
                "ano": ano,
                "mes": mes,
                "nome_mes": self._nome_mes(mes)
            },
            "resumo": {
                "total_banhos_realizados": banhos["realizados"],
                "receita_prevista": receita_prevista,
                "receita_recebida": receita_recebida,
                "receita_pendente": round(receita_prevista - receita_recebida, 2),
                "taxa_recebimento": round(
                    (receita_recebida / receita_prevista * 100) if receita_prevista > 0 else 0,
                    2
                ),
                "total_pacotes_em_aberto": len(cobrancas),
                "total_cobrancas_pendentes": round(sum(c["saldo"] for c in cobrancas), 2),
            },
            "banhos": banhos,
            "origem": {
                "pacotes": {"quantidade": len(pacotes_mes), "previsto": prev_pacotes, "recebido": rec_pacotes},
                "avulsos": {"quantidade": len(avulsos_cobraveis), "previsto": prev_avulsos, "recebido": rec_avulsos},
            },
            "detalhes": {
                "cobrancas_pendentes": cobrancas,
                "banhos_com_observacoes": self._listar_banhos_com_observacoes(inicio, fim),
            }
        }

    # ------------------------------------------------------------------ dados

    def _pacotes_ativos(self) -> List[Pacote]:
        return self.db.query(Pacote).options(
            selectinload(Pacote.agendamentos),
            selectinload(Pacote.pagamentos),
            selectinload(Pacote.cachorro).selectinload(Cachorro.cliente),
        ).filter(or_(Pacote.ativo == True, Pacote.ativo == None)).all()  # noqa: E712

    def _avulsos(self, inicio: date, fim: date) -> List[Agendamento]:
        return self.db.query(Agendamento).filter(
            Agendamento.pacote_id.is_(None),
            Agendamento.data_banho >= inicio,
            Agendamento.data_banho <= fim,
        ).all()

    def _contar_banhos(self, inicio: date, fim: date) -> Dict[str, int]:
        """Banhos com data no mês, separados por situação e por origem."""
        agendamentos = self.db.query(Agendamento).outerjoin(Pacote).filter(
            Agendamento.data_banho >= inicio,
            Agendamento.data_banho <= fim,
            or_(Agendamento.pacote_id.is_(None), Pacote.ativo == True, Pacote.ativo == None),  # noqa: E712
        ).all()
        contagem = {"realizados": 0, "realizados_pacote": 0, "realizados_avulso": 0, "faltas": 0, "pendentes": 0}
        for ag in agendamentos:
            status = _valor(ag.status_presenca)
            if status == "concluido":
                contagem["realizados"] += 1
                contagem["realizados_pacote" if ag.pacote_id else "realizados_avulso"] += 1
            elif status == "faltou":
                contagem["faltas"] += 1
            else:
                contagem["pendentes"] += 1
        return contagem

    def _cobrancas_pendentes(self, pacotes: List[Pacote], ano_mes: Tuple[int, int], fim: date) -> List[Dict[str, Any]]:
        """
        Tudo que ainda falta receber até o mês do relatório: pacotes com saldo
        (inclusive os já fechados aguardando pagamento) e banhos avulsos feitos
        e não pagos. Atrasados primeiro, depois os mais antigos.
        """
        itens = []
        for p in pacotes:
            ref = _mes_ref(p)
            if not ref or ref > ano_mes:
                continue
            saldo = round(p.valor_devido - (p.valor_pago_total or 0.0), 2)
            if saldo < 0.01:
                continue
            cliente = p.cachorro.cliente if p.cachorro else None
            # Banho com data passada ainda "pendente": provavelmente esqueceram
            # de marcar (feito ou falta), o que muda quanto o cliente deve.
            sem_marcar = sum(
                1 for ag in (p.agendamentos or [])
                if _valor(ag.status_presenca) == "pendente" and ag.data_banho and ag.data_banho < date.today()
            )
            itens.append({
                "tipo": "pacote",
                "id": p.id,
                "pacote_id": p.id,
                "pet": p.pet_nome,
                "cliente": cliente.nome if cliente else "",
                "whatsapp": cliente.whatsapp if cliente else None,
                "descricao": _PLANOS.get(_valor(p.tipo_plano), _valor(p.tipo_plano)),
                "mes": _rotulo_mes(ref),
                "mes_ordem": f"{ref[0]:04d}-{ref[1]:02d}",
                "valor": round(p.valor_devido, 2),
                "pago": round(p.valor_pago_total or 0.0, 2),
                "saldo": saldo,
                "status": p.status_pagamento,
                "banhos_sem_marcar": sem_marcar,
            })

        avulsos = self.db.query(Agendamento).filter(
            Agendamento.pacote_id.is_(None),
            Agendamento.data_banho <= fim,
            Agendamento.pago_avulso == False,  # noqa: E712
            Agendamento.status_presenca == "concluido",
        ).all()
        for a in avulsos:
            if (a.valor_avulso or 0) < 0.01:
                continue
            itens.append({
                "tipo": "avulso",
                "id": a.id,
                "pacote_id": None,
                "pet": a.pet_nome_avulso or "",
                "cliente": a.cliente_nome_avulso or "",
                "whatsapp": None,
                "descricao": f"Banho avulso de {a.data_banho.strftime('%d/%m/%Y')}",
                "mes": _rotulo_mes((a.data_banho.year, a.data_banho.month)),
                "mes_ordem": a.data_banho.strftime("%Y-%m"),
                "valor": round(a.valor_avulso or 0.0, 2),
                "pago": 0.0,
                "saldo": round(a.valor_avulso or 0.0, 2),
                "status": "em_aberto",
                "banhos_sem_marcar": 0,
            })

        itens.sort(key=lambda i: (i["status"] != "atrasado", i["mes_ordem"], i["cliente"].lower(), i["pet"].lower()))
        return itens

    def _listar_banhos_com_observacoes(self, inicio: date, fim: date) -> List[Dict[str, Any]]:
        """Banhos do mês (de pacote ou avulsos) com itens extras/observação registrados."""
        agendamentos = self.db.query(Agendamento).options(
            selectinload(Agendamento.pacote).selectinload(Pacote.cachorro)
        ).filter(
            and_(Agendamento.data_banho >= inicio, Agendamento.data_banho <= fim)
        ).order_by(Agendamento.data_banho.desc(), Agendamento.id.desc()).all()

        resultado = []
        for ag in agendamentos:
            info = (ag.extras or {}).get("info") if isinstance(ag.extras, dict) else None
            if not info or not str(info).strip():
                continue
            if ag.pacote and ag.pacote.ativo is False:
                continue
            pet = ag.pacote.pet_nome if ag.pacote else (ag.pet_nome_avulso or "Avulso")
            resultado.append({
                "banho_id": ag.id,
                "data_banho": ag.data_banho.isoformat(),
                "observacao": str(info).strip(),
                "valor_extra": float((ag.extras or {}).get("valor_extra") or 0),
                "status": _valor(ag.status_presenca),
                "pacote_id": ag.pacote_id,
                "cachorro": {"nome": pet},
            })

        return resultado

    def _nome_mes(self, mes: int) -> str:
        """Retorna nome do mês em português."""
        return _MESES[mes - 1] if 1 <= mes <= 12 else "Desconhecido"
