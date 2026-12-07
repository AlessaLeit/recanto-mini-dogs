<template>
  <div class="whatsapp-config">
    <div class="page-header">
      <h1 class="page-title"><Icone nome="mensagem" /> Conexão com WhatsApp</h1>
    </div>

    <div class="layout" :class="{ 'com-lista': mostrarLista }">
      <!-- ── Coluna esquerda: conexão (QR code) + configuração ── -->
      <div class="coluna-esquerda">
        <div class="status-card">
          <div v-if="carregando" class="empty-state">Verificando conexão...</div>

          <template v-else>
            <div class="status-linha" :class="conectado ? 'ok' : 'pendente'">
              <span class="status-dot"></span>
              <span v-if="conectado">Conectado — comandas por WhatsApp estão ativas</span>
              <span v-else-if="erro">{{ erro }}</span>
              <span v-else>Não conectado — escaneie o QR code abaixo com o WhatsApp do celular usado pelo canil</span>
            </div>

            <div v-if="!conectado && !erro" class="qrcode-wrap">
              <img v-if="qrcode" :src="qrcode" alt="QR Code do WhatsApp" class="qrcode-img" />
              <div v-else class="empty-state">Gerando QR code...</div>
              <p class="qrcode-hint">
                No WhatsApp do celular: Menu (⋮) → Aparelhos conectados → Conectar um aparelho, e aponte a câmera para este QR code.
              </p>
            </div>

            <button @click="atualizar" class="btn btn-primario" :disabled="carregando">
              ↻ Atualizar
            </button>
          </template>
        </div>

        <!-- Configuração do envio de comandas -->
        <div class="config-card">
          <label class="config-linha" for="comanda-automatica">
            <span class="config-texto">
              <strong>As comandas enviadas por WhatsApp devem ser automáticas após fechamento do pacote</strong>
              <small v-if="automatica">
                Ligado: ao fechar o pacote, a comanda é enviada sozinha ao cliente. As que não forem entregues aparecem em "Comandas não Enviadas".
              </small>
              <small v-else>
                Desligado: as comandas ficam na lista "Comandas para Enviar" para você enviar quando quiser.
              </small>
            </span>
            <span class="switch" :class="{ ligado: automatica }">
              <input
                id="comanda-automatica"
                type="checkbox"
                role="switch"
                :checked="automatica"
                :disabled="!configCarregada || salvandoConfig"
                @change="alternarAutomatica($event.target.checked)"
              />
              <span class="switch-trilho"><span class="switch-bolinha"></span></span>
              <span class="switch-rotulo">{{ automatica ? 'Ligado' : 'Desligado' }}</span>
            </span>
          </label>
          <p v-if="erroConfig" class="msg-erro" role="alert">
            <Icone nome="alerta" /> {{ erroConfig }}
          </p>
        </div>

        <!-- Histórico de comandas enviadas: só a busca; o resultado aparece abaixo ao digitar -->
        <div class="historico">
          <div class="search-box">
            <span class="search-icon"><Icone nome="busca" /></span>
            <input
              v-model="buscaHistorico"
              type="text"
              class="search-input"
              placeholder="Buscar comandas já enviadas..."
              aria-label="Buscar histórico de comandas enviadas por cliente ou pet"
            />
            <button v-if="buscaHistorico" @click="buscaHistorico = ''" class="search-clear" title="Limpar busca" aria-label="Limpar busca"><Icone nome="fechar" /></button>
          </div>

          <template v-if="buscaHistorico.trim()">
            <p v-if="erroHistorico" class="msg-erro" role="alert"><Icone nome="alerta" /> {{ erroHistorico }}</p>
            <p v-else-if="buscandoHistorico && !historico.length" class="historico-vazio">Buscando...</p>
            <p v-else-if="!historico.length" class="historico-vazio">Nenhuma comanda enviada encontrada.</p>
            <ul v-else class="historico-lista">
              <li v-for="h in historico" :key="h.id" class="historico-item">
                <div class="historico-nome">{{ h.cliente_nome }} <span class="historico-pet">· {{ h.pet_nome }}</span></div>
                <div class="historico-meta">
                  <Icone nome="check" /> Enviada em {{ formatarDataHora(h.enviado_em) }} · <span class="nowrap">R$ {{ formatarValor(h.total) }}</span>
                </div>
              </li>
            </ul>
          </template>
        </div>
      </div>

      <!-- ── Coluna direita: Comandas para Enviar ── -->
      <section v-if="mostrarLista" class="comandas-card" aria-labelledby="titulo-comandas">
        <div class="comandas-topo">
          <h2 id="titulo-comandas" class="comandas-titulo">
            {{ automatica ? 'Comandas não Enviadas' : 'Comandas para Enviar' }}
            <span v-if="pendentes.length" class="contador">{{ pendentes.length }}</span>
          </h2>
          <button
            class="btn btn-ghost btn-sm"
            @click="carregarPendentes"
            :disabled="enviando || carregandoLista"
          >↻ Atualizar lista</button>
        </div>

        <p v-if="automatica" class="aviso">
          O envio automático está ligado. Estas comandas não foram entregues:
          veja o motivo em cada uma e envie novamente.
        </p>
        <p v-if="!conectado && pendentes.length" class="aviso aviso-alerta">
          <Icone nome="alerta" /> O WhatsApp não está conectado. Escaneie o QR code ao lado para poder enviar.
        </p>

        <div v-if="resumo" class="resumo" :class="{ 'resumo-falha': resumo.falhas > 0 }" role="status">
          <template v-if="resumo.ok">
            {{ resumo.ok }} comanda{{ resumo.ok === 1 ? '' : 's' }} enviada{{ resumo.ok === 1 ? '' : 's' }}.
          </template>
          <template v-if="resumo.falhas">
            {{ resumo.falhas }} com falha — veja o motivo na lista.
          </template>
          <template v-if="resumo.interrompido">
            Envio interrompido: a integração com o WhatsApp não está configurada.
          </template>
        </div>

        <div v-if="carregandoLista && !pendentes.length" class="empty-state">Carregando comandas...</div>
        <div v-else-if="!pendentes.length" class="empty-state">Nenhuma comanda aguardando envio.</div>

        <template v-else>
          <div class="search-box busca-comandas">
            <span class="search-icon"><Icone nome="busca" /></span>
            <input
              v-model="busca"
              type="text"
              class="search-input"
              placeholder="Buscar por cliente ou pet..."
              aria-label="Buscar comandas por nome do cliente ou do pet"
            />
            <button v-if="busca" @click="busca = ''" class="search-clear" title="Limpar busca" aria-label="Limpar busca"><Icone nome="fechar" /></button>
          </div>

          <div class="barra-selecao">
            <label class="check-linha">
              <input
                type="checkbox"
                :checked="todasMarcadas"
                :disabled="enviando || !enviaveis.length"
                @change="alternarTodas($event.target.checked)"
              />
              Selecionar todas
            </label>
            <button
              class="btn btn-primario"
              :disabled="!selecionadas.length || enviando || !conectado"
              @click="enviarSelecionadas"
            >
              <template v-if="enviando"><span class="spinner" aria-hidden="true"></span>Enviando...</template>
              <template v-else>
                <Icone nome="mensagem" />
                Enviar selecionadas{{ selecionadas.length ? ` (${selecionadas.length})` : '' }}
              </template>
            </button>
          </div>

          <div v-if="!filtradas.length" class="empty-state">Nenhuma comanda encontrada para "{{ busca }}".</div>
          <ul v-else class="lista-comandas">
            <li
              v-for="item in filtradas"
              :key="item.id"
              class="comanda-item"
              :class="{ marcada: selecionadas.includes(item.id), 'com-erro': mensagemErro(item) }"
            >
              <input
                type="checkbox"
                class="comanda-check"
                :aria-label="`Selecionar a comanda de ${item.pet_nome}`"
                :checked="selecionadas.includes(item.id)"
                :disabled="enviando || item.sem_whatsapp"
                @change="alternarItem(item.id, $event.target.checked)"
              />
              <div class="comanda-info">
                <div class="comanda-cliente">{{ item.cliente_nome }}</div>
                <div class="comanda-pet">{{ item.pet_nome }}</div>
                <div class="comanda-meta">
                  Fechado em {{ formatarData(item.criado_em) }} · <span class="nowrap">R$ {{ formatarValor(item.total) }}</span>
                  <template v-if="item.cliente_whatsapp"> · <Icone nome="mensagem" /> {{ item.cliente_whatsapp }}</template>
                </div>
                <div v-if="item.sem_whatsapp" class="comanda-estado erro">
                  <Icone nome="alerta" /> Cliente sem WhatsApp cadastrado
                </div>
                <div v-else-if="estado[item.id] === 'enviando'" class="comanda-estado">
                  <span class="spinner" aria-hidden="true"></span>Enviando...
                </div>
                <div v-else-if="estado[item.id] === 'ok'" class="comanda-estado ok">
                  <Icone nome="check" /> Enviada
                </div>
                <div v-else-if="mensagemErro(item)" class="comanda-estado erro">
                  <Icone nome="alerta" /> {{ mensagemErro(item) }}
                </div>

                <!-- Corrige o número do cliente aqui mesmo, sem sair da tela -->
                <button
                  v-if="podeCorrigirNumero(item) && edicaoNumero.itemId !== item.id"
                  type="button"
                  class="link-corrigir"
                  :disabled="enviando"
                  @click="abrirEdicaoNumero(item)"
                >
                  <Icone nome="editar" /> {{ item.sem_whatsapp ? 'Cadastrar número' : 'Corrigir número' }}
                </button>
                <form
                  v-if="edicaoNumero.itemId === item.id"
                  class="form-numero"
                  @submit.prevent="salvarNumero(item)"
                >
                  <label class="sr-only" :for="'numero-' + item.id">WhatsApp de {{ item.cliente_nome }}</label>
                  <input
                    :id="'numero-' + item.id"
                    v-model="edicaoNumero.valor"
                    inputmode="tel"
                    maxlength="15"
                    placeholder="(47) 99999-9999"
                    autocomplete="off"
                    @input="mascararNumero"
                  />
                  <button type="submit" class="btn btn-primario btn-sm" :disabled="edicaoNumero.salvando">
                    {{ edicaoNumero.salvando ? 'Salvando...' : 'Salvar' }}
                  </button>
                  <button type="button" class="btn btn-ghost btn-sm" @click="fecharEdicaoNumero">Cancelar</button>
                  <p v-if="edicaoNumero.erro" class="numero-erro" role="alert">{{ edicaoNumero.erro }}</p>
                </form>
              </div>
              <button
                class="btn btn-ghost btn-sm"
                :disabled="enviando || !conectado || item.sem_whatsapp || estado[item.id] === 'ok'"
                @click="enviarComandas([item.id])"
              >Enviar</button>
            </li>
          </ul>
        </template>
      </section>
    </div>
  </div>
</template>

<script setup>
import Icone from '../components/Icone.vue'
import { ref, reactive, computed, watch, onMounted, onUnmounted } from 'vue'
import whatsappApi from '../api/whatsapp'
import clientesApi from '../api/clientes'

// Pausa entre uma comanda e a próxima no envio em lote: evita rajada de
// mensagens (o WhatsApp pode limitar/bloquear números que disparam em massa).
const PAUSA_ENTRE_ENVIOS_MS = 1500

const carregando = ref(true)
const conectado = ref(false)
const qrcode = ref(null)
const erro = ref(null)
let intervalo = null

// ── Configuração do envio automático ──
const automatica = ref(false)
const configCarregada = ref(false)
const salvandoConfig = ref(false)
const erroConfig = ref(null)

// ── Lista "Comandas para Enviar" ──
const pendentes = ref([])
const carregandoLista = ref(false)
const selecionadas = ref([])
const enviando = ref(false)
const estado = reactive({})        // id -> 'enviando' | 'ok' | 'erro'
const errosEnvio = reactive({})    // id -> mensagem da falha desta sessão
const resumo = ref(null)

// A lista aparece com o envio automático desligado; com ele ligado, só se
// houver comandas que falharam e continuam pendentes.
const mostrarLista = computed(() => configCarregada.value && (!automatica.value || pendentes.value.length > 0))
// ── Histórico de comandas enviadas (busca por cliente ou pet) ──
const buscaHistorico = ref('')
const historico = ref([])
const buscandoHistorico = ref(false)
const erroHistorico = ref(null)
let temporizadorHistorico = null
let buscaHistoricoSeq = 0

watch(buscaHistorico, (valor) => {
  clearTimeout(temporizadorHistorico)
  erroHistorico.value = null
  const termo = valor.trim()
  if (!termo) { historico.value = []; buscandoHistorico.value = false; buscaHistoricoSeq++; return }
  buscandoHistorico.value = true
  temporizadorHistorico = setTimeout(async () => {
    const minha = ++buscaHistoricoSeq
    try {
      const resp = await whatsappApi.buscarComandasEnviadas(termo)
      if (minha === buscaHistoricoSeq) historico.value = resp.data
    } catch {
      if (minha === buscaHistoricoSeq) { historico.value = []; erroHistorico.value = 'Não foi possível buscar o histórico. Tente novamente.' }
    } finally {
      if (minha === buscaHistoricoSeq) buscandoHistorico.value = false
    }
  }, 300)
})

const busca = ref('')
const normalizar = (t) => (t || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().trim()
// Lista exibida: filtra por nome do cliente ou do pet (sem diferenciar acentos/maiúsculas).
const filtradas = computed(() => {
  const termo = normalizar(busca.value)
  if (!termo) return pendentes.value
  return pendentes.value.filter(i =>
    normalizar(i.cliente_nome).includes(termo) || normalizar(i.pet_nome).includes(termo)
  )
})
// "Selecionar todas" e o envio em lote valem só para o que está visível na busca.
const enviaveis = computed(() => filtradas.value.filter(i => !i.sem_whatsapp))
watch(filtradas, (lista) => {
  const visiveis = new Set(lista.map(i => i.id))
  selecionadas.value = selecionadas.value.filter(id => visiveis.has(id))
})
const todasMarcadas = computed(() =>
  enviaveis.value.length > 0 && enviaveis.value.every(i => selecionadas.value.includes(i.id))
)

function mensagemErro(item) {
  return estado[item.id] === 'erro' ? errosEnvio[item.id] : (item.ultimo_erro || null)
}

// ── Corrigir / cadastrar o número do cliente direto na lista ──
const edicaoNumero = reactive({ itemId: null, valor: '', salvando: false, erro: '' })

function podeCorrigirNumero(item) {
  if (!item.cliente_id || estado[item.id] === 'ok' || estado[item.id] === 'enviando') return false
  return item.sem_whatsapp || /n[úu]mero/i.test(mensagemErro(item) || '')
}
function abrirEdicaoNumero(item) {
  edicaoNumero.itemId = item.id
  edicaoNumero.valor = item.cliente_whatsapp || ''
  edicaoNumero.erro = ''
}
function fecharEdicaoNumero() {
  edicaoNumero.itemId = null
  edicaoNumero.erro = ''
}
// Máscara enquanto digita: 47999999999 -> (47) 99999-9999
function mascararNumero() {
  edicaoNumero.erro = ''
  const d = edicaoNumero.valor.replace(/\D/g, '').slice(0, 11)
  let t = d
  if (d.length > 10) t = `(${d.slice(0, 2)}) ${d.slice(2, 7)}-${d.slice(7)}`
  else if (d.length > 6) t = `(${d.slice(0, 2)}) ${d.slice(2, 6)}-${d.slice(6)}`
  else if (d.length > 2) t = `(${d.slice(0, 2)}) ${d.slice(2)}`
  else if (d.length > 0) t = `(${d}`
  edicaoNumero.valor = t
}
async function salvarNumero(item) {
  const numero = edicaoNumero.valor.trim()
  if (numero.replace(/\D/g, '').length < 10) {
    edicaoNumero.erro = 'Informe o número com DDD.'
    return
  }
  edicaoNumero.salvando = true
  edicaoNumero.erro = ''
  try {
    const resp = await clientesApi.atualizar(item.cliente_id, { whatsapp: numero })
    const salvo = resp.data?.whatsapp || numero
    // Atualiza todas as comandas do mesmo cliente e limpa o erro antigo,
    // para poder enviar de novo na hora.
    for (const outro of pendentes.value) {
      if (outro.cliente_id !== item.cliente_id) continue
      outro.cliente_whatsapp = salvo
      outro.sem_whatsapp = false
      outro.ultimo_erro = null
      if (estado[outro.id] === 'erro') delete estado[outro.id]
      delete errosEnvio[outro.id]
    }
    fecharEdicaoNumero()
  } catch (err) {
    const detalhe = err.response?.data?.detail
    edicaoNumero.erro = Array.isArray(detalhe)
      ? detalhe.map(d => String(d.msg || '').replace(/^Value error, /, '')).join(' · ')
      : (detalhe || 'Não foi possível salvar o número. Tente novamente.')
  } finally {
    edicaoNumero.salvando = false
  }
}

function formatarValor(valor) {
  return Number(valor || 0).toLocaleString('pt-BR', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
}
function formatarData(iso) {
  return iso ? new Date(iso).toLocaleDateString('pt-BR') : ''
}
function formatarDataHora(iso) {
  if (!iso) return ''
  // O servidor devolve UTC sem fuso explícito em alguns bancos: assume UTC.
  const d = new Date(/[zZ]|[+-]\d\d:\d\d$/.test(iso) ? iso : iso + 'Z')
  return d.toLocaleDateString('pt-BR') + ' às ' + d.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' })
}
const esperar = (ms) => new Promise(resolve => setTimeout(resolve, ms))

async function atualizar() {
  carregando.value = true
  erro.value = null
  try {
    const statusResp = await whatsappApi.obterStatus()
    conectado.value = statusResp.data.state === 'open'

    if (!conectado.value) {
      const qrResp = await whatsappApi.obterQrCode()
      qrcode.value = qrResp.data.qrcode_base64 || null
      // Se o QR code veio vazio mas o estado não é "open", pode já estar conectado
      // (Evolution API não retorna QR quando já autenticado).
      if (!qrcode.value && qrResp.data.raw?.instance) {
        conectado.value = true
      }
    } else {
      qrcode.value = null
    }
  } catch (err) {
    erro.value = err.response?.data?.detail || 'Não foi possível conectar à integração do WhatsApp.'
  } finally {
    carregando.value = false
  }
}

async function carregarConfiguracoes() {
  try {
    const resp = await whatsappApi.obterConfiguracoes()
    automatica.value = !!resp.data.comanda_automatica
    configCarregada.value = true
  } catch (err) {
    erroConfig.value = 'Não foi possível carregar a configuração de envio de comandas.'
  }
}

async function alternarAutomatica(ligado) {
  const anterior = automatica.value
  automatica.value = ligado
  salvandoConfig.value = true
  erroConfig.value = null
  try {
    const resp = await whatsappApi.salvarConfiguracoes({ comanda_automatica: ligado })
    automatica.value = !!resp.data.comanda_automatica
  } catch (err) {
    automatica.value = anterior
    erroConfig.value = 'Não foi possível salvar a configuração. Tente novamente.'
  } finally {
    salvandoConfig.value = false
  }
}

async function carregarPendentes() {
  if (enviando.value) return
  carregandoLista.value = true
  try {
    const resp = await whatsappApi.listarComandasPendentes()
    pendentes.value = resp.data
    // Mantém marcadas só as que ainda estão na lista.
    const ids = new Set(pendentes.value.map(i => i.id))
    selecionadas.value = selecionadas.value.filter(id => ids.has(id))
    Object.keys(estado).forEach(id => { if (!ids.has(Number(id))) { delete estado[id]; delete errosEnvio[id] } })
  } catch (err) {
    // Mantém a lista anterior; a falha de conexão já aparece no cartão do QR code.
  } finally {
    carregandoLista.value = false
  }
}

function alternarItem(id, marcado) {
  selecionadas.value = marcado
    ? [...selecionadas.value, id]
    : selecionadas.value.filter(x => x !== id)
}

function alternarTodas(marcado) {
  selecionadas.value = marcado ? enviaveis.value.map(i => i.id) : []
}

function enviarSelecionadas() {
  // Envia na ordem em que aparecem na lista (mais antigas primeiro).
  const ids = pendentes.value.map(i => i.id).filter(id => selecionadas.value.includes(id))
  return enviarComandas(ids)
}

// Envia as comandas uma por uma, na ordem, com pausa entre elas. A falha de
// uma não impede as seguintes; só a integração não configurada interrompe.
async function enviarComandas(ids) {
  if (enviando.value || !ids.length) return
  enviando.value = true
  resumo.value = null
  let ok = 0
  let falhas = 0
  let interrompido = false

  for (let i = 0; i < ids.length; i++) {
    const id = ids[i]
    estado[id] = 'enviando'
    try {
      await whatsappApi.enviarComanda(id)
      estado[id] = 'ok'
      ok++
    } catch (err) {
      estado[id] = 'erro'
      errosEnvio[id] = err.response?.data?.detail || 'Sem resposta do servidor. Tente novamente.'
      falhas++
      if (err.response?.status === 503) {
        interrompido = true
        ids.slice(i + 1).forEach(restante => { delete estado[restante] })
        break
      }
    }
    if (i < ids.length - 1) await esperar(PAUSA_ENTRE_ENVIOS_MS)
  }

  enviando.value = false
  selecionadas.value = selecionadas.value.filter(id => estado[id] !== 'ok')
  resumo.value = { ok, falhas, interrompido }
  // Recarrega: as enviadas saem da lista; as que falharam ficam com o motivo.
  await carregarPendentes()
}

onMounted(() => {
  atualizar()
  carregarConfiguracoes()
  carregarPendentes()
  // Atualiza sozinho a cada 10s até conectar (o QR code expira periodicamente).
  intervalo = setInterval(() => {
    if (!conectado.value) atualizar()
  }, 10000)
})

onUnmounted(() => {
  if (intervalo) clearInterval(intervalo)
  clearTimeout(temporizadorHistorico)
})
</script>

<style scoped>
.whatsapp-config {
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
  --vermelho:      #b94040;
  --vermelho-bg:   #fdeaea;
  --radius:        10px;
  --shadow:        0 2px 12px rgba(59,42,26,0.1);
}

.page-header { margin-bottom: 1.2rem; }
.page-title {
  font-size: 1.6rem; font-weight: 800; color: var(--marrom);
  border-left: 5px solid var(--dourado); padding-left: 0.75rem;
  display: flex; align-items: center; gap: 0.6rem;
}

/* ── LAYOUT ── */
.layout { display: grid; grid-template-columns: minmax(0, 480px); gap: 1.4rem; align-items: start; }
.layout.com-lista { grid-template-columns: minmax(0, 480px) minmax(0, 1fr); }
.coluna-esquerda { display: flex; flex-direction: column; gap: 1.2rem; }
@media (max-width: 960px) {
  .layout, .layout.com-lista { grid-template-columns: minmax(0, 1fr); }
}

/* ── CARTÃO DO QR CODE ── */
.status-card {
  background: var(--white); border-radius: var(--radius);
  padding: 1.6rem; box-shadow: var(--shadow);
  display: flex; flex-direction: column; align-items: center; gap: 1.2rem;
}

.status-linha {
  display: flex; align-items: center; gap: 0.6rem; width: 100%;
  font-weight: 700; font-size: 0.95rem; padding: 0.7rem 1rem; border-radius: 8px;
}
.status-linha.ok { background: var(--verde-bg); color: var(--verde); }
.status-linha.pendente { background: var(--creme); color: var(--text-muted); }
.status-dot { width: 10px; height: 10px; border-radius: 50%; background: currentColor; flex-shrink: 0; }

.qrcode-wrap { display: flex; flex-direction: column; align-items: center; gap: 0.8rem; }
.qrcode-img { width: 260px; height: 260px; border: 2px solid var(--creme-escuro); border-radius: 8px; }
.qrcode-hint { font-size: 0.85rem; color: var(--text-muted); text-align: center; max-width: 360px; }

.empty-state { color: var(--text-muted); font-style: italic; padding: 1rem; text-align: center; }

/* ── CARTÃO DE CONFIGURAÇÃO ── */
.config-card {
  background: var(--white); border-radius: var(--radius);
  padding: 1.2rem 1.4rem; box-shadow: var(--shadow);
}
.config-linha { display: flex; align-items: center; justify-content: space-between; gap: 1.2rem; cursor: pointer; }
.config-texto { display: flex; flex-direction: column; gap: 0.35rem; }
.config-texto strong { font-size: 0.95rem; color: var(--marrom); line-height: 1.35; }
.config-texto small { font-size: 0.82rem; color: var(--text-muted); line-height: 1.4; }

/* Chave liga/desliga */
.switch { display: inline-flex; flex-direction: column; align-items: center; gap: 0.3rem; flex-shrink: 0; position: relative; }
.switch input { position: absolute; opacity: 0; width: 100%; height: 100%; margin: 0; cursor: pointer; }
.switch-trilho {
  width: 46px; height: 26px; border-radius: 13px; background: #cfc3b3;
  position: relative; transition: background 0.2s;
}
.switch-bolinha {
  position: absolute; top: 3px; left: 3px; width: 20px; height: 20px; border-radius: 50%;
  background: var(--white); box-shadow: 0 1px 3px rgba(0,0,0,0.3); transition: transform 0.2s;
}
.switch.ligado .switch-trilho { background: var(--verde); }
.switch.ligado .switch-bolinha { transform: translateX(20px); }
.switch input:focus-visible + .switch-trilho { outline: 3px solid var(--dourado); outline-offset: 2px; }
.switch input:disabled { cursor: not-allowed; }
.switch input:disabled + .switch-trilho { opacity: 0.6; }
.switch-rotulo { font-size: 0.72rem; font-weight: 800; color: var(--text-muted); text-transform: uppercase; letter-spacing: 0.4px; }
.switch.ligado .switch-rotulo { color: var(--verde); }

.msg-erro {
  display: flex; align-items: center; gap: 0.4rem; margin: 0.8rem 0 0;
  font-size: 0.85rem; font-weight: 600; color: var(--vermelho);
}

/* ── COMANDAS PARA ENVIAR ── */
.comandas-card {
  background: var(--white); border-radius: var(--radius);
  padding: 1.4rem; box-shadow: var(--shadow);
}
.comandas-topo { display: flex; align-items: center; justify-content: space-between; gap: 1rem; margin-bottom: 0.9rem; }
.comandas-titulo { font-size: 1.1rem; font-weight: 800; color: var(--marrom); display: flex; align-items: center; gap: 0.6rem; margin: 0; }
.contador {
  background: var(--dourado); color: var(--marrom); border-radius: 999px;
  font-size: 0.78rem; font-weight: 800; padding: 2px 9px;
}

.aviso {
  font-size: 0.85rem; color: var(--text-muted); background: var(--creme);
  border-radius: 8px; padding: 0.6rem 0.8rem; margin: 0 0 0.8rem; line-height: 1.4;
}
.aviso-alerta { display: flex; align-items: center; gap: 0.4rem; background: var(--dourado-claro); color: #6b4c00; font-weight: 600; }

.resumo {
  font-size: 0.88rem; font-weight: 700; color: var(--verde); background: var(--verde-bg);
  border-radius: 8px; padding: 0.6rem 0.8rem; margin-bottom: 0.8rem;
}
.resumo-falha { color: var(--vermelho); background: var(--vermelho-bg); }

.historico { margin-top: 0; }
.historico-vazio { margin: 0.7rem 0.2rem 0; font-size: 0.85rem; color: var(--text-muted); }
.historico-lista { list-style: none; margin: 0.6rem 0 0; padding: 0; }
.historico-item { padding: 0.6rem 0.2rem; border-bottom: 1px solid var(--creme-escuro); }
.historico-item:last-child { border-bottom: none; }
.historico-nome { font-weight: 700; color: var(--marrom); font-size: 0.92rem; }
.historico-pet { font-weight: 400; color: var(--text); }
.historico-meta { display: flex; align-items: center; gap: 0.3rem; font-size: 0.8rem; color: var(--verde, #5c7a3e); margin-top: 0.15rem; }
.busca-comandas { max-width: none; margin-bottom: 0.9rem; }
.barra-selecao {
  display: flex; align-items: center; justify-content: space-between; gap: 1rem;
  padding: 0.6rem 0; border-bottom: 2px solid var(--creme-escuro); margin-bottom: 0.5rem;
}
.check-linha { display: flex; align-items: center; gap: 0.5rem; font-size: 0.9rem; font-weight: 700; color: var(--marrom); cursor: pointer; }
.check-linha input, .comanda-check { width: 18px; height: 18px; accent-color: var(--marrom); cursor: pointer; }

.lista-comandas { list-style: none; margin: 0; padding: 0; max-height: 560px; overflow-y: auto; }
.comanda-item {
  display: flex; align-items: flex-start; gap: 0.8rem;
  padding: 0.8rem 0.6rem; border-bottom: 1px solid var(--creme-escuro); border-radius: 6px;
}
.comanda-item.marcada { background: var(--creme); }
.comanda-check { margin-top: 3px; flex-shrink: 0; }
.comanda-info { flex: 1; min-width: 0; }
.comanda-cliente { font-weight: 800; color: var(--marrom); font-size: 0.95rem; }
.comanda-pet { color: var(--text); font-size: 0.9rem; }
.comanda-meta { color: var(--text-muted); font-size: 0.78rem; margin-top: 2px; }
.comanda-estado { display: flex; align-items: center; gap: 0.35rem; font-size: 0.82rem; font-weight: 700; margin-top: 0.35rem; color: var(--text-muted); }
.comanda-estado.ok { color: var(--verde); }
.comanda-estado.erro { color: var(--vermelho); }
.comanda-meta .icone { vertical-align: -2px; }
.link-corrigir {
  display: inline-flex; align-items: center; gap: 0.3rem; margin-top: 0.4rem;
  background: none; border: none; padding: 0; cursor: pointer;
  color: var(--marrom); font-size: 0.82rem; font-weight: 800; text-decoration: underline;
}
.link-corrigir:disabled { opacity: 0.5; cursor: not-allowed; }
.form-numero { display: flex; flex-wrap: wrap; align-items: center; gap: 0.4rem; margin-top: 0.5rem; }
.form-numero input {
  width: 170px; padding: 0.4rem 0.6rem; border: 2px solid var(--dourado); border-radius: 7px;
  font-size: 0.88rem; background: #fff;
}
.form-numero input:focus { outline: none; border-color: var(--marrom); }
.numero-erro { flex-basis: 100%; margin: 0; color: var(--vermelho); font-size: 0.8rem; font-weight: 700; }

/* ── BOTÕES ── */
.btn {
  display: inline-flex; align-items: center; justify-content: center; gap: 0.5rem;
  padding: 0.65rem 1.4rem; border: none; border-radius: 7px;
  font-weight: 700; cursor: pointer; font-size: 0.95rem; transition: all 0.15s;
}
.btn-sm { padding: 0.4rem 0.9rem; font-size: 0.85rem; }
.btn-primario { background: var(--marrom); color: var(--dourado); }
.btn-primario:hover:not(:disabled) { background: var(--marrom-medio); }
.btn-primario:disabled { opacity: 0.55; cursor: not-allowed; }
.btn-ghost { background: var(--white); color: var(--marrom); border: 2px solid var(--creme-escuro); }
.btn-ghost:hover:not(:disabled) { border-color: var(--dourado); }
.btn-ghost:disabled { opacity: 0.55; cursor: not-allowed; }

.spinner {
  display: inline-block; width: 0.9em; height: 0.9em; border: 2px solid currentColor;
  border-right-color: transparent; border-radius: 50%; animation: girar 0.7s linear infinite;
  vertical-align: -0.1em; margin-right: 0.3rem;
}
@keyframes girar { to { transform: rotate(360deg); } }
.search-box { position: relative; display: flex; align-items: center; }
.search-icon { position: absolute; left: 0.75rem; font-size: 0.9rem; opacity: 0.6; pointer-events: none; }
.search-input {
  width: 100%;
  padding: 0.6rem 2rem 0.6rem 2.2rem;
  border: 2px solid var(--creme-escuro); border-radius: 8px;
  background: var(--creme); color: var(--text); font-size: 0.9rem;
  box-sizing: border-box;
  transition: border-color 0.15s;
}
.search-input:focus { border-color: var(--dourado); outline: none; }
.search-clear {
  position: absolute; right: 0.6rem;
  border: none; background: none; cursor: pointer;
  color: var(--text-muted); font-size: 0.85rem; font-weight: 700;
  padding: 0.2rem; line-height: 1; display: flex;
}
.search-clear:hover { color: var(--marrom); }
.nowrap { white-space: nowrap; }
</style>
