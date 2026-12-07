<template>
  <div class="painel" ref="raiz" role="dialog" aria-modal="true" aria-label="Banhos do dia em tela cheia">
    <header class="painel-topo">
      <div class="painel-titulo">
        <div class="painel-dia">{{ diaSemana }}</div>
        <div class="painel-data">{{ formatarDataBR(data) }}</div>
      </div>
      <div class="painel-nav">
        <button class="btn-nav" @click="mudarDia(-1)" aria-label="Dia anterior">‹</button>
        <button class="btn-hoje" :class="{ ativo: ehHoje }" @click="irParaHoje">Hoje</button>
        <button class="btn-nav" @click="mudarDia(1)" aria-label="Próximo dia">›</button>
      </div>
      <button
        class="btn-filtro-busca"
        :class="{ ativo: soBusca }"
        :aria-pressed="soBusca"
        @click="alternarSoBusca"
        title="Mostrar só os cachorros que precisam ser buscados"
      >
        <Icone nome="carro" /> Só busca
        <span class="filtro-qtd">{{ qtdBusca }}</span>
      </button>
      <button class="btn-fechar" @click="fechar" aria-label="Fechar tela cheia">
        <Icone nome="fechar" /> Sair
      </button>
    </header>

    <div v-if="aviso" class="painel-aviso" :class="aviso.tipo">{{ aviso.texto }}</div>

    <main class="painel-colunas">
      <section v-for="col in colunas" :key="col.turno" class="coluna" :class="`coluna-${col.turno}`">
        <h2 class="coluna-titulo">
          <Icone :nome="col.turno === 'tarde' ? 'tarde' : 'sol'" />
          {{ col.rotulo }}
          <span v-if="col.total" class="coluna-qtd">
            {{ col.faltam ? `Faltam ${col.faltam} de ${col.total}` : 'Todos feitos' }}
          </span>
        </h2>

        <div v-if="!col.grupos.length" class="coluna-vazia">{{ soBusca ? 'Nenhuma busca' : 'Nenhum banho' }}</div>

        <ul v-else class="lista">
          <li v-for="g in col.grupos" :key="g.chave" class="cliente" :class="{ resolvido: !g.pendente }">
            <div class="cliente-nome">
              <span v-if="g.busca" class="cliente-busca" title="Precisa buscar"><Icone nome="carro" /></span>
              {{ g.cliente }}
            </div>
            <div class="pets">
              <button
                v-for="pet in g.pets"
                :key="pet.chave"
                class="pet"
                :class="`st-${pet.status}`"
                @click="abrirStatus(pet)"
              >
                <Icone :nome="iconeStatus(pet.status)" />
                {{ pet.nome }}
                <span v-if="temTosa(pet.ag.extras?.info)" class="pet-tosa" title="Tem tosa">
                  <Icone nome="tesoura" />
                </span>
                <Icone v-else-if="pet.ag.extras?.info" nome="nota" class="pet-nota" title="Tem observação" />
              </button>
            </div>
          </li>
        </ul>
      </section>
    </main>

    <!-- Escolha do status ao tocar num cachorro -->
    <div v-if="petEscolhido" class="escolha-fundo" @click.self="petEscolhido = null">
      <div class="escolha">
        <div class="escolha-pet">{{ petEscolhido.nome }}</div>
        <div class="escolha-cliente">{{ petEscolhido.cliente }}</div>
        <button
          v-for="op in OPCOES"
          :key="op.status"
          class="escolha-op"
          :class="[`st-${op.status}`, { atual: petEscolhido.status === op.status }]"
          :disabled="salvando"
          @click="definirStatus(op.status)"
        >
          <Icone :nome="iconeStatus(op.status)" /> {{ op.rotulo }}
        </button>

        <div class="obs">
          <template v-if="editandoObs">
            <label class="sr-only" for="obs-motorista">Observação do banho</label>
            <textarea
              id="obs-motorista"
              ref="campoObs"
              v-model="textoObs"
              rows="3"
              maxlength="300"
              placeholder="Ex.: cliente pediu para buscar às 10h"
            ></textarea>
            <div class="obs-acoes">
              <button class="obs-cancelar" @click="editandoObs = false" :disabled="salvando">Voltar</button>
              <button class="obs-salvar" @click="salvarObs" :disabled="salvando">Salvar</button>
            </div>
          </template>
          <template v-else>
            <div v-if="obsAtual" class="obs-atual"><Icone nome="nota" /> {{ obsAtual }}</div>
            <button class="obs-abrir" @click="abrirObs">
              <Icone :nome="obsAtual ? 'editar' : 'mais'" />
              {{ obsAtual ? 'Editar observação' : 'Adicionar observação' }}
            </button>
          </template>
        </div>

        <button class="escolha-cancelar" @click="petEscolhido = null">Cancelar</button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import Icone from './Icone.vue'
import { agendamentosApi } from '../api/agendamentos.js'
import { hojeLocal, formatarDataBR } from '../utils/data.js'
import { iconeStatus } from '../utils/status.js'
import { temTosa } from '../utils/observacao.js'

const props = defineProps({
  dataInicial: { type: String, default: null },
})
const emit = defineEmits(['fechar'])

const OPCOES = [
  { status: 'pendente', rotulo: 'Pendente' },
  { status: 'concluido', rotulo: 'Banho feito' },
  { status: 'faltou', rotulo: 'Faltou' },
]

const raiz = ref(null)
const data = ref(props.dataInicial || hojeLocal())
const banhos = ref([])
const aviso = ref(null)
const petEscolhido = ref(null)
const salvando = ref(false)
const editandoObs = ref(false)
const textoObs = ref('')
const campoObs = ref(null)
let timer = null
let timerAviso = null

const ehHoje = computed(() => data.value === hojeLocal())

const diaSemana = computed(() => {
  const nome = new Date(`${data.value}T00:00:00`).toLocaleDateString('pt-BR', { weekday: 'long' })
  return `${nome.charAt(0).toUpperCase()}${nome.slice(1)}`
})

// Cada cachorro vira um botão. Num pacote com mais de um cachorro, cada um tem
// o seu status (presencas); nos demais, vale o status do banho.
function petsDoBanho(ag) {
  const lista = ag.cachorros || []
  if (lista.length > 1) {
    return lista.map(c => ({
      chave: `${ag.id}-${c.id}`, agId: ag.id, cachorroId: c.id, ag,
      nome: c.nome, status: c.status || 'pendente', cliente: ag.cliente_nome,
    }))
  }
  return [{
    chave: `${ag.id}`, agId: ag.id, cachorroId: null, ag,
    nome: ag.pet_nome, status: ag.status_presenca || 'pendente', cliente: ag.cliente_nome,
  }]
}

// Junta os cachorros do mesmo cliente num cartão só (por turno).
function agrupar(lista) {
  const grupos = new Map()
  for (const ag of lista) {
    // Mesmo cliente, mas um cachorro com busca e outro sem: cartões separados,
    // para o carrinho não aparecer em quem não precisa ser buscado.
    const nome = String(ag.cliente_nome || '').trim().toLowerCase() || `ag-${ag.id}`
    const chave = `${nome}|${ag.busca ? 'busca' : 'leva'}`
    if (!grupos.has(chave)) grupos.set(chave, { chave, cliente: ag.cliente_nome, pets: [] })
    grupos.get(chave).pets.push(...petsDoBanho(ag))
  }
  const resultado = [...grupos.values()].map(g => ({
    ...g,
    pendente: g.pets.some(p => p.status === 'pendente'),
    busca: g.pets.some(p => p.ag.busca),
  }))
  // Quem ainda falta buscar fica no topo
  return resultado.sort((a, b) => Number(b.pendente) - Number(a.pendente))
}

// Filtro "Só busca": mostra só os banhos em que é preciso buscar o cachorro.
// Fica lembrado neste aparelho.
const CHAVE_FILTRO = 'painelMotorista.soBusca'
function lerFiltro() {
  try { return localStorage.getItem(CHAVE_FILTRO) === '1' } catch { return false }
}
const soBusca = ref(lerFiltro())
function alternarSoBusca() {
  soBusca.value = !soBusca.value
  try { localStorage.setItem(CHAVE_FILTRO, soBusca.value ? '1' : '0') } catch { /* sem armazenamento */ }
}
const qtdBusca = computed(() => banhos.value.filter(b => b.busca).length)
const visiveis = computed(() => (soBusca.value ? banhos.value.filter(b => b.busca) : banhos.value))

const colunas = computed(() => [
  ['manha', 'Manhã', visiveis.value.filter(b => b.turno !== 'tarde')],
  ['tarde', 'Tarde', visiveis.value.filter(b => b.turno === 'tarde')],
].map(([turno, rotulo, lista]) => {
  const grupos = agrupar(lista)
  const pets = grupos.flatMap(g => g.pets)
  return {
    turno, rotulo, grupos,
    total: pets.length,
    faltam: pets.filter(p => p.status === 'pendente').length,
  }
}))

function mostrarAviso(texto, tipo = 'erro') {
  aviso.value = { texto, tipo }
  clearTimeout(timerAviso)
  timerAviso = setTimeout(() => { aviso.value = null }, 5000)
}

async function carregar() {
  try {
    const resp = await agendamentosApi.listarDashboard(data.value)
    banhos.value = Array.isArray(resp.data) ? resp.data : []
  } catch (e) {
    mostrarAviso('Não foi possível atualizar agora. Tentando de novo em instantes...')
  }
}

function abrirStatus(pet) {
  petEscolhido.value = pet
}

// A observação é do banho (agendamento): num pacote com mais de um cachorro,
// vale para todos daquele dia. É a mesma "observação/itens extras" da Agenda.
const obsAtual = computed(() => petEscolhido.value?.ag.extras?.info || '')

watch(petEscolhido, () => { editandoObs.value = false })

async function abrirObs() {
  textoObs.value = obsAtual.value
  editandoObs.value = true
  await nextTick()
  campoObs.value?.focus()
}

async function salvarObs() {
  const pet = petEscolhido.value
  if (!pet) return
  salvando.value = true
  try {
    const extras = { ...(pet.ag.extras || {}), info: textoObs.value.trim() }
    await agendamentosApi.atualizarStatus(pet.agId, { extras })
    petEscolhido.value = null
    mostrarAviso('Observação salva.', 'ok')
    await carregar()
  } catch (e) {
    petEscolhido.value = null
    mostrarAviso(e?.response?.data?.detail || 'Não foi possível salvar a observação. Tente de novo.')
  } finally {
    salvando.value = false
  }
}

async function definirStatus(status) {
  const pet = petEscolhido.value
  if (!pet) return
  if (pet.status === status) {
    petEscolhido.value = null
    return
  }
  salvando.value = true
  try {
    let payload
    if (pet.cachorroId) {
      const presencas = {}
      for (const c of pet.ag.cachorros) presencas[c.id] = c.status || 'pendente'
      presencas[pet.cachorroId] = status
      payload = { presencas }
    } else {
      payload = { status_presenca: status }
    }
    await agendamentosApi.atualizarStatus(pet.agId, payload)
    petEscolhido.value = null
    await carregar()
  } catch (e) {
    petEscolhido.value = null
    mostrarAviso(e?.response?.data?.detail || 'Não foi possível salvar o status. Tente de novo.')
  } finally {
    salvando.value = false
  }
}

function mudarDia(delta) {
  const d = new Date(`${data.value}T00:00:00`)
  d.setDate(d.getDate() + delta)
  const mes = String(d.getMonth() + 1).padStart(2, '0')
  const dia = String(d.getDate()).padStart(2, '0')
  data.value = `${d.getFullYear()}-${mes}-${dia}`
  carregar()
}

function irParaHoje() {
  data.value = hojeLocal()
  carregar()
}

function sairDoFullscreen() {
  if (document.fullscreenElement && document.exitFullscreen) {
    document.exitFullscreen().catch(() => {})
  }
}

function fechar() {
  sairDoFullscreen()
  emit('fechar')
}

function aoTeclar(e) {
  if (e.key !== 'Escape') return
  if (editandoObs.value) editandoObs.value = false
  else if (petEscolhido.value) petEscolhido.value = null
  else fechar()
}

// Se o navegador sair da tela cheia (ex.: tecla Esc), fecha o painel junto.
function aoMudarFullscreen() {
  if (!document.fullscreenElement) emit('fechar')
}

onMounted(() => {
  carregar()
  timer = setInterval(carregar, 60000)
  document.addEventListener('keydown', aoTeclar)
  document.body.style.overflow = 'hidden'
  // Celulares como o iPhone não suportam tela cheia de página: o painel
  // continua ocupando a tela inteira do navegador do mesmo jeito.
  const el = raiz.value
  if (el?.requestFullscreen) {
    el.requestFullscreen()
      .then(() => document.addEventListener('fullscreenchange', aoMudarFullscreen))
      .catch(() => {})
  }
})

onBeforeUnmount(() => {
  clearInterval(timer)
  clearTimeout(timerAviso)
  document.removeEventListener('keydown', aoTeclar)
  document.removeEventListener('fullscreenchange', aoMudarFullscreen)
  document.body.style.overflow = ''
  sairDoFullscreen()
})
</script>

<style scoped>
.painel {
  position: fixed;
  inset: 0;
  z-index: 2000;
  background: var(--creme);
  color: var(--text);
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.painel-topo {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding: 14px 28px;
  background: var(--marrom);
  color: var(--white);
  flex-wrap: wrap;
}
.painel-dia {
  font-size: 1.8rem;
  font-weight: 800;
  line-height: 1.1;
}
.painel-data {
  font-size: 1.05rem;
  color: var(--dourado-claro);
  font-weight: 600;
}
.painel-nav {
  display: flex;
  gap: 8px;
  align-items: center;
}
.btn-nav,
.btn-hoje,
.btn-fechar {
  border: 2px solid rgba(255, 255, 255, 0.35);
  background: transparent;
  color: var(--white);
  border-radius: 10px;
  cursor: pointer;
  font-weight: 700;
  height: 48px;
}
.btn-nav {
  width: 48px;
  font-size: 1.8rem;
  line-height: 1;
}
.btn-hoje {
  padding: 0 20px;
  font-size: 1.05rem;
}
.btn-hoje.ativo {
  background: var(--dourado);
  border-color: var(--dourado);
  color: var(--marrom);
}
.btn-fechar {
  padding: 0 18px;
  font-size: 1rem;
  display: inline-flex;
  align-items: center;
  gap: 6px;
}
.btn-nav:hover,
.btn-hoje:hover,
.btn-fechar:hover {
  border-color: var(--dourado);
}

.btn-filtro-busca {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  height: 48px;
  padding: 0 16px;
  border-radius: 10px;
  border: 2px solid rgba(255, 255, 255, 0.35);
  background: transparent;
  color: var(--white);
  font-size: 1.05rem;
  font-weight: 700;
  cursor: pointer;
  font-family: inherit;
  margin-left: auto;
}
.btn-filtro-busca .icone {
  width: 1.4em;
  height: 1.4em;
}
.btn-filtro-busca:hover {
  border-color: var(--dourado);
}
.btn-filtro-busca.ativo {
  background: var(--dourado);
  border-color: var(--dourado);
  color: var(--marrom);
}
.filtro-qtd {
  min-width: 26px;
  height: 26px;
  padding: 0 6px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.18);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 0.9rem;
}
.btn-filtro-busca.ativo .filtro-qtd {
  background: var(--marrom);
  color: var(--dourado-claro);
}
.cliente-busca {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 28px;
  height: 28px;
  border-radius: 50%;
  background: var(--marrom);
  color: var(--dourado-claro);
  margin-right: 4px;
  vertical-align: middle;
}
.cliente-busca .icone {
  width: 17px;
  height: 17px;
  vertical-align: 0;
}
.cliente.resolvido .cliente-busca {
  opacity: 0.6;
}

.painel-aviso {
  background: #fdecea;
  color: #a12b1f;
  padding: 10px 28px;
  font-weight: 600;
}

.painel-colunas {
  flex: 1;
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 20px;
  padding: 20px 28px 28px;
  min-height: 0;
}
.coluna {
  display: flex;
  flex-direction: column;
  min-height: 0;
  background: var(--white);
  border-radius: 14px;
  box-shadow: var(--shadow);
  overflow: hidden;
}
.coluna-titulo {
  display: flex;
  align-items: center;
  gap: 10px;
  margin: 0;
  padding: 14px 20px;
  font-size: 1.7rem;
  font-weight: 800;
  text-transform: uppercase;
  letter-spacing: 0.04em;
}
.coluna-manha .coluna-titulo {
  background: var(--dourado-bg);
  color: var(--marrom);
  border-bottom: 4px solid var(--dourado);
}
.coluna-tarde .coluna-titulo {
  background: var(--verde-bg);
  color: #3f5a2b;
  border-bottom: 4px solid var(--verde);
}
.coluna-qtd {
  margin-left: auto;
  font-size: 1rem;
  font-weight: 700;
  text-transform: none;
  letter-spacing: 0;
  background: var(--white);
  border-radius: 999px;
  padding: 4px 14px;
}
.coluna-vazia {
  padding: 40px 20px;
  text-align: center;
  font-size: 1.2rem;
  color: var(--text-muted);
}

.lista {
  list-style: none;
  margin: 0;
  padding: 6px 16px 16px;
  overflow-y: auto;
}
.cliente {
  padding: 14px 0;
  border-bottom: 1px solid var(--creme-escuro);
}
.cliente:last-child {
  border-bottom: none;
}
.cliente-nome {
  font-size: 1.05rem;
  font-weight: 700;
  color: var(--marrom-medio);
  margin-bottom: 8px;
}
.cliente.resolvido .cliente-nome {
  color: var(--text-muted);
}
.pets {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
}
.pet {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  min-height: 56px;
  padding: 8px 20px 8px 14px;
  border-radius: 12px;
  border: 2px solid transparent;
  font-size: 1.6rem;
  font-weight: 800;
  cursor: pointer;
  font-family: inherit;
  transition: transform 0.1s;
}
.pet:active {
  transform: scale(0.97);
}
.pet :deep(svg) {
  width: 22px;
  height: 22px;
}
.pet.st-pendente {
  background: var(--dourado-bg);
  border-color: var(--dourado);
  color: var(--marrom);
}
.pet.st-concluido {
  background: var(--verde-bg);
  border-color: var(--verde-claro);
  color: #3f5a2b;
}
.pet.st-faltou {
  background: #fdecea;
  border-color: #f1b5ad;
  color: #a12b1f;
  text-decoration: line-through;
}

/* Escolha de status */
.escolha-fundo {
  position: absolute;
  inset: 0;
  background: rgba(46, 30, 15, 0.55);
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 16px;
}
.escolha {
  background: var(--white);
  border-radius: 16px;
  padding: 22px;
  width: 100%;
  max-width: 380px;
  max-height: 100%;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 10px;
  box-shadow: var(--shadow-md);
}
.escolha-pet {
  font-size: 1.8rem;
  font-weight: 800;
  text-align: center;
  line-height: 1.1;
}
.escolha-cliente {
  text-align: center;
  color: var(--text-muted);
  font-weight: 600;
  margin-bottom: 6px;
}
.escolha-op {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  height: 60px;
  border-radius: 12px;
  border: 2px solid transparent;
  font-size: 1.3rem;
  font-weight: 800;
  cursor: pointer;
  font-family: inherit;
}
.escolha-op.st-pendente {
  background: var(--dourado-bg);
  border-color: var(--dourado);
  color: var(--marrom);
}
.escolha-op.st-concluido {
  background: var(--verde);
  border-color: var(--verde);
  color: var(--white);
}
.escolha-op.st-faltou {
  background: #fdecea;
  border-color: #e9a59c;
  color: #a12b1f;
}
.escolha-op.atual {
  outline: 3px solid var(--marrom);
  outline-offset: 2px;
}
.escolha-op:disabled {
  opacity: 0.6;
  cursor: wait;
}
.pet-tosa {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 34px;
  height: 34px;
  border-radius: 50%;
  background: var(--marrom);
  color: var(--dourado-claro);
  text-decoration: none;
  flex: 0 0 auto;
}
.pet .pet-tosa :deep(svg) {
  width: 20px;
  height: 20px;
}
.pet.st-concluido .pet-tosa,
.pet.st-faltou .pet-tosa {
  opacity: 0.6;
}
.pet-nota {
  opacity: 0.7;
}
.painel-aviso.ok {
  background: var(--verde-bg);
  color: #3f5a2b;
}
.obs {
  border-top: 1px solid var(--creme-escuro);
  margin-top: 6px;
  padding-top: 12px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.obs-atual {
  display: flex;
  align-items: flex-start;
  gap: 6px;
  background: var(--dourado-bg);
  border-left: 4px solid var(--dourado);
  border-radius: 6px;
  padding: 8px 10px;
  font-size: 1rem;
  word-break: break-word;
}
.obs-abrir {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  height: 50px;
  border-radius: 12px;
  border: 2px dashed var(--marrom-claro);
  background: transparent;
  color: var(--marrom);
  font-size: 1.1rem;
  font-weight: 700;
  cursor: pointer;
  font-family: inherit;
}
.obs-abrir:hover {
  background: var(--creme);
}
.obs textarea {
  width: 100%;
  box-sizing: border-box;
  border: 2px solid var(--dourado);
  border-radius: 10px;
  padding: 10px;
  font-size: 1.05rem;
  font-family: inherit;
  resize: vertical;
}
.obs textarea:focus {
  outline: none;
  border-color: var(--marrom);
}
.obs-acoes {
  display: flex;
  gap: 8px;
}
.obs-cancelar,
.obs-salvar {
  flex: 1;
  height: 48px;
  border-radius: 10px;
  font-size: 1rem;
  font-weight: 700;
  cursor: pointer;
  font-family: inherit;
}
.obs-cancelar {
  background: transparent;
  border: 2px solid var(--creme-escuro);
  color: var(--text-muted);
}
.obs-salvar {
  background: var(--marrom);
  border: 2px solid var(--marrom);
  color: var(--white);
}
.obs-salvar:disabled,
.obs-cancelar:disabled {
  opacity: 0.6;
  cursor: wait;
}

.escolha-cancelar {
  margin-top: 4px;
  height: 44px;
  border: none;
  background: transparent;
  color: var(--text-muted);
  font-size: 1rem;
  font-weight: 700;
  cursor: pointer;
}

@media (max-width: 900px) {
  .painel {
    overflow-y: auto;
  }
  .painel-topo {
    padding: 12px 16px;
    gap: 10px;
  }
  .painel-titulo {
    flex: 1 1 100%;
  }
  .painel-dia {
    font-size: 1.4rem;
  }
  .btn-nav,
  .btn-hoje,
  .btn-fechar {
    height: 42px;
  }
  .btn-nav {
    width: 42px;
  }
  .btn-fechar {
    margin-left: auto;
  }
  /* No celular o filtro ganha uma linha inteira, fácil de tocar */
  .btn-filtro-busca {
    order: 3;
    flex: 1 1 100%;
    justify-content: center;
    height: 46px;
    margin-left: 0;
  }
  .painel-colunas {
    grid-template-columns: 1fr;
    padding: 12px 12px 20px;
    gap: 14px;
    flex: none;
  }
  .coluna,
  .lista {
    overflow: visible;
  }
  .coluna-titulo {
    font-size: 1.35rem;
    padding: 12px 14px;
  }
  .pet {
    font-size: 1.35rem;
    min-height: 52px;
  }
  .escolha-fundo {
    position: fixed;
  }
}
</style>
