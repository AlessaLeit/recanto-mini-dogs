<template>
  <div class="relatorios-view">
    <div class="page-header">
      <h1 class="page-title">Relatórios Mensais</h1>
    </div>

    <div class="filtros-card">
      <button class="btn-seta" @click="mudarMes(-1)" aria-label="Mês anterior" title="Mês anterior">‹</button>
      <div class="form-group">
        <label for="filtro-mes">Mês</label>
        <select id="filtro-mes" v-model="mes">
          <option v-for="(nome, index) in meses" :key="index" :value="index + 1">{{ nome }}</option>
        </select>
      </div>
      <div class="form-group form-group-ano">
        <label for="filtro-ano">Ano</label>
        <input id="filtro-ano" v-model.number="ano" type="number" min="2020" max="2030" />
      </div>
      <button class="btn-seta" @click="mudarMes(1)" aria-label="Próximo mês" title="Próximo mês">›</button>
      <button v-if="!ehMesAtual" class="btn btn-ghost" @click="irParaMesAtual">Mês atual</button>
    </div>

    <div v-if="erro" class="aviso-erro" role="alert">
      {{ erro }}
      <button class="btn btn-ghost" @click="gerarRelatorio">Tentar de novo</button>
    </div>

    <div v-if="loading && !relatorio" class="carregando">Carregando relatório...</div>

    <div v-if="relatorio" class="relatorio-resultado" :class="{ atualizando: loading }">
      <div class="resultado-titulo">
        Resumo de {{ relatorio.periodo.nome_mes }} / {{ relatorio.periodo.ano }}
      </div>

      <div class="resumo-grid">
        <div class="resumo-card banhos">
          <div class="resumo-icone"><Icone nome="banho" /></div>
          <div class="resumo-valor">{{ relatorio.resumo.total_banhos_realizados }}</div>
          <div class="resumo-label">Banhos Realizados</div>
          <div class="resumo-sub" v-if="relatorio.banhos">
            {{ relatorio.banhos.realizados_pacote }} de pacote · {{ relatorio.banhos.realizados_avulso }} avulso(s)
            <br />{{ relatorio.banhos.faltas }} falta(s) · {{ relatorio.banhos.pendentes }} a fazer
          </div>
        </div>
        <div class="resumo-card prevista">
          <div class="resumo-icone"><Icone nome="lista" /></div>
          <div class="resumo-valor">R$ {{ formatarValor(relatorio.resumo.receita_prevista) }}</div>
          <div class="resumo-label">Valor do Mês</div>
          <div class="resumo-sub" v-if="relatorio.origem">
            Pacotes R$ {{ formatarValor(relatorio.origem.pacotes.previsto) }}
            <br />Avulsos R$ {{ formatarValor(relatorio.origem.avulsos.previsto) }}
          </div>
        </div>
        <div class="resumo-card recebida">
          <div class="resumo-icone"><Icone nome="check" /></div>
          <div class="resumo-valor">R$ {{ formatarValor(relatorio.resumo.receita_recebida) }}</div>
          <div class="resumo-label">Já Recebido</div>
          <div class="resumo-sub" v-if="relatorio.origem">
            Pacotes R$ {{ formatarValor(relatorio.origem.pacotes.recebido) }}
            <br />Avulsos R$ {{ formatarValor(relatorio.origem.avulsos.recebido) }}
          </div>
        </div>
        <div class="resumo-card pendente">
          <div class="resumo-icone"><Icone nome="relogio" /></div>
          <div class="resumo-valor">R$ {{ formatarValor(relatorio.resumo.receita_pendente) }}</div>
          <div class="resumo-label">Falta Receber</div>
          <div class="resumo-sub">dos banhos deste mês</div>
        </div>
      </div>

      <div class="taxa-bar">
        <div class="taxa-texto">
          Recebido do mês: <strong>{{ formatarPercentual(relatorio.resumo.taxa_recebimento) }}</strong>
        </div>
        <div class="taxa-trilho" role="progressbar" :aria-valuenow="relatorio.resumo.taxa_recebimento" aria-valuemin="0" aria-valuemax="100">
          <div class="taxa-preenchido" :style="{ width: Math.min(100, relatorio.resumo.taxa_recebimento) + '%' }"></div>
        </div>
        <p class="taxa-nota">
          Conta os pacotes deste mês (pelo valor final: banho com falta não é cobrado) e os banhos avulsos com data no mês.
        </p>
      </div>

      <div v-if="caixa" class="card caixa-card">
        <div class="card-title">
          <span class="card-title-bar"></span><Icone nome="dinheiro" />
          Caixa de {{ relatorio.periodo.nome_mes }}
          <span class="card-total caixa-total">R$ {{ formatarValor(caixa.total) }}</span>
        </div>
        <p class="caixa-nota">
          Dinheiro que entrou no mês, pela data do pagamento (de qualquer mês de banho).
          Crédito usado num pacote não conta de novo: ele já entrou quando foi pago.
        </p>

        <p v-if="!caixa.lancamentos.length" class="vazio">Nenhum pagamento registrado neste mês.</p>
        <template v-else>
          <div class="caixa-grid">
            <div class="caixa-bloco">
              <div class="caixa-subtitulo">De onde veio</div>
              <div class="caixa-linha"><span>Pacotes</span><strong>R$ {{ formatarValor(caixa.por_origem.pacotes) }}</strong></div>
              <div class="caixa-linha"><span>Adiantado / pago a mais</span><strong>R$ {{ formatarValor(caixa.por_origem.creditos) }}</strong></div>
              <div class="caixa-linha"><span>Banhos avulsos</span><strong>R$ {{ formatarValor(caixa.por_origem.avulsos) }}</strong></div>
            </div>
            <div class="caixa-bloco">
              <div class="caixa-subtitulo">Forma de pagamento</div>
              <div v-for="f in caixa.por_forma" :key="f.forma" class="forma-item">
                <div class="caixa-linha">
                  <span>{{ f.rotulo }} <small>({{ f.quantidade }})</small></span>
                  <strong>R$ {{ formatarValor(f.valor) }}</strong>
                </div>
                <div class="forma-trilho"><div class="forma-barra" :class="'forma-' + f.forma" :style="{ width: percentualForma(f) + '%' }"></div></div>
              </div>
              <p v-if="caixa.por_forma.some(f => f.forma === 'nao_informada')" class="caixa-dica">
                "Não informada": banho avulso marcado como pago antes de existir a escolha da forma.
              </p>
            </div>
          </div>

          <button class="btn btn-ghost btn-lancamentos" @click="mostrarLancamentos = !mostrarLancamentos" :aria-expanded="mostrarLancamentos">
            {{ mostrarLancamentos ? 'Esconder' : 'Ver' }} lançamentos ({{ caixa.lancamentos.length }})
          </button>
          <div v-if="mostrarLancamentos" class="lancamentos">
            <component
              :is="l.pacote_id ? 'router-link' : 'div'"
              v-for="(l, i) in caixa.lancamentos"
              :key="i"
              :to="l.pacote_id ? `/pacotes/${l.pacote_id}` : undefined"
              class="lancamento"
              :class="{ clicavel: l.pacote_id }"
            >
              <div class="lancamento-data">{{ formatarData(l.data) }}</div>
              <div class="lancamento-info">
                <div class="item-titulo">{{ [l.pet, l.cliente].filter(Boolean).join(' — ') }}</div>
                <div class="item-sub">{{ l.descricao }} · {{ rotuloForma(l.forma) }}</div>
              </div>
              <div class="lancamento-valor">R$ {{ formatarValor(l.valor) }}</div>
            </component>
          </div>
        </template>
      </div>

      <div class="detalhes-grid">
        <div class="card">
          <div class="card-title">
            <span class="card-title-bar"></span><Icone nome="dinheiro" />
            A Receber até {{ relatorio.periodo.nome_mes }} ({{ cobrancas.length }})
            <span v-if="cobrancas.length" class="card-total">R$ {{ formatarValor(relatorio.resumo.total_cobrancas_pendentes) }}</span>
          </div>
          <p v-if="!cobrancas.length" class="vazio">Nada pendente. Tudo recebido até este mês.</p>
          <div v-else class="lista-scroll">
            <component
              :is="item.pacote_id ? 'router-link' : 'div'"
              v-for="item in cobrancas"
              :key="item.tipo + item.id"
              :to="item.pacote_id ? `/pacotes/${item.pacote_id}` : undefined"
              class="lista-item cobranca"
              :class="{ clicavel: item.pacote_id }"
            >
              <div class="cobranca-linha">
                <div class="item-titulo">{{ item.pet }} — {{ item.cliente }}</div>
                <div class="cobranca-saldo">R$ {{ formatarValor(item.saldo) }}</div>
              </div>
              <div class="cobranca-linha">
                <div class="item-sub">
                  <span class="chip-mes">{{ item.mes }}</span>
                  {{ item.descricao }}
                  <template v-if="item.pago > 0"> · pago R$ {{ formatarValor(item.pago) }} de R$ {{ formatarValor(item.valor) }}</template>
                </div>
                <span class="status-badge" :class="'status-' + item.status">{{ rotuloPagamento(item.status) }}</span>
              </div>
              <div v-if="item.banhos_sem_marcar" class="item-alerta">
                <Icone nome="alerta" /> {{ item.banhos_sem_marcar }} banho(s) com data passada ainda sem marcar como feito ou falta
              </div>
              <div class="item-contato" v-if="item.whatsapp"><Icone nome="mensagem" /> {{ item.whatsapp }}</div>
            </component>
          </div>
        </div>

        <div class="card">
          <div class="card-title"><span class="card-title-bar"></span><Icone nome="nota" /> Banhos com Observações ({{ observacoes.length }})</div>
          <p v-if="!observacoes.length" class="vazio">Nenhum banho com observação neste mês.</p>
          <div v-else class="lista-scroll">
            <div
              v-for="item in observacoes"
              :key="item.banho_id"
              class="lista-item"
            >
              <div class="cobranca-linha">
                <div class="item-titulo">
                  {{ item.cachorro.nome }} — {{ formatarData(item.data_banho) }}
                  <span v-if="!item.pacote_id" class="tag-avulso">avulso</span>
                </div>
                <div v-if="item.valor_extra > 0" class="item-extra">+ R$ {{ formatarValor(item.valor_extra) }}</div>
              </div>
              <div class="item-obs">{{ item.observacao }}</div>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { formatarValor } from '../utils/valor.js'
import Icone from '../components/Icone.vue'
import { ref, computed, watch, onMounted } from 'vue'
import api from '../api'
import { formatarDataBR as formatarData } from '../utils/data.js'

const meses = ['Janeiro', 'Fevereiro', 'Março', 'Abril', 'Maio', 'Junho', 'Julho', 'Agosto', 'Setembro', 'Outubro', 'Novembro', 'Dezembro']
const hoje = new Date()
const mes = ref(hoje.getMonth() + 1)
const ano = ref(hoje.getFullYear())
const loading = ref(false)
const erro = ref('')
const relatorio = ref(null)

const ehMesAtual = computed(() => mes.value === hoje.getMonth() + 1 && ano.value === hoje.getFullYear())
const cobrancas = computed(() => relatorio.value?.detalhes?.cobrancas_pendentes || [])
const observacoes = computed(() => relatorio.value?.detalhes?.banhos_com_observacoes || [])
const caixa = computed(() => relatorio.value?.caixa || null)
const mostrarLancamentos = ref(false)

const FORMAS = { pix: 'Pix', dinheiro: 'Dinheiro', cartao_debito: 'Cartão de débito', cartao_credito: 'Cartão de crédito', outro: 'Outro' }
function rotuloForma(forma) {
  return FORMAS[forma] || 'Forma não informada'
}
function percentualForma(f) {
  const maior = Math.max(...(caixa.value?.por_forma || []).map(x => x.valor), 0)
  return maior > 0 ? Math.max(2, Math.round((f.valor / maior) * 100)) : 0
}

const ROTULOS_PAGAMENTO = { em_aberto: 'Em aberto', parcial: 'Parcial', atrasado: 'Atrasado', fechado: 'Fechado · A pagar', pago: 'Pago' }
function rotuloPagamento(status) {
  return ROTULOS_PAGAMENTO[status] || status
}

function formatarPercentual(valor) {
  return Number(valor || 0).toLocaleString('pt-BR', { maximumFractionDigits: 1 }) + '%'
}

function mudarMes(delta) {
  let m = mes.value + delta
  let a = ano.value
  if (m < 1) { m = 12; a-- }
  if (m > 12) { m = 1; a++ }
  if (a < 2020 || a > 2030) return
  mes.value = m
  ano.value = a
}

function irParaMesAtual() {
  mes.value = hoje.getMonth() + 1
  ano.value = hoje.getFullYear()
}

let pedido = 0
async function gerarRelatorio() {
  if (!Number.isInteger(ano.value) || ano.value < 2020 || ano.value > 2030) return
  const meu = ++pedido
  loading.value = true
  erro.value = ''
  try {
    const response = await api.get('/relatorios/mensal', { params: { ano: ano.value, mes: mes.value } })
    if (meu === pedido) relatorio.value = response.data
  } catch (err) {
    if (meu === pedido) erro.value = 'Não foi possível carregar o relatório. ' + (err.response?.data?.detail || '')
  } finally {
    if (meu === pedido) loading.value = false
  }
}

// Gera sozinho ao abrir e sempre que muda o mês ou o ano
watch([mes, ano], gerarRelatorio)
onMounted(gerarRelatorio)
</script>

<style scoped>
.relatorios-view {
  --marrom:        #3b2a1a;
  --marrom-medio:  #5a3e28;
  --marrom-claro:  #8b6340;
  --dourado:       #d4a843;
  --dourado-claro: #f5e4a8;
  --dourado-bg:    #fdf6e3;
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

/* FILTROS */
.filtros-card {
  background: var(--white); border-radius: var(--radius);
  padding: 1.2rem 1.4rem; box-shadow: var(--shadow);
  display: flex; gap: 1rem; align-items: flex-end;
  margin-bottom: 1.5rem; border-left: 5px solid var(--marrom);
}
.form-group { flex: 1; margin-bottom: 0; }
.form-group label { display: block; margin-bottom: 0.3rem; font-weight: 700; font-size: 0.88rem; color: var(--marrom); }
.form-group select,
.form-group input {
  width: 100%; padding: 0.6rem 0.75rem;
  border: 2px solid var(--creme-escuro); border-radius: 7px;
  font-size: 0.95rem; color: var(--text); background: var(--creme);
  transition: border-color 0.15s; box-sizing: border-box;
  height: 44px;
}
.form-group select:focus, .form-group input:focus { border-color: var(--dourado); outline: none; }

/* BOTÃO */
.btn { padding: 0.65rem 1.4rem; border: none; border-radius: 8px; font-weight: 700; cursor: pointer; font-size: 0.95rem; transition: all 0.15s; }
.btn-primario { background: var(--marrom); color: var(--dourado); }
.btn-primario:hover { background: var(--marrom-medio); }
.btn-primario:disabled { opacity: 0.6; cursor: not-allowed; }

/* RESULTADO */
.resultado-titulo {
  font-size: 1.15rem; font-weight: 800; color: var(--marrom);
  margin-bottom: 1.2rem; padding-left: 0.75rem;
  border-left: 5px solid var(--dourado);
}

/* RESUMO CARDS */
.resumo-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 1rem; margin-bottom: 1.2rem; }
.resumo-card {
  border-radius: var(--radius); padding: 1.3rem 1rem; text-align: center;
  color: var(--white); box-shadow: var(--shadow);
}
.resumo-card.banhos   { background: var(--marrom); }
.resumo-card.prevista { background: var(--marrom-claro); }
.resumo-card.recebida { background: var(--verde); }
.resumo-card.pendente { background: #9b6b3a; }
.resumo-icone { font-size: 1.6rem; margin-bottom: 0.4rem; }
.resumo-valor { font-size: 1.6rem; font-weight: 800; line-height: 1.1; }
.resumo-label { font-size: 0.78rem; opacity: 0.85; margin-top: 4px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.5px; }

/* TAXA */
.taxa-bar {
  text-align: center; padding: 0.9rem;
  background: var(--dourado-bg); border-radius: var(--radius);
  border: 2px solid var(--dourado-claro);
  margin-bottom: 1.5rem; font-size: 1rem; color: var(--marrom);
  font-weight: 700;
}
.taxa-bar strong { font-size: 1.2rem; color: var(--marrom); }

/* DETALHES */
.detalhes-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 1.2rem; }
.card {
  background: var(--white); border-radius: var(--radius);
  padding: 1.3rem; box-shadow: var(--shadow);
}
.card-title {
  font-size: 0.95rem; font-weight: 800; color: var(--marrom);
  display: flex; align-items: center; gap: 8px; margin-bottom: 1rem;
  padding-bottom: 0.7rem; border-bottom: 2px solid var(--creme-escuro);
}
.card-title-bar { display: inline-block; width: 4px; height: 15px; background: var(--dourado); border-radius: 2px; }

.lista-scroll { max-height: 560px; overflow-y: auto; }
.lista-item {
  padding: 0.9rem 0.6rem; border-bottom: 1px solid var(--creme-escuro);
}
.lista-item:last-child { border-bottom: none; }
.item-titulo { font-weight: 800; color: var(--marrom); font-size: 0.95rem; }
.item-sub { font-size: 0.83rem; color: var(--text-muted); margin-top: 2px; font-weight: 600; }
.item-contato { font-size: 0.83rem; color: var(--verde); margin-top: 3px; font-weight: 700; }
.item-obs {
  font-size: 0.85rem; color: var(--text-muted); margin-top: 6px;
  font-style: italic; background: var(--creme);
  padding: 0.4rem 0.6rem; border-radius: 5px;
}
.btn { display: inline-flex; align-items: center; justify-content: center; gap: 0.5rem; }

/* SETAS / MÊS ATUAL */
.btn-seta {
  flex: 0 0 auto; width: 44px; height: 44px; border-radius: 8px;
  border: 2px solid var(--creme-escuro); background: var(--creme);
  color: var(--marrom); font-size: 1.5rem; font-weight: 800; line-height: 1; cursor: pointer;
}
.btn-seta:hover { border-color: var(--dourado); }
.form-group-ano { flex: 0 0 140px; }
.btn-ghost { background: var(--creme-escuro); color: var(--marrom); }
.btn-ghost:hover { background: var(--dourado-claro); }

.carregando, .vazio { color: var(--text-muted); font-weight: 600; padding: 0.6rem 0.2rem; }
.aviso-erro {
  display: flex; align-items: center; justify-content: space-between; gap: 1rem;
  background: #fbeaea; color: #8a2c2c; border-left: 4px solid #b94040;
  padding: 0.8rem 1rem; border-radius: 8px; margin-bottom: 1rem; font-weight: 600;
}
.relatorio-resultado.atualizando { opacity: 0.6; transition: opacity 0.15s; }

.resumo-sub { font-size: 0.78rem; opacity: 0.9; margin-top: 0.55rem; line-height: 1.45; font-weight: 600; }

.taxa-texto { margin-bottom: 0.5rem; }
.taxa-trilho { height: 10px; background: var(--white); border-radius: 99px; overflow: hidden; border: 1px solid var(--dourado-claro); }
.taxa-preenchido { height: 100%; background: var(--verde); border-radius: 99px; transition: width 0.3s; }
.taxa-nota { margin: 0.55rem 0 0; font-size: 0.8rem; font-weight: 600; color: var(--text-muted); }

.card-total { margin-left: auto; color: #b94040; font-weight: 800; }

/* CAIXA */
.caixa-card { margin-bottom: 1.5rem; }
.caixa-total { color: var(--verde); font-size: 1.15rem; }
.caixa-nota { margin: -0.3rem 0 1rem; font-size: 0.83rem; color: var(--text-muted); font-weight: 600; }
.caixa-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 1.2rem; margin-bottom: 1rem; }
.caixa-bloco { background: var(--creme); border-radius: 8px; padding: 0.9rem 1rem; }
.caixa-subtitulo { font-size: 0.75rem; font-weight: 800; text-transform: uppercase; letter-spacing: 0.5px; color: var(--text-muted); margin-bottom: 0.5rem; }
.caixa-linha { display: flex; justify-content: space-between; gap: 0.8rem; padding: 0.3rem 0; font-size: 0.92rem; color: var(--text); }
.caixa-linha strong { color: var(--marrom); white-space: nowrap; }
.caixa-linha small { color: var(--text-muted); font-weight: 600; }
.forma-item + .forma-item { margin-top: 0.25rem; }
.forma-trilho { height: 6px; background: var(--white); border-radius: 99px; overflow: hidden; }
.forma-barra { height: 100%; border-radius: 99px; background: var(--marrom-claro); }
.forma-barra.forma-pix { background: var(--verde); }
.forma-barra.forma-dinheiro { background: var(--dourado); }
.forma-barra.forma-nao_informada { background: #b9a990; }
.caixa-dica { margin: 0.6rem 0 0; font-size: 0.78rem; color: var(--text-muted); }
.btn-lancamentos { width: 100%; }
.lancamentos { margin-top: 0.8rem; max-height: 480px; overflow-y: auto; }
.lancamento {
  display: grid; grid-template-columns: auto 1fr auto; gap: 0.8rem; align-items: center;
  padding: 0.7rem 0.5rem; border-bottom: 1px solid var(--creme-escuro); color: inherit; text-decoration: none; border-radius: 6px;
}
.lancamento:last-child { border-bottom: none; }
.lancamento.clicavel:hover { background: var(--creme); }
.lancamento-data { font-size: 0.85rem; font-weight: 700; color: var(--text-muted); white-space: nowrap; }
.lancamento-valor { font-weight: 800; color: var(--verde); white-space: nowrap; }
.lista-item.cobranca { display: block; color: inherit; text-decoration: none; border-radius: 6px; }
.lista-item.clicavel:hover { background: var(--creme); }
.cobranca-linha { display: flex; justify-content: space-between; align-items: center; gap: 0.75rem; }
.cobranca-saldo { font-weight: 800; color: #b94040; white-space: nowrap; }
.cobranca-linha .item-sub { margin-top: 4px; }
.chip-mes {
  display: inline-block; background: var(--dourado-bg); color: var(--marrom);
  border: 1px solid var(--dourado-claro); border-radius: 99px;
  padding: 0 0.5rem; font-size: 0.75rem; font-weight: 700; margin-right: 0.3rem;
}
.item-alerta { font-size: 0.8rem; color: #9b6b3a; margin-top: 4px; font-weight: 700; display: flex; align-items: center; gap: 4px; }
.tag-avulso { font-size: 0.72rem; font-weight: 700; color: var(--text-muted); background: var(--creme-escuro); border-radius: 99px; padding: 0.05rem 0.5rem; margin-left: 0.3rem; }
.item-extra { font-size: 0.85rem; font-weight: 800; color: var(--verde); white-space: nowrap; }
.status-badge {
  font-size: 0.72rem; font-weight: 800; padding: 0.15rem 0.55rem; border-radius: 99px;
  white-space: nowrap; background: var(--creme-escuro); color: var(--marrom);
}
.status-badge.status-atrasado { background: #fbeaea; color: #b94040; }
.status-badge.status-parcial { background: var(--dourado-bg); color: #9b6b3a; }
.status-badge.status-fechado { background: #e8eef8; color: #2f4f86; }

@media (max-width: 900px) {
  .caixa-grid { grid-template-columns: 1fr; }
  .resumo-grid { grid-template-columns: repeat(2, 1fr); }
  .detalhes-grid { grid-template-columns: 1fr; }
}
@media (max-width: 600px) {
  .filtros-card { flex-wrap: wrap; padding: 1rem; }
  .filtros-card .form-group { flex: 1 1 calc(50% - 0.5rem); }
  .filtros-card .btn-seta { order: 3; flex: 1 1 calc(50% - 0.5rem); }
  .filtros-card .btn-ghost { order: 4; flex: 1 1 100%; }
  .resumo-valor { font-size: 1.3rem; }
  .resumo-card { padding: 1rem 0.6rem; }
  .page-title { font-size: 1.35rem; }
  .lancamento { grid-template-columns: 1fr auto; }
  .lancamento-data { grid-column: 1 / -1; }
}
</style>
