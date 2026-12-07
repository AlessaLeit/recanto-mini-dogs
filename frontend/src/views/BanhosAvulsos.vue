<template>
  <div class="avulsos-view">
    <div class="page-header">
      <h1 class="page-title">Banhos Avulsos</h1>
    </div>

    <div class="form-card">
      <div class="card-title"><span class="card-title-bar"></span>Novo Banho Avulso</div>
      <form @submit.prevent="registrar" class="form-grid">
        <div class="form-group">
          <label for="av-cachorro">Nome do Cachorro</label>
          <input id="av-cachorro" v-model="form.pet_nome_avulso" placeholder="Ex: Rex" required />
        </div>
        <div class="form-group">
          <label for="av-cliente">Nome do Cliente</label>
          <input id="av-cliente" v-model="form.cliente_nome_avulso" placeholder="Ex: Maria Silva" required />
        </div>
        <div class="form-group">
          <label for="av-data">Data do Banho</label>
          <input id="av-data" v-model="form.data_banho" type="date" required />
        </div>
        <div class="form-group">
          <label for="av-turno">Turno</label>
          <select id="av-turno" v-model="form.turno">
            <option value="manha">Manhã</option>
            <option value="tarde">Tarde</option>
          </select>
        </div>
        <div class="form-group">
          <label for="av-valor">Valor (R$)</label>
          <input id="av-valor" v-model.number="form.valor_avulso" type="number" step="0.01" min="0" placeholder="Ex: 60,00" required />
        </div>
        <div class="form-group form-group-wide">
          <label for="av-obs">Observação</label>
          <input id="av-obs" v-model="form.observacao" placeholder="Ex: Tosa higiênica (deixe em branco se for só banho)" />
        </div>
        <label class="opcao-busca form-group-wide" :class="{ ligada: form.busca_avulso }">
          <input type="checkbox" v-model="form.busca_avulso" />
          <Icone nome="carro" />
          Precisa buscar o cachorro
        </label>
        <div class="form-actions">
          <button type="submit" class="btn btn-primario" :disabled="salvando">
            {{ salvando ? 'Salvando...' : '+ Registrar Banho Avulso' }}
          </button>
        </div>
      </form>
    </div>

    <div class="lista-card">
      <div class="card-title"><span class="card-title-bar"></span>Banhos Avulsos Registrados</div>

      <div class="filtros" v-if="avulsos.length">
        <div class="busca">
          <Icone nome="busca" class="busca-icone" />
          <input v-model="busca" type="text" placeholder="Buscar por cachorro ou cliente..." aria-label="Buscar banho avulso por cachorro ou cliente" />
          <button v-if="busca" class="busca-limpar" @click="busca = ''" aria-label="Limpar busca"><Icone nome="fechar" /></button>
        </div>
        <select v-model="filtroMes" aria-label="Filtrar por mês">
          <option value="">Todos os meses</option>
          <option v-for="m in mesesDisponiveis" :key="m.chave" :value="m.chave">{{ m.rotulo }}</option>
        </select>
        <select v-model="filtroPagamento" aria-label="Filtrar por pagamento">
          <option value="todos">Todos os pagamentos</option>
          <option value="a_pagar">A pagar</option>
          <option value="pagos">Pagos</option>
        </select>
        <select v-model="filtroAviso" aria-label="Filtrar por aviso de pronto">
          <option value="todos">Avisados e não avisados</option>
          <option value="nao">Não avisados</option>
          <option value="sim">Avisados</option>
        </select>
      </div>

      <div class="resumo" v-if="avulsos.length && filtrados.length">
        <span><strong>{{ filtrados.length }}</strong> {{ filtrados.length === 1 ? 'banho' : 'banhos' }}</span>
        <span>Total <strong>R$ {{ formatarValor(resumo.total) }}</strong></span>
        <span class="resumo-pago">Recebido <strong>R$ {{ formatarValor(resumo.recebido) }}</strong></span>
        <span class="resumo-aberto" v-if="resumo.aReceber > 0">A receber <strong>R$ {{ formatarValor(resumo.aReceber) }}</strong></span>
      </div>

      <div v-if="loading" class="empty-state">Carregando...</div>
      <div v-else-if="avulsos.length === 0" class="empty-state">Nenhum banho avulso registrado ainda.</div>
      <div v-else-if="filtrados.length === 0" class="empty-state">Nenhum banho avulso encontrado com esses filtros.</div>
      <div v-else class="tabela-wrap">
      <table class="avulsos-table">
        <thead>
          <tr>
            <th>Cachorro / Cliente</th>
            <th>Data</th>
            <th>Turno</th>
            <th>Valor</th>
            <th>Observação</th>
            <th>Status</th>
            <th>Avisado</th>
            <th>Pagamento</th>
            <th>Ações</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="ag in filtrados" :key="ag.id">
            <td class="col-nome">
              <strong>{{ ag.pet_nome_avulso }}</strong>
              <span v-if="ag.busca_avulso" class="tag-busca" title="Precisa buscar"><Icone nome="carro" /></span>
              <div class="sub">{{ ag.cliente_nome_avulso }}</div>
            </td>
            <td data-label="Data">{{ formatarData(ag.data_banho) }}</td>
            <td data-label="Turno">{{ ag.turno === 'tarde' ? 'Tarde' : 'Manhã' }}</td>
            <td data-label="Valor" :class="{ 'valor-zero': !ag.valor_avulso }">R$ {{ formatarValor(ag.valor_avulso) }}</td>
            <td data-label="Observação" class="col-obs" :class="{ 'sem-obs': !ag.extras?.info }">{{ ag.extras?.info || '-' }}</td>
            <td data-label="Status">
              <span class="status-select-wrap" :class="ag.status_presenca">
              <Icone :nome="iconeStatus(ag.status_presenca)" class="status-select-icone" />
              <select
                :id="'status-avulso-' + ag.id"
                :aria-label="`Status de presença de ${ag.pet_nome_avulso || 'banho avulso'}`"
                :value="ag.status_presenca"
                @change="mudarStatus(ag, $event.target.value)"
                class="status-select"
                :class="ag.status_presenca"
              >
                <option value="pendente">Pendente</option>
                <option value="concluido">Concluído</option>
                <option value="faltou">Faltou</option>
              </select>
              </span>
            </td>
            <td data-label="Avisado">
              <button
                type="button"
                class="aviso-pill"
                :class="{ avisado: ag.avisado_em }"
                :title="ag.avisado_em ? 'Clique para desfazer o aviso' : 'Clique quando avisar o dono que o cachorro está pronto'"
                @click="mudarAviso(ag, !ag.avisado_em)"
              >
                <Icone :nome="ag.avisado_em ? 'check' : 'mensagem'" />
                <span v-if="ag.avisado_em">Avisado <small>{{ formatarAviso(ag.avisado_em) }}</small></span>
                <span v-else>Não avisado</span>
              </button>
            </td>
            <td data-label="Pagamento">
              <button
                type="button"
                class="pagamento-pill"
                :class="ag.pago_avulso ? 'pago' : 'a-pagar'"
                :title="ag.pago_avulso ? 'Clique para corrigir ou desmarcar o pagamento' : 'Clique para registrar o pagamento'"
                @click="abrirPagamento(ag)"
              >
                <Icone :nome="ag.pago_avulso ? 'check' : 'dinheiro'" />
                {{ ag.pago_avulso ? 'Pago' : 'A pagar' }}
              </button>
              <div v-if="ag.pago_avulso && (ag.forma_pagamento_avulso || ag.pago_avulso_em)" class="sub pagamento-detalhe">
                {{ [rotuloForma(ag.forma_pagamento_avulso), formatarDataCurta(ag.pago_avulso_em)].filter(Boolean).join(' · ') }}
              </div>
            </td>
            <td class="col-acoes">
              <button @click="abrirEdicao(ag)" class="btn-acao btn-acao-editar" title="Editar" aria-label="Editar"><Icone nome="editar" /></button>
              <button @click="confirmarRemover(ag)" class="btn-acao btn-acao-perigo" title="Excluir" aria-label="Excluir"><Icone nome="lixeira" /></button>
            </td>
          </tr>
        </tbody>
      </table>
      </div>
    </div>

    <!-- Modal Editar -->
    <div class="modal-overlay" v-if="editando" @click="editando = null">
      <div class="modal modal-editar" @click.stop>
        <h3 class="modal-title">Editar Banho Avulso</h3>
        <form @submit.prevent="salvarEdicao" class="form-editar">
          <div class="form-group">
            <label for="ed-cachorro">Nome do Cachorro</label>
            <input id="ed-cachorro" v-model="editando.pet_nome_avulso" required />
          </div>
          <div class="form-group">
            <label for="ed-cliente">Nome do Cliente</label>
            <input id="ed-cliente" v-model="editando.cliente_nome_avulso" required />
          </div>
          <div class="form-group">
            <label for="ed-data">Data do Banho</label>
            <input id="ed-data" v-model="editando.data_banho" type="date" required />
          </div>
          <div class="form-group">
            <label for="ed-turno">Turno</label>
            <select id="ed-turno" v-model="editando.turno">
              <option value="manha">Manhã</option>
              <option value="tarde">Tarde</option>
            </select>
          </div>
          <div class="form-group">
            <label for="ed-valor">Valor (R$)</label>
            <input id="ed-valor" v-model.number="editando.valor_avulso" type="number" step="0.01" min="0" required />
          </div>
          <div class="form-group">
            <label for="ed-obs">Observação</label>
            <input id="ed-obs" v-model="editando.observacao" placeholder="Deixe em branco se for só banho" />
          </div>
          <label class="opcao-busca" :class="{ ligada: editando.busca_avulso }">
            <input type="checkbox" v-model="editando.busca_avulso" />
            <Icone nome="carro" />
            Precisa buscar o cachorro
          </label>
          <div class="modal-actions">
            <button type="button" @click="editando = null" class="btn btn-cancelar">Cancelar</button>
            <button type="submit" class="btn btn-primario" :disabled="salvandoEdicao">
              {{ salvandoEdicao ? 'Salvando...' : 'Salvar' }}
            </button>
          </div>
        </form>
      </div>
    </div>

    <!-- Modal Pagamento -->
    <div class="modal-overlay" v-if="pagando" @click="pagando = null">
      <div class="modal" @click.stop role="dialog" aria-labelledby="titulo-pagamento">
        <h3 class="modal-title" id="titulo-pagamento">{{ pagando.jaPago ? 'Pagamento do banho' : 'Registrar pagamento' }}</h3>
        <p class="modal-info">
          <strong>{{ pagando.ag.pet_nome_avulso }}</strong> ({{ pagando.ag.cliente_nome_avulso }}) —
          banho de {{ formatarData(pagando.ag.data_banho) }} ·
          <strong>R$ {{ formatarValor(pagando.ag.valor_avulso) }}</strong>
        </p>
        <form @submit.prevent="salvarPagamento" class="form-pagamento">
          <div class="form-group">
            <span class="rotulo-campo" id="rotulo-forma">Forma de pagamento</span>
            <div class="formas" role="radiogroup" aria-labelledby="rotulo-forma">
              <label v-for="f in FORMAS" :key="f.valor" class="forma-opcao" :class="{ ativa: pagando.forma === f.valor }">
                <input type="radio" name="forma-avulso" :value="f.valor" v-model="pagando.forma" />
                {{ f.rotulo }}
              </label>
            </div>
          </div>
          <div class="form-group">
            <label for="pag-data">Data do pagamento</label>
            <input id="pag-data" v-model="pagando.data" type="date" required />
          </div>
          <div class="modal-actions">
            <button type="button" @click="pagando = null" class="btn btn-cancelar">Cancelar</button>
            <button type="submit" class="btn btn-primario" :disabled="salvandoPagamento">
              {{ salvandoPagamento ? 'Salvando...' : (pagando.jaPago ? 'Salvar' : 'Confirmar pago') }}
            </button>
          </div>
          <button v-if="pagando.jaPago" type="button" class="btn-desmarcar" :disabled="salvandoPagamento" @click="desmarcarPagamento">
            Desmarcar: voltar para "A pagar"
          </button>
        </form>
      </div>
    </div>

    <!-- Modal Confirmar Exclusão -->
    <div class="modal-overlay" v-if="removendo" @click="removendo = null">
      <div class="modal" @click.stop>
        <h3 class="modal-title">Confirmar Exclusão</h3>
        <p class="modal-info">
          Excluir o banho avulso de <strong>{{ removendo.pet_nome_avulso }}</strong> ({{ removendo.cliente_nome_avulso }})
          em <strong>{{ formatarData(removendo.data_banho) }}</strong>?
        </p>
        <div class="modal-actions">
          <button @click="removendo = null" class="btn btn-cancelar">Cancelar</button>
          <button @click="executarRemover" class="btn btn-perigo">Excluir</button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { formatarValor } from '../utils/valor.js'
import Icone from '../components/Icone.vue'
import { iconeStatus } from '../utils/status.js'
import { ref, computed, onMounted } from 'vue'
import { useAgendamentosStore } from '../stores/agendamentos.js'
import { storeToRefs } from 'pinia'
import { hojeLocal } from '../utils/data.js'

const agendamentosStore = useAgendamentosStore()
const { avulsos } = storeToRefs(agendamentosStore)

const loading = ref(false)
const salvando = ref(false)
const removendo = ref(null)
const editando = ref(null)
const salvandoEdicao = ref(false)

// ── Busca e filtros da lista ──
const busca = ref('')
const filtroMes = ref('')
const filtroPagamento = ref('todos')
const filtroAviso = ref('todos')
const MESES = ['Janeiro', 'Fevereiro', 'Março', 'Abril', 'Maio', 'Junho', 'Julho',
  'Agosto', 'Setembro', 'Outubro', 'Novembro', 'Dezembro']
const normalizar = (t) => String(t || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase()

const mesesDisponiveis = computed(() => {
  const chaves = [...new Set(avulsos.value.map(a => String(a.data_banho || '').slice(0, 7)).filter(Boolean))]
  return chaves.sort().reverse().map(chave => {
    const [ano, mes] = chave.split('-').map(Number)
    return { chave, rotulo: `${MESES[mes - 1]}/${ano}` }
  })
})

const filtrados = computed(() => {
  const termo = normalizar(busca.value.trim())
  return avulsos.value.filter(a => {
    if (termo && !normalizar(`${a.pet_nome_avulso} ${a.cliente_nome_avulso}`).includes(termo)) return false
    if (filtroMes.value && !String(a.data_banho || '').startsWith(filtroMes.value)) return false
    if (filtroPagamento.value === 'pagos' && !a.pago_avulso) return false
    if (filtroPagamento.value === 'a_pagar' && a.pago_avulso) return false
    if (filtroAviso.value === 'sim' && !a.avisado_em) return false
    if (filtroAviso.value === 'nao' && a.avisado_em) return false
    return true
  })
})

// Banho em que o cachorro faltou não é cobrado, então fica fora dos totais.
const resumo = computed(() => {
  let total = 0, recebido = 0
  for (const a of filtrados.value) {
    if (a.status_presenca === 'faltou') continue
    const valor = Number(a.valor_avulso) || 0
    total += valor
    if (a.pago_avulso) recebido += valor
  }
  return { total, recebido, aReceber: total - recebido }
})

function mensagemErro(err) {
  return err.response?.data?.detail || err.message || err
}

function formDefault() {
  return {
    pet_nome_avulso: '',
    cliente_nome_avulso: '',
    data_banho: hojeLocal(),
    turno: 'manha',
    valor_avulso: null,
    observacao: '',
    busca_avulso: false
  }
}

const form = ref(formDefault())

function formatarData(dataStr) {
  return new Date(dataStr + 'T00:00:00').toLocaleDateString('pt-BR')
}

async function carregar() {
  loading.value = true
  try {
    await agendamentosStore.fetchAvulsos()
  } catch (err) {
    alert('Erro ao carregar banhos avulsos: ' + err.message)
  } finally {
    loading.value = false
  }
}

async function registrar() {
  if (!(Number(form.value.valor_avulso) > 0) &&
      !confirm('O valor está R$ 0,00. Registrar o banho sem valor mesmo assim?')) return
  salvando.value = true
  try {
    await agendamentosStore.criarAvulso({ ...form.value })
    form.value = formDefault()
    alert('Banho avulso registrado com sucesso!')
  } catch (err) {
    alert('Erro ao registrar banho avulso: ' + (err.response?.data?.detail || err.message))
  } finally {
    salvando.value = false
  }
}

async function mudarStatus(ag, novoStatus) {
  try {
    await agendamentosStore.atualizarAvulso(ag.id, { status_presenca: novoStatus })
    ag.status_presenca = novoStatus
  } catch (err) {
    alert('Erro ao atualizar status: ' + mensagemErro(err))
  }
}

const FORMAS = [
  { valor: 'pix', rotulo: 'Pix' },
  { valor: 'dinheiro', rotulo: 'Dinheiro' },
  { valor: 'cartao_debito', rotulo: 'Débito' },
  { valor: 'cartao_credito', rotulo: 'Crédito' },
  { valor: 'outro', rotulo: 'Outro' },
]
function formatarDataCurta(data) {
  if (!data) return ''
  const [, m, d] = String(data).slice(0, 10).split('-')
  return `${d}/${m}`
}
function rotuloForma(forma) {
  return FORMAS.find(f => f.valor === forma)?.rotulo || ''
}

// Pagamento do avulso: escolhe forma e dia (para o caixa do mês). Clicar em
// "Pago" reabre a janela para corrigir ou desmarcar.
const pagando = ref(null)
const salvandoPagamento = ref(false)

function abrirPagamento(ag) {
  pagando.value = {
    ag,
    jaPago: !!ag.pago_avulso,
    forma: ag.forma_pagamento_avulso || 'pix',
    data: ag.pago_avulso_em ? String(ag.pago_avulso_em).slice(0, 10) : hojeLocal(),
  }
}

async function salvarPagamento() {
  const p = pagando.value
  if (!p) return
  salvandoPagamento.value = true
  try {
    await agendamentosStore.atualizarAvulso(p.ag.id, {
      pago_avulso: true,
      forma_pagamento_avulso: p.forma,
      pago_avulso_em: p.data,
    })
    pagando.value = null
  } catch (err) {
    alert('Erro ao registrar pagamento: ' + mensagemErro(err))
  } finally {
    salvandoPagamento.value = false
  }
}

async function desmarcarPagamento() {
  const p = pagando.value
  if (!p) return
  salvandoPagamento.value = true
  try {
    await agendamentosStore.atualizarAvulso(p.ag.id, { pago_avulso: false })
    pagando.value = null
  } catch (err) {
    alert('Erro ao desmarcar pagamento: ' + mensagemErro(err))
  } finally {
    salvandoPagamento.value = false
  }
}

function abrirEdicao(ag) {
  editando.value = {
    id: ag.id,
    pet_nome_avulso: ag.pet_nome_avulso || '',
    cliente_nome_avulso: ag.cliente_nome_avulso || '',
    data_banho: String(ag.data_banho || '').slice(0, 10),
    turno: ag.turno || 'manha',
    valor_avulso: Number(ag.valor_avulso) || 0,
    observacao: ag.extras?.info || '',
    busca_avulso: !!ag.busca_avulso,
    extras: ag.extras || {}
  }
}

async function salvarEdicao() {
  const e = editando.value
  if (!e) return
  if (!(Number(e.valor_avulso) > 0) &&
      !confirm('O valor está R$ 0,00. Salvar o banho sem valor mesmo assim?')) return
  salvandoEdicao.value = true
  try {
    await agendamentosStore.atualizarAvulso(e.id, {
      pet_nome_avulso: e.pet_nome_avulso,
      cliente_nome_avulso: e.cliente_nome_avulso,
      data_banho: e.data_banho,
      turno: e.turno,
      valor_avulso: e.valor_avulso,
      busca_avulso: e.busca_avulso,
      extras: { ...e.extras, info: e.observacao.trim() }
    })
    editando.value = null
  } catch (err) {
    alert('Erro ao salvar: ' + mensagemErro(err))
  } finally {
    salvandoEdicao.value = false
  }
}

async function mudarAviso(ag, avisado) {
  try {
    await agendamentosStore.atualizarAvulso(ag.id, { avisado })
  } catch (err) {
    alert('Erro ao atualizar aviso: ' + mensagemErro(err))
  }
}

// O backend grava em UTC sem fuso: força UTC e mostra no horário local.
// Hoje mostra só a hora; outro dia mostra dia/mês e hora.
function formatarAviso(iso) {
  const temFuso = /Z$|[+-]\d{2}:\d{2}$/.test(iso)
  const d = new Date(temFuso ? iso : `${iso}Z`)
  const hora = d.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' })
  if (d.toDateString() === new Date().toDateString()) return `às ${hora}`
  return `${d.toLocaleDateString('pt-BR', { day: '2-digit', month: '2-digit' })} ${hora}`
}

function confirmarRemover(ag) {
  removendo.value = ag
}

async function executarRemover() {
  if (!removendo.value) return
  try {
    await agendamentosStore.deletarAvulso(removendo.value.id)
    removendo.value = null
  } catch (err) {
    alert('Erro ao excluir: ' + mensagemErro(err))
  }
}

onMounted(carregar)
</script>

<style scoped>
.avulsos-view {
  --marrom:        #3b2a1a;
  --marrom-medio:  #5a3e28;
  --dourado:       #d4a843;
  --dourado-claro: #f5e4a8;
  --verde:         #6b8f4e;
  --verde-bg:      #eef4e6;
  --creme:         #faf6ef;
  --creme-escuro:  #f0e8d8;
  --text:          #2e1e0f;
  --text-muted:    #7a6251;
  --white:         #ffffff;
  --radius:        10px;
  --shadow:        0 2px 12px rgba(59,42,26,0.1);
}

.page-header { margin-bottom: 1.2rem; }
.page-title {
  font-size: 1.6rem; font-weight: 800; color: var(--marrom);
  border-left: 5px solid var(--dourado); padding-left: 0.75rem;
}

.form-card,
.lista-card {
  background: var(--white); border-radius: var(--radius);
  padding: 1.4rem; box-shadow: var(--shadow); margin-bottom: 1.2rem;
}
.card-title {
  font-size: 1rem; font-weight: 800; color: var(--marrom);
  margin-bottom: 1rem; display: flex; align-items: center; gap: 8px;
}
.card-title-bar { display: inline-block; width: 4px; height: 16px; background: var(--dourado); border-radius: 2px; }

.form-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 1rem;
}
.form-group-wide { grid-column: 1 / -1; }
.opcao-busca {
  display: flex; align-items: center; gap: 8px;
  padding: 0.6rem 0.8rem;
  margin-bottom: 1rem;
  border: 1.5px solid var(--creme-escuro);
  border-radius: 8px;
  font-weight: 700; font-size: 0.9rem; color: var(--marrom);
  cursor: pointer;
}
.opcao-busca.ligada { background: var(--dourado-bg); border-color: var(--dourado); }
.opcao-busca input { width: 18px; height: 18px; accent-color: var(--marrom); }
.opcao-busca .icone { width: 1.3em; height: 1.3em; }
.tag-busca {
  display: inline-flex; align-items: center; justify-content: center;
  margin-left: 6px; width: 24px; height: 24px; border-radius: 50%;
  background: var(--marrom); color: var(--dourado-claro);
  vertical-align: middle;
}
.tag-busca .icone { width: 15px; height: 15px; }
.form-group label { display: block; margin-bottom: 0.3rem; font-weight: 700; font-size: 0.88rem; color: var(--marrom); }
.form-group input,
.form-group select {
  width: 100%; padding: 0.6rem 0.75rem;
  border: 2px solid var(--creme-escuro); border-radius: 7px;
  font-size: 0.95rem; color: var(--text); background: var(--creme);
  transition: border-color 0.15s; box-sizing: border-box;
}
.form-group input:focus,
.form-group select:focus { border-color: var(--dourado); outline: none; }

.form-actions { grid-column: 1 / -1; display: flex; justify-content: flex-end; }

.empty-state { text-align: center; padding: 2rem; color: var(--text-muted); font-style: italic; }

/* TABELA */
.tabela-wrap { overflow-x: auto; }
.avulsos-table { width: 100%; border-collapse: collapse; }
.avulsos-table th {
  padding: 0.85rem 0.7rem; text-align: left; background: var(--creme);
  font-weight: 800; color: var(--text-muted); font-size: 0.78rem;
  text-transform: uppercase; letter-spacing: 0.5px;
  border-bottom: 2px solid var(--creme-escuro);
}
.avulsos-table th { white-space: nowrap; }
.avulsos-table td {
  white-space: nowrap;
  padding: 0.85rem 0.7rem; border-bottom: 1px solid var(--creme-escuro);
  font-size: 0.9rem; color: var(--text); vertical-align: middle;
}
.avulsos-table tbody tr:last-child td { border-bottom: none; }
.avulsos-table tbody tr:hover td { background: var(--creme); }
.sub { color: var(--text-muted); font-size: 0.82rem; margin-top: 2px; }
.col-obs { color: var(--text-muted); max-width: 160px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }

.status-select-wrap { position: relative; display: inline-block; }
.status-select-wrap.pendente  { color: #6b4c00; }
.status-select-wrap.concluido { color: var(--verde); }
.status-select-wrap.faltou    { color: #b94040; }
.status-select-icone { position: absolute; left: 0.6rem; top: 50%; transform: translateY(-50%); pointer-events: none; }
.status-select-wrap .status-select { padding-left: 2rem; }
.status-select {
  padding: 0.4rem 0.6rem; border-radius: 6px; border: 2px solid var(--creme-escuro);
  font-size: 0.82rem; font-weight: 700; cursor: pointer; background: var(--white);
}
.status-select.pendente  { color: #6b4c00; border-color: var(--dourado-claro); }
.status-select.concluido { color: var(--verde); border-color: var(--verde); }
.status-select.faltou    { color: #b94040; border-color: #f5c0c0; }

.pagamento-pill {
  display: inline-flex; align-items: center; gap: 0.35rem; white-space: nowrap;
  padding: 0.35rem 0.75rem; border-radius: 999px; border: 2px solid;
  font-size: 0.82rem; font-weight: 800; cursor: pointer; transition: all 0.15s;
}
.pagamento-pill.pago    { background: var(--verde-bg); color: var(--verde); border-color: var(--verde); }
.pagamento-pill.a-pagar { background: #fff4e5; color: #8b5e00; border-color: #f0c98a; }
.pagamento-pill:hover   { filter: brightness(0.96); }
.aviso-pill {
  display: inline-flex; align-items: center; gap: 0.35rem; white-space: nowrap;
  padding: 0.35rem 0.75rem; border-radius: 999px; border: 2px solid #c9d6ea;
  background: #eef3fa; color: #2f4f7f;
  font-size: 0.82rem; font-weight: 800; cursor: pointer; transition: all 0.15s;
}
.aviso-pill.avisado { background: var(--verde-bg); color: var(--verde); border-color: var(--verde); }
.aviso-pill small { font-weight: 700; opacity: 0.85; }
.aviso-pill:hover { filter: brightness(0.96); }
.valor-zero { color: #b94040; font-weight: 700; }

/* MODAL DE PAGAMENTO */
.form-pagamento .form-group { margin-bottom: 1rem; }
.rotulo-campo { display: block; margin-bottom: 0.4rem; font-weight: 700; font-size: 0.88rem; color: var(--marrom); }
.formas { display: flex; flex-wrap: wrap; gap: 0.5rem; }
.forma-opcao {
  display: inline-flex; align-items: center; padding: 0.5rem 0.9rem; min-height: 40px; box-sizing: border-box;
  border: 2px solid var(--creme-escuro); border-radius: 999px; background: var(--creme);
  font-weight: 700; font-size: 0.9rem; color: var(--marrom); cursor: pointer;
}
.forma-opcao input { position: absolute; opacity: 0; pointer-events: none; }
.forma-opcao.ativa { background: var(--verde-bg); border-color: var(--verde); color: var(--verde); }
.forma-opcao:focus-within { outline: 2px solid var(--dourado); outline-offset: 2px; }
.pagamento-detalhe { margin-top: 3px; padding-left: 0.4rem; }
.btn-desmarcar {
  display: block; width: 100%; margin-top: 0.8rem; padding: 0.55rem; border: none; background: none;
  color: #b94040; font-weight: 700; font-size: 0.88rem; cursor: pointer; text-decoration: underline;
}
.btn-desmarcar:disabled { opacity: 0.6; cursor: not-allowed; }

/* FILTROS E RESUMO */
.filtros { display: flex; gap: 0.75rem; flex-wrap: wrap; margin-bottom: 0.9rem; }
.filtros select {
  padding: 0.55rem 0.75rem; border: 2px solid var(--creme-escuro); border-radius: 7px;
  background: var(--creme); color: var(--text); font-size: 0.9rem; font-weight: 600;
}
.busca { position: relative; flex: 1 1 260px; }
.busca input {
  width: 100%; box-sizing: border-box; padding: 0.55rem 2.2rem;
  border: 2px solid var(--creme-escuro); border-radius: 7px; background: var(--creme);
  font-size: 0.9rem; color: var(--text);
}
.busca input:focus, .filtros select:focus { border-color: var(--dourado); outline: none; }
.busca-icone { position: absolute; left: 0.7rem; top: 50%; transform: translateY(-50%); color: var(--text-muted); }
.busca-limpar {
  position: absolute; right: 0.4rem; top: 50%; transform: translateY(-50%);
  border: none; background: none; cursor: pointer; color: var(--text-muted); display: inline-flex;
}
.resumo {
  display: flex; flex-wrap: wrap; gap: 0.5rem 1.4rem; align-items: center;
  padding: 0.65rem 0.9rem; margin-bottom: 0.6rem; border-radius: 7px;
  background: var(--creme); color: var(--text-muted); font-size: 0.88rem;
}
.resumo strong { color: var(--marrom); }
.resumo-pago strong { color: var(--verde); }
.resumo-aberto strong { color: #b94040; }

.col-acoes { white-space: nowrap; }
.col-acoes .btn-acao + .btn-acao { margin-left: 0.4rem; }
.btn-acao-editar { background: var(--creme-escuro); color: var(--marrom); border: 1px solid #e3d6bf; }
.btn-acao-editar:hover { background: var(--dourado-claro); }

.modal-editar { max-width: 520px; max-height: 90vh; overflow-y: auto; }
.form-editar { display: grid; grid-template-columns: 1fr 1fr; gap: 0.9rem; }
.form-editar .modal-actions { grid-column: 1 / -1; margin-top: 0.4rem; }

.btn-acao {
  border: none; padding: 0.38rem 0.7rem; border-radius: 6px; cursor: pointer;
  font-size: 0.9rem; font-weight: 700; transition: all 0.15s; line-height: 1;
}
.btn-acao-perigo { background: #fdeaea; color: #b94040; border: 1px solid #f5c0c0; }
.btn-acao-perigo:hover { background: #f8c8c8; }

/* MODAL */
.modal-overlay {
  position: fixed; inset: 0; background: rgba(0,0,0,0.45);
  display: flex; align-items: center; justify-content: center; z-index: 1000;
}
.modal {
  background: var(--white); padding: 2rem; border-radius: var(--radius);
  max-width: 440px; width: 90%; border-top: 5px solid var(--dourado);
  box-shadow: 0 8px 32px rgba(59,42,26,0.2);
}
.modal-title { font-size: 1.1rem; font-weight: 800; color: var(--marrom); margin-bottom: 1rem; }
.modal-info { font-size: 0.95rem; color: var(--text); margin-bottom: 1.5rem; line-height: 1.5; }
.modal-actions { display: flex; gap: 0.75rem; }
.btn { padding: 0.65rem 1.2rem; border: none; border-radius: 7px; font-weight: 700; cursor: pointer; font-size: 0.95rem; transition: all 0.15s; flex: 1; }
.btn-primario { background: var(--marrom); color: var(--dourado); }
.btn-primario:hover { background: var(--marrom-medio); }
.btn-primario:disabled { opacity: 0.6; cursor: not-allowed; }
.btn-cancelar { background: var(--creme-escuro); color: var(--marrom); }
.btn-cancelar:hover { background: #e0d5c2; }
.btn-perigo { background: #fdeaea; color: #b94040; }
.btn-perigo:hover { background: #f8c8c8; }

@media (max-width: 800px) {
  .form-grid { grid-template-columns: 1fr; }
  .form-editar { grid-template-columns: 1fr; }
}

/* Celular: cada banho vira um cartão, com tudo visível sem rolar para o lado */
@media (max-width: 700px) {
  .filtros { display: grid; grid-template-columns: 1fr; gap: 0.6rem; }
  .filtros select { width: 100%; min-width: 0; height: 44px; }

  .avulsos-table thead { display: none; }
  .avulsos-table, .avulsos-table tbody { display: block; }
  .avulsos-table tbody tr {
    display: grid; grid-template-columns: 1fr 1fr; gap: 0.55rem 0.8rem;
    padding: 0.9rem; margin-bottom: 0.8rem;
    border: 2px solid var(--creme-escuro); border-radius: var(--radius); background: var(--white);
  }
  .avulsos-table tbody tr:hover td { background: none; }
  .avulsos-table td { display: block; padding: 0; border: none; white-space: normal; min-width: 0; }
  .avulsos-table td[data-label]::before {
    content: attr(data-label); display: block; margin-bottom: 2px;
    font-size: 0.7rem; font-weight: 800; text-transform: uppercase; letter-spacing: 0.4px; color: var(--text-muted);
  }
  .avulsos-table .col-nome { grid-column: 1; grid-row: 1; font-size: 1rem; }
  .avulsos-table .col-acoes { grid-column: 2; grid-row: 1; justify-self: end; }
  .avulsos-table .col-obs { grid-column: 1 / -1; max-width: none; white-space: normal; }
  .avulsos-table .col-obs.sem-obs { display: none; }
  .avulsos-table .status-select-wrap, .avulsos-table .status-select { width: 100%; }
  .avulsos-table .aviso-pill, .avulsos-table .pagamento-pill { white-space: normal; }
  .btn-acao { min-width: 40px; min-height: 40px; }
}
.btn-acao { display: inline-flex; align-items: center; justify-content: center; }
</style>
