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
      <div class="painel-acoes">
        <span class="atualizado" v-if="atualizadoEm">Atualizado às {{ atualizadoEm }}</span>
        <button class="btn-fechar" @click="fechar" aria-label="Fechar tela cheia">
          <Icone nome="fechar" /> Sair
        </button>
      </div>
    </header>

    <div v-if="erro" class="painel-aviso">{{ erro }}</div>

    <main class="painel-colunas">
      <section v-for="col in colunas" :key="col.turno" class="coluna" :class="`coluna-${col.turno}`">
        <h2 class="coluna-titulo">
          <Icone :nome="col.turno === 'tarde' ? 'tarde' : 'sol'" />
          {{ col.rotulo }}
          <span class="coluna-qtd">{{ col.itens.length }} {{ col.itens.length === 1 ? 'banho' : 'banhos' }}</span>
        </h2>

        <div v-if="!col.itens.length" class="coluna-vazia">Nenhum banho {{ col.turno === 'tarde' ? 'à tarde' : 'de manhã' }}</div>

        <ol v-else class="lista">
          <li v-for="(ag, i) in col.itens" :key="ag.id" class="item" :class="`st-${ag.status_presenca}`">
            <span class="item-num">{{ i + 1 }}</span>
            <div class="item-corpo">
              <div class="item-linha1">
                <span class="item-pet">{{ ag.pet_nome }}</span>
                <span v-if="ag.avulso" class="tag-avulso">avulso</span>
                <span class="item-status" :class="`st-${ag.status_presenca}`">
                  <Icone :nome="iconeStatus(ag.status_presenca)" /> {{ rotuloStatus(ag.status_presenca) }}
                </span>
              </div>
              <div class="item-cliente">{{ ag.cliente_nome }}</div>
              <div class="item-endereco" :class="{ vazio: !ag.cliente_endereco }">
                <Icone nome="local" />
                {{ ag.cliente_endereco || 'Sem endereço cadastrado' }}
              </div>
              <div v-if="ag.extras?.info" class="item-obs"><Icone nome="nota" /> {{ ag.extras.info }}</div>
            </div>
          </li>
        </ol>
      </section>
    </main>
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import Icone from './Icone.vue'
import { agendamentosApi } from '../api/agendamentos.js'
import { hojeLocal, formatarDataBR } from '../utils/data.js'
import { iconeStatus, rotuloStatus } from '../utils/status.js'

const props = defineProps({
  dataInicial: { type: String, default: null },
})
const emit = defineEmits(['fechar'])

const raiz = ref(null)
const data = ref(props.dataInicial || hojeLocal())
const banhos = ref([])
const erro = ref('')
const atualizadoEm = ref('')
let timer = null

const ehHoje = computed(() => data.value === hojeLocal())

const diaSemana = computed(() => {
  const nome = new Date(`${data.value}T00:00:00`).toLocaleDateString('pt-BR', { weekday: 'long' })
  return `Banhos de ${nome.charAt(0).toUpperCase()}${nome.slice(1)}`
})

// Pendentes primeiro, depois concluídos e faltas, mantendo a ordem da agenda.
const ORDEM = { pendente: 0, concluido: 1, faltou: 2 }
const ordenar = (lista) => [...lista].sort(
  (a, b) => (ORDEM[a.status_presenca] ?? 0) - (ORDEM[b.status_presenca] ?? 0)
)

const colunas = computed(() => [
  { turno: 'manha', rotulo: 'Manhã', itens: ordenar(banhos.value.filter(b => b.turno !== 'tarde')) },
  { turno: 'tarde', rotulo: 'Tarde', itens: ordenar(banhos.value.filter(b => b.turno === 'tarde')) },
])

async function carregar() {
  try {
    const resp = await agendamentosApi.listarDashboard(data.value)
    banhos.value = Array.isArray(resp.data) ? resp.data : []
    erro.value = ''
    atualizadoEm.value = new Date().toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' })
  } catch (e) {
    erro.value = 'Não foi possível atualizar agora. Tentando de novo em instantes...'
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
  if (e.key === 'Escape') fechar()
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
  padding: 16px 28px;
  background: var(--marrom);
  color: var(--white);
  flex-wrap: wrap;
}
.painel-dia {
  font-size: 1.9rem;
  font-weight: 800;
  line-height: 1.1;
}
.painel-data {
  font-size: 1.1rem;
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
}
.btn-nav {
  width: 48px;
  height: 48px;
  font-size: 1.8rem;
  line-height: 1;
}
.btn-hoje {
  height: 48px;
  padding: 0 20px;
  font-size: 1.05rem;
}
.btn-hoje.ativo {
  background: var(--dourado);
  border-color: var(--dourado);
  color: var(--marrom);
}
.painel-acoes {
  display: flex;
  align-items: center;
  gap: 16px;
}
.atualizado {
  font-size: 0.9rem;
  color: rgba(255, 255, 255, 0.75);
}
.btn-fechar {
  height: 48px;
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
  padding: 8px 12px 12px;
  overflow-y: auto;
}
.item {
  display: flex;
  gap: 14px;
  padding: 14px 10px;
  border-bottom: 1px solid var(--creme-escuro);
}
.item:last-child {
  border-bottom: none;
}
.item-num {
  flex: 0 0 auto;
  width: 40px;
  height: 40px;
  border-radius: 50%;
  background: var(--marrom);
  color: var(--white);
  font-weight: 800;
  font-size: 1.2rem;
  display: flex;
  align-items: center;
  justify-content: center;
}
.coluna-tarde .item-num {
  background: #4f6e38;
}
.item-corpo {
  flex: 1;
  min-width: 0;
}
.item-linha1 {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}
.item-pet {
  font-size: 1.6rem;
  font-weight: 800;
  line-height: 1.15;
}
.tag-avulso {
  font-size: 0.8rem;
  font-weight: 700;
  text-transform: uppercase;
  background: var(--creme-escuro);
  color: var(--marrom-medio);
  padding: 2px 8px;
  border-radius: 6px;
}
.item-status {
  margin-left: auto;
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 0.95rem;
  font-weight: 700;
  padding: 4px 10px;
  border-radius: 999px;
  white-space: nowrap;
}
.item-status.st-pendente {
  background: var(--dourado-bg);
  color: var(--marrom-claro);
}
.item-status.st-concluido {
  background: var(--verde-bg);
  color: #3f5a2b;
}
.item-status.st-faltou {
  background: #fdecea;
  color: #a12b1f;
}
.item-cliente {
  font-size: 1.15rem;
  color: var(--marrom-medio);
  font-weight: 600;
  margin-top: 2px;
}
.item-endereco {
  display: flex;
  align-items: flex-start;
  gap: 6px;
  font-size: 1.15rem;
  margin-top: 6px;
  color: var(--text);
}
.item-endereco.vazio {
  color: var(--text-muted);
  font-style: italic;
  font-size: 1rem;
}
.item-obs {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  margin-top: 8px;
  font-size: 1rem;
  background: var(--dourado-bg);
  border-left: 4px solid var(--dourado);
  padding: 4px 10px;
  border-radius: 6px;
}

/* Já feito ou faltou: fica apagadinho para o motorista focar nos que faltam */
.item.st-concluido,
.item.st-faltou {
  opacity: 0.5;
}
.item.st-faltou .item-pet {
  text-decoration: line-through;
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
  .painel-data {
    font-size: 1rem;
  }
  .painel-acoes {
    margin-left: auto;
  }
  .atualizado {
    display: none;
  }
  .btn-nav,
  .btn-hoje,
  .btn-fechar {
    height: 42px;
  }
  .btn-nav {
    width: 42px;
  }
  .painel-colunas {
    grid-template-columns: 1fr;
    padding: 12px 12px 20px;
    gap: 14px;
    flex: none;
  }
  .coluna {
    overflow: visible;
  }
  .lista {
    overflow: visible;
  }
  .coluna-titulo {
    font-size: 1.35rem;
    padding: 12px 14px;
  }
  .item-pet {
    font-size: 1.35rem;
  }
  .item-cliente,
  .item-endereco {
    font-size: 1.05rem;
  }
}
</style>
