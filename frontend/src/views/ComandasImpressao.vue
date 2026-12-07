<template>
  <div class="comandas-view">
    <div class="page-header">
      <h1 class="page-title"><Icone nome="impressora" /> Comandas para Imprimir</h1>
      <button @click="visualizarModelo" class="btn btn-ghost" :disabled="visualizando">
        <template v-if="visualizando">Gerando...</template><template v-else><Icone nome="olho" /> Visualizar Modelo A4</template>
      </button>
    </div>

    <div class="info-card">
      <div v-if="loading" class="empty-state">Carregando...</div>
      <template v-else>
        <p class="resumo">
          <strong>{{ pendentes.length }}</strong>
          comanda{{ pendentes.length === 1 ? '' : 's' }} pendente{{ pendentes.length === 1 ? '' : 's' }} de impressão
        </p>
        <button
          @click="baixarPdf"
          class="btn btn-primario"
          :disabled="pendentes.length === 0 || gerando"
        >
          <template v-if="gerando">Gerando PDF...</template><template v-else><Icone nome="nota" /> Gerar PDF (4 por folha A4)</template>
        </button>
        <p class="dica">
          Ao gerar o PDF, as comandas saem da fila e vão para "Já impressas".
          Se a impressão falhar, dá para imprimir de novo por lá.
        </p>
        <p v-if="mensagem" class="mensagem-ok" role="status"><Icone nome="check" /> {{ mensagem }}</p>
      </template>
    </div>

    <div class="lista-card" v-if="!loading && pendentes.length">
      <div class="card-title"><span class="card-title-bar"></span>Fila</div>
      <table class="comandas-table">
        <thead>
          <tr>
            <th>Cliente / Pet</th>
            <th>Pacote fechado em</th>
            <th>Valor</th>
            <th></th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="item in pendentes" :key="item.id">
            <td>
              <strong>{{ item.cliente_nome }}</strong>
              <div class="sub">{{ item.pet_nome }}</div>
            </td>
            <td class="col-data" data-label="Pacote fechado em">{{ formatarData(item.criado_em) }}</td>
            <td class="col-valor">R$ {{ formatarValor(item.total) }}</td>
            <td class="col-acao">
              <router-link :to="`/pacotes/${item.pacote_id}`" class="link-pacote"><Icone nome="olho" /> Ver pacote</router-link>
            </td>
          </tr>
        </tbody>
      </table>
    </div>


    <div class="lista-card" v-if="impressas.length">
      <div class="card-title-row">
        <div class="card-title"><span class="card-title-bar"></span>Já impressas</div>
        <button
          v-if="ultimoLote.length > 1"
          class="btn btn-ghost btn-sm"
          :disabled="reimprimindo !== null"
          @click="reimprimir(ultimoLote.map(i => i.id), 'lote')"
        >
          <template v-if="reimprimindo === 'lote'">Gerando...</template>
          <template v-else><Icone nome="impressora" /> Imprimir de novo o último lote ({{ ultimoLote.length }})</template>
        </button>
      </div>
      <table class="comandas-table">
        <thead>
          <tr>
            <th>Cliente / Pet</th>
            <th>Impressa em</th>
            <th>Valor</th>
            <th></th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="item in impressas" :key="item.id">
            <td>
              <strong>{{ item.cliente_nome }}</strong>
              <div class="sub">{{ item.pet_nome }}</div>
            </td>
            <td class="col-data" data-label="Impressa em">{{ formatarData(item.impresso_em) }}</td>
            <td class="col-valor">R$ {{ formatarValor(item.total) }}</td>
            <td class="col-acao">
              <button class="btn btn-ghost btn-sm" :disabled="reimprimindo !== null" @click="reimprimir([item.id], item.id)">
                <template v-if="reimprimindo === item.id">Gerando...</template>
                <template v-else><Icone nome="impressora" /> Imprimir de novo</template>
              </button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</template>

<script setup>
import Icone from '../components/Icone.vue'
import { ref, computed, onMounted } from 'vue'
import comandasApi from '../api/comandas'
import { formatarValor } from '../utils/valor.js'

const pendentes = ref([])
const impressas = ref([])
const reimprimindo = ref(null)   // id da comanda, 'lote' ou null
const mensagem = ref('')

// Comandas do último PDF gerado (mesmo horário de impressão).
const ultimoLote = computed(() => {
  const primeira = impressas.value[0]
  if (!primeira) return []
  return impressas.value.filter(i => i.impresso_em === primeira.impresso_em)
})
const loading = ref(false)
const gerando = ref(false)
const visualizando = ref(false)

// O backend pode mandar o horário em UTC sem fuso: nesse caso força UTC.
function formatarData(dataStr) {
  if (!dataStr) return '-'
  const temFuso = /Z$|[+-]\d{2}:?\d{2}$/.test(dataStr)
  const d = new Date(temFuso ? dataStr : `${dataStr}Z`)
  const data = d.toLocaleDateString('pt-BR')
  const hora = d.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' })
  return `${data} às ${hora}`
}

function baixarArquivo(blob, nome) {
  const url = window.URL.createObjectURL(new Blob([blob], { type: 'application/pdf' }))
  const link = document.createElement('a')
  link.href = url
  link.download = nome
  document.body.appendChild(link)
  link.click()
  link.remove()
  window.URL.revokeObjectURL(url)
}

async function carregarImpressas() {
  try {
    impressas.value = (await comandasApi.listarImpressas()).data
  } catch {
    impressas.value = []
  }
}

async function reimprimir(ids, marcador) {
  reimprimindo.value = marcador
  mensagem.value = ''
  try {
    const response = await comandasApi.reimprimir(ids)
    baixarArquivo(response.data, `comandas-reimpressao-${new Date().toISOString().split('T')[0]}.pdf`)
  } catch (err) {
    alert('Erro ao gerar PDF: ' + (err.response?.data?.detail || err.message))
  } finally {
    reimprimindo.value = null
  }
}

async function carregar() {
  loading.value = true
  try {
    const response = await comandasApi.listarPendentes()
    pendentes.value = response.data
  } catch (err) {
    alert('Erro ao carregar comandas pendentes: ' + (err.response?.data?.detail || err.message))
  } finally {
    loading.value = false
  }
}

async function baixarPdf() {
  gerando.value = true
  try {
    const response = await comandasApi.gerarPdf()
    if (response.status === 204) {
      alert('Não há comandas pendentes para imprimir.')
      return
    }
    const quantidade = pendentes.value.length
    baixarArquivo(response.data, `comandas-${new Date().toISOString().split('T')[0]}.pdf`)
    await carregar()
    await carregarImpressas()
    mensagem.value = `PDF gerado com ${quantidade} comanda${quantidade === 1 ? '' : 's'}.`
  } catch (err) {
    alert('Erro ao gerar PDF: ' + (err.response?.data?.detail || err.message))
  } finally {
    gerando.value = false
  }
}

async function visualizarModelo() {
  visualizando.value = true
  try {
    const response = await comandasApi.visualizarModelo()
    const url = window.URL.createObjectURL(new Blob([response.data], { type: 'application/pdf' }))
    window.open(url, '_blank')
  } catch (err) {
    alert('Erro ao gerar modelo: ' + (err.response?.data?.detail || err.message))
  } finally {
    visualizando.value = false
  }
}

onMounted(() => { carregar(); carregarImpressas() })
</script>

<style scoped>
.comandas-view {
  --marrom:        #3b2a1a;
  --marrom-medio:  #5a3e28;
  --dourado:       #d4a843;
  --creme:         #faf6ef;
  --creme-escuro:  #f0e8d8;
  --text:          #2e1e0f;
  --text-muted:    #7a6251;
  --white:         #ffffff;
  --radius:        10px;
  --shadow:        0 2px 12px rgba(59,42,26,0.1);
}

.page-header {
  margin-bottom: 1.2rem; display: flex; align-items: center;
  justify-content: space-between; gap: 1rem; flex-wrap: wrap;
}
.page-title {
  font-size: 1.6rem; font-weight: 800; color: var(--marrom);
  border-left: 5px solid var(--dourado); padding-left: 0.75rem;
}

.info-card,
.lista-card {
  background: var(--white); border-radius: var(--radius);
  padding: 1.4rem; box-shadow: var(--shadow); margin-bottom: 1.2rem;
}
.resumo { font-size: 1.05rem; color: var(--text); margin-bottom: 1rem; }
.dica { margin: 0.8rem 0 0; color: var(--text-muted); font-size: 0.85rem; }
.mensagem-ok {
  display: flex; align-items: center; gap: 0.4rem; margin: 0.8rem 0 0;
  padding: 0.55rem 0.8rem; border-radius: 7px; background: #eef4e6; color: #4f6f37; font-weight: 700; font-size: 0.9rem;
}
.card-title-row { display: flex; align-items: center; justify-content: space-between; gap: 0.8rem; flex-wrap: wrap; margin-bottom: 1rem; }
.card-title-row .card-title { margin-bottom: 0; }
.col-valor { white-space: nowrap; font-weight: 700; }
.col-acao { text-align: right; white-space: nowrap; }
.link-pacote { display: inline-flex; align-items: center; gap: 0.35rem; color: var(--marrom); font-weight: 700; font-size: 0.85rem; }
.link-pacote:hover { color: var(--dourado); }
.btn-sm { padding: 0.4rem 0.8rem; font-size: 0.85rem; }

.card-title {
  font-size: 1rem; font-weight: 800; color: var(--marrom);
  margin-bottom: 1rem; display: flex; align-items: center; gap: 8px;
}
.card-title-bar { display: inline-block; width: 4px; height: 16px; background: var(--dourado); border-radius: 2px; }

.empty-state { text-align: center; padding: 2rem; color: var(--text-muted); font-style: italic; }

.comandas-table { width: 100%; border-collapse: collapse; }
.comandas-table th {
  padding: 0.7rem 0.9rem; text-align: left; background: var(--creme);
  font-weight: 800; color: var(--text-muted); font-size: 0.78rem;
  text-transform: uppercase; letter-spacing: 0.5px;
  border-bottom: 2px solid var(--creme-escuro);
}
.comandas-table td {
  padding: 0.7rem 0.9rem; border-bottom: 1px solid var(--creme-escuro);
  font-size: 0.9rem; color: var(--text);
}
.comandas-table tbody tr:last-child td { border-bottom: none; }
.sub { color: var(--text-muted); font-size: 0.82rem; margin-top: 2px; }

.btn {
  padding: 0.65rem 1.2rem; border: none; border-radius: 7px;
  font-weight: 700; cursor: pointer; font-size: 0.95rem; transition: all 0.15s;
}
.btn-primario { background: var(--marrom); color: var(--dourado); }
.btn-primario:hover:not(:disabled) { background: var(--marrom-medio); }
.btn-primario:disabled { opacity: 0.6; cursor: not-allowed; }
.btn-ghost {
  background: var(--white); color: var(--marrom); border: 2px solid var(--creme-escuro);
}
.btn-ghost:hover:not(:disabled) { border-color: var(--dourado); }
.btn-ghost:disabled { opacity: 0.6; cursor: not-allowed; }
.page-title { display: flex; align-items: center; gap: 0.6rem; }
.btn { display: inline-flex; align-items: center; justify-content: center; gap: 0.5rem; }

/* Celular: cada comanda vira um cartão (nome e valor em cima, data e botão embaixo) */
@media (max-width: 640px) {
  .comandas-table thead { display: none; }
  .comandas-table, .comandas-table tbody { display: block; }
  .comandas-table tbody tr {
    display: grid; grid-template-columns: 1fr auto; gap: 0.4rem 0.8rem; align-items: center;
    padding: 0.8rem 0; border-bottom: 1px solid var(--creme-escuro);
  }
  .comandas-table tbody tr:last-child { border-bottom: none; }
  .comandas-table td { display: block; padding: 0; border: none; }
  .comandas-table .col-valor { text-align: right; font-weight: 800; white-space: nowrap; }
  .comandas-table .col-data { grid-column: 1 / -1; color: var(--text-muted); font-size: 0.85rem; }
  .comandas-table .col-data::before { content: attr(data-label) ": "; font-weight: 700; }
  .comandas-table .col-acao { grid-column: 1 / -1; }
  .comandas-table .col-acao .btn { width: 100%; min-height: 40px; }
}
</style>
