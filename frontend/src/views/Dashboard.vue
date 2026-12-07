<template>
  <div class="dashboard">
    <div class="page-header">
      <h1 class="page-title">Agenda</h1>
      <div class="periodo-filtro">
        <label for="periodo-select">Período</label>
        <select id="periodo-select" v-model="statsFiltro">
          <option value="dia">Dia</option>
          <option value="semana">Semana</option>
          <option value="mes">Mês</option>
          <option value="periodo">Período</option>
          <option value="ano">Ano</option>
        </select>
        <template v-if="statsFiltro === 'periodo'">
          <label class="sr-only" for="periodo-inicio">Data inicial do período</label>
          <input id="periodo-inicio" type="date" v-model="statsPeriodoInicio" class="periodo-data" />
          <span class="periodo-ate">até</span>
          <label class="sr-only" for="periodo-fim">Data final do período</label>
          <input id="periodo-fim" type="date" v-model="statsPeriodoFim" class="periodo-data" />
        </template>
      </div>
    </div>

    <div class="dashboard-main-grid">
      <div class="dashboard-col-left">
        <div class="stats-grid">
          <div class="stat-card">
            <div class="stat-icon">👥</div>
            <div class="stat-value">{{ totalClientesFiltrado }}</div>
            <div class="stat-label">Clientes</div>
          </div>
          <div class="stat-card">
            <div class="stat-icon">🐕</div>
            <div class="stat-value">{{ totalCachorrosFiltrado }}</div>
            <div class="stat-label">Cachorros</div>
          </div>
          <div class="stat-card">
            <div class="stat-icon">📦</div>
            <div class="stat-value">{{ pacotesAtivosFiltrados.length }}</div>
            <div class="stat-label">Pacotes Ativos</div>
          </div>
          <div class="stat-card">
            <div class="stat-icon">💰</div>
            <div class="stat-value">R$ {{ formatarValor(receitaPrevistaFiltrada) }}</div>
            <div class="stat-label">Receita Prevista</div>
          </div>
        </div>

        <div class="card">
          <div class="card-title"><span class="card-title-bar"></span>Calendário de Banhos</div>
          <CalendarioMes
            :banhos="diasComBanho"
            :data-selecionada="dataSelecionada"
            @data-selecionada="onDataSelecionada"
          />
        </div>
      </div>

      <div class="dashboard-col-right">
        <div class="card card-agendamentos">
          <div class="card-header-row">
            <div class="card-title" style="margin-bottom:0"><span class="card-title-bar"></span>Agendamentos — {{ formatarData(dataSelecionada) }}</div>
            <div class="ag-header-actions">
              <label class="sr-only" for="filtro-turno">Filtrar por turno</label>
              <select id="filtro-turno" v-model="turnoFiltro" @change="carregarAgendamentos()" class="select-turno">
                <option value="todos">Todos os turnos</option>
                <option value="manha">Manhã</option>
                <option value="tarde">Tarde</option>
              </select>
              <button @click="carregarAgendamentos()" class="btn-refresh">↻ Atualizar</button>
              <button @click="painelMotorista = true" class="btn-tela-cheia" title="Banhos do dia em tela cheia, para o motorista">
                <Icone nome="telaCheia" /> Tela cheia
              </button>
            </div>
          </div>
          <div v-if="agendamentosStore.agendamentosDashboard.length === 0" class="empty-state">
            Nenhum agendamento nesta data. Clique no calendário para ver outros dias.
          </div>
          <div v-else class="agendamentos-list">
            <template v-for="entry in agendamentosExibicao" :key="entry.tipo === 'divider' ? `divider-${entry.turno}` : entry.ag.id">
              <div v-if="entry.tipo === 'divider'" class="turno-divider">
                <span>{{ entry.turno === 'tarde' ? 'Tarde' : 'Manhã' }}</span>
              </div>
              <div
                v-else
                class="ag-card"
                :class="entry.ag.status_presenca"
                @click="editarAgendamento(entry.ag)"
              >
                <div class="ag-header">
                  <div>
                    <h4 class="ag-pet">
                      {{ entry.ag.pet_nome }}
                      <span v-if="entry.ag.busca" class="tag-busca" title="Precisa buscar">
                        <Icone nome="carro" />
                      </span>
                      <span v-if="temTosa(entry.ag.extras?.info)" class="tag-tosa" title="Tem tosa">
                        <Icone nome="tesoura" /> Tosa
                      </span>
                    </h4>
                    <p class="ag-cliente">{{ entry.ag.cliente_nome }}</p>
                  </div>
                  <span class="status-badge" :class="`status-${entry.ag.status_presenca}`">
                    <Icone :nome="iconeStatus(entry.ag.status_presenca)" />
                    {{ rotuloStatus(entry.ag.status_presenca).toUpperCase() }}
                  </span>
                </div>
              </div>
            </template>
          </div>
        </div>
      </div>
    </div>

    <div class="card">
      <div class="card-title">
        <span class="card-title-bar"></span>Pacotes Fechando — {{ formatarData(dataSelecionada) }}
      </div>
      <div v-if="pacotesFechadosHoje.length === 0" class="empty-state">
        Nenhum pacote se encerra nesta data
      </div>
      <div class="grid-3" v-else>
        <PacoteCard
          v-for="pacote in pacotesFechadosHoje"
          :key="pacote.id"
          :pacote="pacote"
          @pagar="abrirPagamento"
          @detalhes="verDetalhes"
        />
      </div>
    </div>

    <div class="card">
      <div class="card-title">
        <span class="card-title-bar"></span>Pacotes em Aberto
        <span v-if="pacotesEmAberto.length" class="contador-aberto">{{ pacotesEmAberto.length }}</span>
      </div>
      <div v-if="pacotesEmAberto.length === 0" class="empty-state">
        Nenhum pacote em aberto
      </div>
      <template v-else>
        <div class="grid-3">
          <PacoteCard
            v-for="pacote in pacotesEmAbertoVisiveis"
            :key="pacote.id"
            :pacote="pacote"
            @pagar="abrirPagamento"
            @detalhes="verDetalhes"
          />
        </div>
        <button
          v-if="pacotesEmAberto.length > LIMITE_EM_ABERTO"
          class="btn-mostrar-todos"
          @click="mostrarTodosEmAberto = !mostrarTodosEmAberto"
        >
          {{ mostrarTodosEmAberto ? 'Mostrar menos' : `Mostrar todos (${pacotesEmAberto.length})` }}
        </button>
      </template>
    </div>

    <div class="card">
      <div class="card-title">
        <span class="card-title-bar"></span>Pacotes Atrasados
        <span v-if="pacotesAtrasados.length" class="contador-atrasados">
          {{ pacotesAtrasados.length }}
        </span>
      </div>
      <div v-if="pacotesAtrasados.length === 0" class="empty-state">
        Nenhum pacote atrasado
      </div>
      <div class="grid-3" v-else>
        <PacoteCard
          v-for="pacote in pacotesAtrasados"
          :key="pacote.id"
          :pacote="pacote"
          @pagar="abrirPagamento"
          @detalhes="verDetalhes"
        />
      </div>
    </div>

    <PagamentoForm
      :show="showPagamento"
      :pacote="pacoteSelecionado"
      @close="showPagamento = false"
      @confirmar="confirmarPagamento"
    />

    <!-- Modal Editar Agendamento -->
    <div v-if="showModalEdit" class="modal-overlay" @click="showModalEdit = false">
      <div class="modal" @click.stop>
        <h3 class="modal-title">Editar Status — {{ agEdit.pet_nome }}</h3>
        <div class="form-group" v-if="!edicaoMultiPet">
          <label for="edit-status">Status</label>
          <select id="edit-status" v-model="agEdit.status_presenca">
            <option value="pendente">Pendente</option>
            <option value="concluido">Concluído</option>
            <option value="faltou">Faltou</option>
          </select>
        </div>

        <!-- Pacote com mais de um cachorro: um status por pet, pois cada um
             pode faltar individualmente no mesmo dia. -->
        <div class="form-group" v-else>
          <label>Status por pet</label>
          <div class="presencas-grid">
            <div class="presenca-pet" v-for="cachorro in agEdit.cachorros" :key="cachorro.id">
              <div class="presenca-pet-topo">
                <span class="presenca-pet-nome">{{ cachorro.nome }}</span>
                <span class="presenca-pet-valor">R$ {{ formatarValor(cachorro.valor) }}</span>
              </div>
              <label class="sr-only" :for="'edit-status-pet-' + cachorro.id">
                Status de presença de {{ cachorro.nome }}
              </label>
              <select :id="'edit-status-pet-' + cachorro.id" v-model="agEdit.presencas[cachorro.id]">
                <option value="pendente">Pendente</option>
                <option value="concluido">Concluído</option>
                <option value="faltou">Faltou</option>
              </select>
            </div>
          </div>
          <small class="helper-text">
            Banho do dia: R$ {{ formatarValor(valorDiaEdicao) }} — só os pets concluídos são cobrados.
          </small>
        </div>
        <div class="form-group">
          <label for="edit-turno">Turno</label>
          <select id="edit-turno" v-model="agEdit.turno">
            <option value="manha">Manhã</option>
            <option value="tarde">Tarde</option>
          </select>
        </div>
        <div class="form-group">
          <label for="edit-info">Itens Extra / Descrição</label>
          <input id="edit-info" v-model="agEdit.extras.info" placeholder="Ex: Tosa higiênica, Shampoo especial..." />
        </div>
        <div class="form-group">
          <label for="edit-valor-extra">Valor Extra (R$)</label>
          <input
            id="edit-valor-extra"
            type="number"
            step="0.01"
            v-model.number="agEdit.extras.valor_extra"
          />
        </div>
        <div class="modal-actions">
          <button @click="showModalEdit = false" class="btn btn-cancelar">Cancelar</button>
          <button @click="salvarAgendamento" class="btn btn-primario">Salvar</button>
        </div>
      </div>
    </div>
    <PainelMotorista
      v-if="painelMotorista"
      :data-inicial="dataSelecionada"
      @fechar="painelMotorista = false; carregarAgendamentos()"
    />
  </div>
</template>

<script setup>
import { formatarValor, valorDevido } from '../utils/valor.js'
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useClientesStore } from '../stores/clientes'
import { usePacotesStore } from '../stores/pacotes'
import PacoteCard from '../components/PacoteCard.vue'
import Icone from '../components/Icone.vue'
import { iconeStatus, rotuloStatus } from '../utils/status.js'
import CalendarioMes from '../components/CalendarioMes.vue'
import PagamentoForm from '../components/PagamentoForm.vue'
import PainelMotorista from '../components/PainelMotorista.vue'
import { temTosa } from '../utils/observacao.js'
import { useAgendamentosStore } from '../stores/agendamentos.js'
import { hojeLocal, formatarDataBR as formatarData } from '../utils/data.js'

const clientesStore = useClientesStore()
const pacotesStore = usePacotesStore()
const agendamentosStore = useAgendamentosStore()
const router = useRouter()

const dataSelecionada = ref(hojeLocal())
const showModalEdit = ref(false)
const agEdit = ref(null)
const showPagamento = ref(false)
const pacoteSelecionado = ref(null)
const turnoFiltro = ref('todos')
const painelMotorista = ref(false)

// Quando o filtro é "todos", agrupa manhã primeiro e tarde depois, com um
// separador entre os dois grupos (sem separador se algum grupo estiver vazio).
const agendamentosExibicao = computed(() => {
  const lista = agendamentosStore.agendamentosDashboard
  if (turnoFiltro.value !== 'todos') {
    return lista.map(ag => ({ tipo: 'item', ag }))
  }
  const manha = lista.filter(ag => ag.turno !== 'tarde')
  const tarde = lista.filter(ag => ag.turno === 'tarde')
  const resultado = manha.map(ag => ({ tipo: 'item', ag }))
  if (manha.length && tarde.length) {
    resultado.push({ tipo: 'divider', turno: 'tarde' })
  }
  resultado.push(...tarde.map(ag => ({ tipo: 'item', ag })))
  return resultado
})

// Filtro de período dos cards de estatística do topo
const statsFiltro = ref('mes')
const statsPeriodoInicio = ref('')
const statsPeriodoFim = ref('')

const statsRange = computed(() => {
  const hoje = new Date()
  hoje.setHours(0, 0, 0, 0)

  if (statsFiltro.value === 'dia') {
    const fim = new Date(hoje)
    fim.setHours(23, 59, 59, 999)
    return { inicio: hoje, fim }
  }
  if (statsFiltro.value === 'semana') {
    const diaSemana = hoje.getDay()
    const offsetSegunda = diaSemana === 0 ? 6 : diaSemana - 1
    const inicio = new Date(hoje)
    inicio.setDate(hoje.getDate() - offsetSegunda)
    const fim = new Date(inicio)
    fim.setDate(inicio.getDate() + 6)
    fim.setHours(23, 59, 59, 999)
    return { inicio, fim }
  }
  if (statsFiltro.value === 'ano') {
    return {
      inicio: new Date(hoje.getFullYear(), 0, 1),
      fim: new Date(hoje.getFullYear(), 11, 31, 23, 59, 59, 999)
    }
  }
  if (statsFiltro.value === 'periodo') {
    const inicio = statsPeriodoInicio.value ? new Date(`${statsPeriodoInicio.value}T00:00:00`) : new Date(0)
    const fim = statsPeriodoFim.value ? new Date(`${statsPeriodoFim.value}T23:59:59`) : new Date()
    return { inicio, fim }
  }
  // mes (padrão)
  return {
    inicio: new Date(hoje.getFullYear(), hoje.getMonth(), 1),
    fim: new Date(hoje.getFullYear(), hoje.getMonth() + 1, 0, 23, 59, 59, 999)
  }
})

function dentroDoPeriodo(dataStr) {
  if (!dataStr) return false
  // O backend envia timestamps UTC sem sufixo de fuso (ex.: "2026-07-04T03:43:49"),
  // que o JS interpretaria como hora local por padrão. Forçamos UTC para comparar corretamente.
  const temFuso = /Z$|[+-]\d{2}:\d{2}$/.test(dataStr)
  const d = new Date(temFuso ? dataStr : `${dataStr}Z`)
  return d >= statsRange.value.inicio && d <= statsRange.value.fim
}

const totalClientesFiltrado = computed(() =>
  clientesStore.clientes.filter(c => dentroDoPeriodo(c.criado_em)).length
)
const totalCachorrosFiltrado = computed(() =>
  clientesStore.clientes.reduce(
    (sum, c) => sum + (c.cachorros || []).filter(cc => dentroDoPeriodo(cc.criado_em)).length,
    0
  )
)
const pacotesAtivosFiltrados = computed(() =>
  pacotesStore.pacotesAtivos.filter(p => dentroDoPeriodo(p.criado_em))
)
const receitaPrevistaFiltrada = computed(() =>
  pacotesAtivosFiltrados.value.reduce((sum, p) => sum + valorDevido(p), 0)
)

// Data do último banho do pacote: é quando o ciclo se encerra, já que o
// pacote fecha assim que todos os agendamentos são resolvidos.
function dataFechamento(pacote) {
  const datas = (pacote.agendamentos || []).map(a => a.data_banho).filter(Boolean)
  return datas.length ? datas.sort().at(-1) : null
}

// Pacotes cujo ciclo termina no dia selecionado no calendário.
const pacotesFechadosHoje = computed(() =>
  pacotesStore.pacotes.filter(
    p => p.ativo && dataFechamento(p) === dataSelecionada.value
  )
)

// Em aberto: ainda devendo, sem estar atrasado (atrasado tem card próprio,
// senão o mesmo pacote apareceria nos dois lugares). Parcial também deve.
// Ordem: primeiro os que já fecharam e falta pagar, depois parcial, depois em
// aberto; dentro de cada grupo, o mais antigo primeiro.
const ORDEM_EM_ABERTO = { fechado: 0, parcial: 1, em_aberto: 2 }
const pacotesEmAberto = computed(() =>
  pacotesStore.pacotes
    .filter(p => p.ativo && p.status_pagamento in ORDEM_EM_ABERTO)
    .sort((a, b) =>
      ORDEM_EM_ABERTO[a.status_pagamento] - ORDEM_EM_ABERTO[b.status_pagamento] || a.id - b.id
    )
)
const LIMITE_EM_ABERTO = 6
const mostrarTodosEmAberto = ref(false)
const pacotesEmAbertoVisiveis = computed(() =>
  mostrarTodosEmAberto.value
    ? pacotesEmAberto.value
    : pacotesEmAberto.value.slice(0, LIMITE_EM_ABERTO)
)

// Dias com banho para marcar no calendário: agendamentos de todos os pacotes
// ativos, os banhos avulsos e os do dia carregado no painel.
const diasComBanho = computed(() => {
  const datas = new Set()
  for (const p of pacotesStore.pacotes) {
    if (!p.ativo) continue
    for (const a of p.agendamentos || []) if (a.data_banho) datas.add(a.data_banho.slice(0, 10))
  }
  for (const a of agendamentosStore.avulsos) if (a.data_banho) datas.add(a.data_banho.slice(0, 10))
  for (const a of agendamentosStore.agendamentosDashboard) if (a.data_banho) datas.add(a.data_banho.slice(0, 10))
  return [...datas].map(data_banho => ({ data_banho }))
})

// Atrasado: o cliente já iniciou um pacote novo sem ter quitado este.
const pacotesAtrasados = computed(() =>
  pacotesStore.pacotes.filter(p => p.ativo && p.status_pagamento === 'atrasado')
)
const banhosRecentes = computed(() => {
  const banhos = []
  pacotesStore.pacotes.forEach(p => {
    if (p.banhos) banhos.push(...p.banhos.map(b => ({ ...b, pacote_id: p.id })))
  })
  return banhos.sort((a, b) => new Date(b.data_banho) - new Date(a.data_banho)).slice(0, 5)
})

function abrirPagamento(pacote) {
  pacoteSelecionado.value = pacote
  showPagamento.value = true
}
function verDetalhes(pacote) {
  router.push(`/pacotes/${pacote.id}`)
}
async function confirmarPagamento(dados) {
  try {
    await pacotesStore.registrarPagamento(dados.pacote_id, {
      valor_pago: dados.valor_pago,
      data_pagamento: dados.data_pagamento,
      tipo_pagamento: dados.tipo_pagamento,
      fechar_pacote: false
    })
    showPagamento.value = false
    alert('Pagamento registrado com sucesso!')
  } catch (err) {
    alert('Erro ao registrar pagamento: ' + (err.response?.data?.detail || err.message || err))
  }
}
async function carregarAgendamentos() {
  try {
    const turno = turnoFiltro.value === 'todos' ? null : turnoFiltro.value
    await agendamentosStore.fetchDashboard(dataSelecionada.value, turno)
  } catch (err) {
    alert('Erro ao carregar agendamentos: ' + err.message)
  }
}
function onDataSelecionada(data) {
  dataSelecionada.value = data
  carregarAgendamentos()
}
function editarAgendamento(ag) {
  // Garante que 'extras' seja um objeto com as chaves esperadas
  const extras = ag.extras || {}
  // Pacote com mais de um cachorro: cada pet tem seu próprio status, já que
  // um pode faltar e o outro não. O backend manda o status atual de cada um
  // em 'cachorros[].status'.
  const presencas = {}
  for (const c of ag.cachorros || []) {
    presencas[c.id] = c.status || 'pendente'
  }
  agEdit.value = {
    ...ag,
    turno: ag.turno || 'manha',
    presencas,
    extras: {
      info: extras.info || '',
      valor_extra: extras.valor_extra || 0
    }
  }
  showModalEdit.value = true
}

// Só faz sentido marcar pet a pet quando o pacote tem mais de um cachorro.
const edicaoMultiPet = computed(() => (agEdit.value?.cachorros?.length || 0) > 1)

// Prévia do valor do dia: soma apenas os pets marcados como concluídos.
const valorDiaEdicao = computed(() =>
  (agEdit.value?.cachorros || []).reduce(
    (soma, c) => (agEdit.value.presencas?.[c.id] === 'concluido' ? soma + (c.valor || 0) : soma),
    0
  )
)
async function salvarAgendamento() {
  try {
    const payload = {
      turno: agEdit.value.turno,
      extras: agEdit.value.extras
    }
    // Com vários pets, manda o status individual — o backend deriva daí o
    // status do dia. Com um pet só, segue mandando o status do agendamento.
    if (edicaoMultiPet.value) {
      payload.presencas = { ...agEdit.value.presencas }
    } else {
      payload.status_presenca = agEdit.value.status_presenca
    }
    await agendamentosStore.updateStatus(agEdit.value.id, payload)
    showModalEdit.value = false
    alert('Agendamento atualizado!')
  } catch (err) {
    alert('Erro ao salvar: ' + (err.response?.data?.detail || err.message))
  }
}
onMounted(async () => {
  clientesStore.fetchClientes()
  pacotesStore.fetchPacotes({ incluir_inativos: true })
  agendamentosStore.fetchAvulsos()
  await carregarAgendamentos()
})
</script>

<style scoped>
/* ── VARIÁVEIS DO TEMA RECANTO ── */
.dashboard {
  --marrom:        #3b2a1a;
  --marrom-medio:  #5a3e28;
  --marrom-claro:  #8b6340;
  --dourado:       #d4a843;
  --dourado-claro: #f5e4a8;
  --dourado-bg:    #fdf6e3;
  --verde:         #6b8f4e;
  --verde-claro:   #a8c47a;
  --verde-bg:      #eef4e6;
  --creme:         #faf6ef;
  --creme-escuro:  #f0e8d8;
  --text:          #2e1e0f;
  --text-muted:    #7a6251;
  --white:         #ffffff;
  --radius:        10px;
  --shadow:        0 2px 12px rgba(59,42,26,0.1);
}

.page-header {
  margin-bottom: 1.5rem;
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 0.75rem;
}

.page-title {
  font-size: 1.6rem;
  font-weight: 800;
  color: var(--marrom);
  border-left: 5px solid var(--dourado);
  padding-left: 0.75rem;
}

.periodo-filtro {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 0.5rem;
}
.periodo-filtro label {
  font-weight: 700;
  font-size: 0.85rem;
  color: var(--marrom);
}
.periodo-filtro select,
.periodo-filtro .periodo-data {
  padding: 0.5rem 0.75rem;
  border: 2px solid var(--creme-escuro);
  border-radius: 7px;
  font-size: 0.85rem;
  font-weight: 700;
  color: var(--marrom);
  background: var(--creme);
  transition: border-color 0.15s;
}
.periodo-filtro select:focus,
.periodo-filtro .periodo-data:focus {
  border-color: var(--dourado);
  outline: none;
}
.periodo-ate { font-size: 0.85rem; color: var(--text-muted); font-weight: 600; }

/* LAYOUT PRINCIPAL: KPIs + Calendário à esquerda, Agendamentos à direita (altura total) */
.dashboard-main-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 1.2rem;
  margin-bottom: 1.2rem;
  align-items: stretch;
}
.dashboard-col-left {
  display: flex;
  flex-direction: column;
  gap: 1.2rem;
}
.dashboard-col-right {
  display: flex;
  flex-direction: column;
}
.dashboard-col-left .card,
.dashboard-col-right .card {
  margin-bottom: 0;
}
.card-agendamentos {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: 480px;
}
.card-agendamentos .empty-state {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
}

/* STATS (compactos, 2 por linha) */
.stats-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 0.75rem;
}
.stat-card {
  background: var(--white);
  border-radius: var(--radius);
  padding: 0.9rem 0.7rem;
  text-align: center;
  box-shadow: var(--shadow);
  border-top: 4px solid var(--dourado);
  transition: transform 0.2s;
}
.stat-card:nth-child(2) { border-top-color: var(--verde); }
.stat-card:nth-child(3) { border-top-color: var(--marrom-claro); }
.stat-card:nth-child(4) { border-top-color: var(--verde-claro); }
.stat-card:hover { transform: translateY(-3px); }
.stat-icon { font-size: 1.3rem; margin-bottom: 0.25rem; }
.stat-value { font-size: 1.25rem; font-weight: 800; color: var(--marrom); line-height: 1.1; }
.stat-label { color: var(--text-muted); font-size: 0.68rem; font-weight: 700; margin-top: 3px; text-transform: uppercase; letter-spacing: 0.4px; }

/* GRID */
.grid-3 { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 300px), 1fr)); gap: 1rem; }

/* CARD */
.card {
  background: var(--white);
  border-radius: var(--radius);
  padding: 1.4rem;
  box-shadow: var(--shadow);
  margin-bottom: 1.2rem;
}
.card-title {
  font-size: 1rem;
  font-weight: 800;
  color: var(--marrom);
  margin-bottom: 1rem;
  display: flex;
  align-items: center;
  gap: 8px;
}
.card-title-bar {
  display: inline-block;
  width: 4px; height: 16px;
  background: var(--dourado);
  border-radius: 2px;
  flex-shrink: 0;
}
/* Quantidade de pacotes atrasados, destacada ao lado do título. */
.contador-atrasados {
  background: #fdeaea;
  color: #b94040;
  font-size: 0.75rem;
  font-weight: 800;
  padding: 2px 9px;
  border-radius: 999px;
}
.contador-aberto {
  background: var(--dourado-claro);
  color: #6b4c00;
  font-size: 0.75rem;
  font-weight: 800;
  padding: 2px 9px;
  border-radius: 999px;
}
.btn-mostrar-todos {
  display: block;
  margin: 1rem auto 0;
  padding: 0.5rem 1.2rem;
  background: var(--creme-escuro);
  color: var(--marrom);
  border: none;
  border-radius: 7px;
  font-weight: 700;
  cursor: pointer;
}
.btn-mostrar-todos:hover { background: var(--dourado-claro); }
.card-header-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 0.6rem;
  margin-bottom: 1rem;
}

/* AÇÕES DO CARD DE AGENDAMENTOS */
.ag-header-actions {
  display: flex;
  align-items: center;
  flex-shrink: 0;
  gap: 0.6rem;
}
.btn-tela-cheia {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 6px 12px;
  border-radius: 8px;
  border: 1.5px solid var(--marrom);
  background: var(--marrom);
  color: var(--white);
  font-size: 0.85rem;
  font-weight: 600;
  cursor: pointer;
  white-space: nowrap;
}
.btn-tela-cheia:hover {
  background: var(--marrom-medio);
}

.select-turno {
  padding: 0.5rem 0.75rem;
  border: 2px solid var(--creme-escuro);
  border-radius: 7px;
  font-size: 0.85rem;
  font-weight: 700;
  color: var(--marrom);
  background: var(--creme);
  transition: border-color 0.15s;
}
.select-turno:focus {
  border-color: var(--dourado);
  outline: none;
}

/* BOTÃO REFRESH */
.btn-refresh {
  background: var(--creme-escuro);
  border: 1px solid var(--creme-escuro);
  color: var(--marrom);
  padding: 6px 14px;
  border-radius: 6px;
  font-size: 0.85rem;
  font-weight: 700;
  cursor: pointer;
  transition: background 0.15s;
}
.btn-refresh:hover { background: var(--dourado-claro); }

/* EMPTY */
.empty-state {
  text-align: center;
  color: var(--text-muted);
  padding: 2rem;
  font-style: italic;
  font-size: 0.95rem;
}

/* AGENDAMENTOS */
.agendamentos-list {
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
  flex: 1;
  overflow-y: auto;
  padding-right: 4px;
}
.turno-divider {
  display: flex;
  align-items: center;
  gap: 0.6rem;
  margin: 0.2rem 0;
  color: var(--text-muted);
  font-size: 0.78rem;
  font-weight: 800;
  text-transform: uppercase;
  letter-spacing: 0.5px;
}
.turno-divider::before,
.turno-divider::after {
  content: '';
  flex: 1;
  height: 1px;
  background: var(--creme-escuro);
}
.ag-card {
  background: var(--creme);
  border: 1px solid var(--creme-escuro);
  border-radius: var(--radius);
  padding: 1rem 1.2rem;
  border-left: 4px solid var(--dourado);
  cursor: pointer;
  transition: transform 0.15s, box-shadow 0.15s;
}
.ag-card:hover { transform: translateY(-2px); box-shadow: var(--shadow); }
.ag-card.pendente  { border-left-color: #d4a843; }
.ag-card.concluido { border-left-color: var(--verde); background: var(--verde-bg); }
.ag-card.faltou    { border-left-color: #b94040; background: #fdf0f0; }
.ag-header { display: flex; justify-content: space-between; align-items: flex-start; }
.ag-pet { font-size: 1rem; font-weight: 800; color: var(--marrom); margin: 0; }
.tag-busca {
  display: inline-flex; align-items: center; justify-content: center;
  margin-left: 6px; width: 22px; height: 22px; border-radius: 50%;
  background: var(--marrom); color: var(--dourado-claro);
  vertical-align: middle;
}
.tag-busca .icone { width: 14px; height: 14px; vertical-align: 0; }
.tag-tosa {
  display: inline-flex; align-items: center; gap: 3px;
  margin-left: 6px; padding: 1px 7px;
  border-radius: 999px;
  background: var(--marrom); color: var(--dourado-claro);
  font-size: 0.7rem; font-weight: 700; vertical-align: middle;
}
.ag-cliente { color: var(--text-muted); font-size: 0.85rem; margin: 2px 0 0; }

.status-badge {
  display: inline-flex; align-items: center; gap: 0.3rem;
  padding: 3px 10px;
  border-radius: 5px;
  font-size: 0.72rem;
  font-weight: 800;
  letter-spacing: 0.5px;
}
.status-pendente  { background: var(--dourado-claro); color: #6b4c00; }
.status-concluido { background: var(--verde-bg); color: var(--verde); }
.status-faltou    { background: #fdeaea; color: #b94040; }

/* MODAL */
.modal-overlay {
  position: fixed; inset: 0;
  background: rgba(0,0,0,0.45);
  display: flex; align-items: center; justify-content: center;
  z-index: 1000;
}
.modal {
  background: var(--white);
  padding: 2rem;
  border-radius: var(--radius);
  max-width: 480px; width: 90%;
  max-height: 80vh; overflow-y: auto;
  border-top: 5px solid var(--dourado);
  box-shadow: 0 8px 32px rgba(59,42,26,0.2);
}
.modal-title { font-size: 1.1rem; font-weight: 800; color: var(--marrom); margin-bottom: 1.2rem; }

.form-group { margin-bottom: 1rem; }
.form-group label {
  display: block; margin-bottom: 0.3rem;
  font-weight: 700; font-size: 0.9rem; color: var(--marrom);
}
.form-group select,
.form-group input,
.form-group textarea {
  width: 100%; padding: 0.6rem 0.75rem;
  border: 2px solid var(--creme-escuro);
  border-radius: 7px; font-size: 0.95rem;
  color: var(--text); background: var(--creme);
  transition: border-color 0.15s, box-shadow 0.15s;
  box-sizing: border-box;
}
.form-group select:focus,
.form-group textarea:focus { border-color: var(--dourado); outline: none; }
.field-hint { font-size: 0.78rem; color: var(--text-muted); margin-top: 4px; display: block; }

.modal-actions { display: flex; gap: 0.75rem; margin-top: 1.5rem; }
.btn { padding: 0.65rem 1.2rem; border: none; border-radius: 7px; font-weight: 700; cursor: pointer; font-size: 0.95rem; transition: all 0.15s; }
.btn-primario { background: var(--marrom); color: var(--dourado); flex: 1; }
.btn-primario:hover { background: var(--marrom-medio); }
.btn-cancelar { background: var(--creme-escuro); color: var(--marrom); flex: 1; }
.btn-cancelar:hover { background: #e0d5c2; }

@media (max-width: 900px) {
  .dashboard-main-grid { grid-template-columns: 1fr; }
  .card-agendamentos { min-height: 320px; }
}
</style>
