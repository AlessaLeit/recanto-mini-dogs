<template>
  <div class="clientes-view">
    <div class="page-header">
      <div>
        <h1 class="page-title">Clientes e Pets</h1>
      </div>
      <button @click="erroForm = ''; showNovoCliente = true" class="btn btn-primario">+ Novo Cliente</button>
    </div>

    <div class="search-card">
      <div class="search-box">
        <Icone nome="busca" class="search-icone" />
        <input
          v-model="busca"
          id="busca-clientes"
          type="text"
          placeholder="Buscar por nome do cliente ou pet..."
          aria-label="Buscar por nome do cliente ou pet"
          class="search-input"
        />
        <button v-if="busca" class="search-limpar" @click="busca = ''" aria-label="Limpar busca"><Icone nome="fechar" /></button>
      </div>
      <div class="contagem">
        {{ clientesFiltrados.length }} {{ clientesFiltrados.length === 1 ? 'cliente' : 'clientes' }} ·
        {{ totalPetsFiltrados }} {{ totalPetsFiltrados === 1 ? 'pet' : 'pets' }}
      </div>
    </div>

    <div v-if="clientesFiltrados.length === 0" class="empty-state">
      <template v-if="busca">Nenhum cliente ou pet encontrado para "{{ busca }}".</template>
      <template v-else>Nenhum cliente cadastrado ainda. Clique em "+ Novo Cliente" para começar.</template>
    </div>

    <div class="clientes-lista">
      <div v-for="cliente in clientesFiltrados" :key="cliente.id" class="cliente-card">
        <div class="cliente-header">
          <div>
            <h3 class="cliente-nome cliente-nome-link" @click="verDetalhesCliente(cliente)" title="Ver detalhes do cliente">{{ cliente.nome }}</h3>
            <div class="cliente-info">
              <span v-if="cliente.whatsapp">{{ cliente.whatsapp }}</span>
              <span v-if="cliente.endereco">{{ cliente.endereco }}</span>
              <span class="comanda-badge" :class="cliente.envio_comanda">
                {{ cliente.envio_comanda === 'whatsapp' ? 'Comanda por WhatsApp' : 'Comanda impressa' }}
              </span>
              <span
                v-if="cliente.envio_comanda === 'whatsapp' && !cliente.whatsapp"
                class="aviso-sem-zap"
                title="Edite o cliente e informe o número, senão a comanda não é enviada"
              ><Icone nome="alerta" /> Sem WhatsApp cadastrado</span>
            </div>
          </div>
          <div class="cliente-actions">
            <button @click="verDetalhesCliente(cliente)" class="btn btn-verde btn-sm">Ver detalhes</button>
            <button @click="editarCliente(cliente)" class="btn btn-ghost btn-sm">Editar</button>
            <button @click="adicionarCachorro(cliente)" class="btn btn-dourado btn-sm">+ Pet</button>
            <button @click="confirmarExclusao(cliente)" class="btn btn-danger btn-sm" title="Excluir" aria-label="Excluir"><svg class="icone-btn" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="3 6 5 6 21 6"/><path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"/><path d="M10 11v6"/><path d="M14 11v6"/><path d="M9 6V4a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v2"/></svg></button>
          </div>
        </div>

        <div class="cachorros-lista" v-if="cliente.cachorros?.length">
          <div class="pets-label">Pets:</div>
          <div v-for="dog in cliente.cachorros" :key="dog.id" class="cachorro-item">
            <div class="dog-header">
              <div class="dog-left">
                <span class="dog-nome">{{ dog.nome }}</span>
                <span class="dog-info">{{ [dog.raca, rotuloPorte(dog.porte)].filter(Boolean).join(' · ') }}</span>
              </div>
              <div class="dog-actions">
                <button @click="editarCachorro(cliente, dog)" class="btn btn-ghost btn-sm">Editar</button>
                <button @click="verPacotesCachorro(dog)" class="btn btn-verde btn-sm">Pacotes</button>
                <button @click="confirmarExclusaoCachorro(cliente.id, dog)" class="btn btn-danger btn-sm" title="Excluir" aria-label="Excluir"><svg class="icone-btn" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="3 6 5 6 21 6"/><path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"/><path d="M10 11v6"/><path d="M14 11v6"/><path d="M9 6V4a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v2"/></svg></button>
              </div>
            </div>
            <span v-if="dog.observacoes" class="dog-obs">{{ dog.observacoes }}</span>
          </div>
        </div>
        <div v-else class="no-pets">Nenhum pet cadastrado ainda.</div>
      </div>
    </div>

    <!-- Modal Cliente -->
    <div class="modal-wrap" v-if="showNovoCliente">
      <div class="modal-overlay" @click="showNovoCliente = false"></div>
      <div class="modal-content">
        <h3 class="modal-title">{{ editando ? 'Editar' : 'Novo' }} Cliente</h3>
        <form @submit.prevent="salvarCliente">
          <div class="form-group">
            <label for="cliente-nome">Nome *</label>
            <input id="cliente-nome" v-model="formCliente.nome" required maxlength="100" autocomplete="off" />
          </div>
          <div class="form-group">
            <label for="cliente-whatsapp">WhatsApp</label>
            <input id="cliente-whatsapp" v-model="formCliente.whatsapp" placeholder="Ex: (11) 98765-4321"
              inputmode="tel" autocomplete="off" maxlength="15" @input="mascararWhatsapp" />
          </div>
          <div class="form-group">
            <label for="cliente-endereco">Endereço</label>
            <input id="cliente-endereco" v-model="formCliente.endereco" />
          </div>
          <div class="form-group">
            <label for="cliente-envio-comanda">Recebe comanda por</label>
            <select id="cliente-envio-comanda" v-model="formCliente.envio_comanda">
              <option value="impresso">Impresso</option>
              <option value="whatsapp">WhatsApp</option>
            </select>
          </div>
          <p v-if="erroForm" class="form-erro" role="alert">{{ erroForm }}</p>
          <div class="form-actions">
            <button type="button" @click="showNovoCliente = false" class="btn btn-cancelar">Cancelar</button>
            <button type="submit" class="btn btn-primario">Salvar</button>
          </div>
        </form>
      </div>
    </div>

    <!-- Modal Pet -->
    <div class="modal-wrap" v-if="showNovoCachorro">
      <div class="modal-overlay" @click="showNovoCachorro = false"></div>
      <div class="modal-content">
        <h3 class="modal-title">{{ editandoDog ? 'Editar' : 'Novo' }} Pet — {{ clienteAtual?.nome }}</h3>
        <form @submit.prevent="salvarCachorro">
          <div class="form-group">
            <label for="pet-nome">Nome *</label>
            <input id="pet-nome" v-model="formCachorro.nome" required maxlength="100" autocomplete="off" />
          </div>
          <div class="form-group">
            <label for="pet-raca">Raça</label>
            <input id="pet-raca" v-model="formCachorro.raca" maxlength="50" autocomplete="off" />
          </div>
          <div class="form-group">
            <label for="pet-porte">Porte *</label>
            <select id="pet-porte" v-model="formCachorro.porte" required>
              <option value="pequeno">Pequeno</option>
              <option value="medio">Médio</option>
              <option value="grande">Grande</option>
            </select>
          </div>
          <div class="form-group">
            <label for="pet-obs">Observações</label>
            <textarea id="pet-obs" v-model="formCachorro.observacoes" rows="3"></textarea>
          </div>
          <p v-if="erroForm" class="form-erro" role="alert">{{ erroForm }}</p>
          <div class="form-actions">
            <button type="button" @click="showNovoCachorro = false" class="btn btn-cancelar">Cancelar</button>
            <button type="submit" class="btn btn-primario">Salvar</button>
          </div>
        </form>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { useClientesStore } from '../stores/clientes'
import Icone from '../components/Icone.vue'

const router = useRouter()
const clientesStore = useClientesStore()

const busca = ref('')
const showNovoCliente = ref(false)
const showNovoCachorro = ref(false)
const editando = ref(false)
const editandoDog = ref(false)
const clienteAtual = ref(null)
const dogAtual = ref(null)

const erroForm = ref('')
const rotuloPorte = (p) => ({ pequeno: 'Pequeno', medio: 'Médio', grande: 'Grande' }[p] || p)

// Máscara enquanto digita: 11987654321 -> (11) 98765-4321
function mascararWhatsapp() {
  const d = (formCliente.value.whatsapp || '').replace(/\D/g, '').slice(0, 11)
  let t = d
  if (d.length > 10) t = `(${d.slice(0, 2)}) ${d.slice(2, 7)}-${d.slice(7)}`
  else if (d.length > 6) t = `(${d.slice(0, 2)}) ${d.slice(2, 6)}-${d.slice(6)}`
  else if (d.length > 2) t = `(${d.slice(0, 2)}) ${d.slice(2)}`
  else if (d.length > 0) t = `(${d}`
  formCliente.value.whatsapp = t
}

// Traduz a resposta de validação da API em texto simples para a tela
function mensagemErro(err) {
  // O store repassa só o 'detail' da API (lista de erros de validação ou texto)
  const detalhe = err?.response?.data?.detail ?? err
  if (Array.isArray(detalhe) && detalhe.length) {
    return detalhe.map(d => String(d.msg || '').replace(/^Value error, /, '')).join(' · ')
  }
  if (typeof detalhe === 'string') return detalhe
  return 'Não foi possível salvar. Confira os dados e tente de novo.'
}

const formCliente = ref({ nome: '', endereco: '', whatsapp: '', envio_comanda: 'impresso' })
const formCachorro = ref({ nome: '', raca: '', porte: 'medio', observacoes: '', cliente_id: null })

// Busca sem diferenciar maiúsculas nem acentos ("joao" acha "João")
const normalizar = (t) => String(t || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase()

// Ordem alfabética; a busca procura no nome do cliente e no nome dos pets
const clientesFiltrados = computed(() => {
  const ordenados = [...clientesStore.clientes].sort((a, b) =>
    String(a.nome || '').localeCompare(String(b.nome || ''), 'pt-BR')
  )
  const termo = normalizar(busca.value.trim())
  if (!termo) return ordenados
  return ordenados.filter(c =>
    normalizar(c.nome).includes(termo) ||
    (c.cachorros || []).some(d => normalizar(d.nome).includes(termo))
  )
})
const totalPetsFiltrados = computed(() =>
  clientesFiltrados.value.reduce((soma, c) => soma + (c.cachorros?.length || 0), 0)
)

function editarCliente(cliente) {
  editando.value = true
  clienteAtual.value = cliente
  formCliente.value = { ...cliente }
  erroForm.value = ''
  showNovoCliente.value = true
}
function adicionarCachorro(cliente) {
  editandoDog.value = false
  clienteAtual.value = cliente
  formCachorro.value = { nome: '', raca: '', porte: 'medio', observacoes: '', cliente_id: cliente.id }
  erroForm.value = ''
  showNovoCachorro.value = true
}
function editarCachorro(cliente, dog) {
  editandoDog.value = true
  clienteAtual.value = cliente
  dogAtual.value = dog
  formCachorro.value = { ...dog }
  erroForm.value = ''
  showNovoCachorro.value = true
}
function verPacotesCachorro(dog) {
  router.push(`/pacotes?cachorro_id=${dog.id}`)
}
function verDetalhesCliente(cliente) {
  router.push(`/clientes/${cliente.id}`)
}
async function salvarCliente() {
  erroForm.value = ''
  if (formCliente.value.envio_comanda === 'whatsapp' && !(formCliente.value.whatsapp || '').trim()) {
    erroForm.value = 'Para receber a comanda por WhatsApp, informe o número de WhatsApp.'
    return
  }
  try {
    if (editando.value) {
      await clientesStore.atualizarCliente(clienteAtual.value.id, formCliente.value)
    } else {
      await clientesStore.criarCliente(formCliente.value)
    }
    showNovoCliente.value = false
    formCliente.value = { nome: '', endereco: '', whatsapp: '', envio_comanda: 'impresso' }
    editando.value = false
  } catch (err) { erroForm.value = mensagemErro(err) }
}
async function salvarCachorro() {
  erroForm.value = ''
  try {
    if (editandoDog.value) {
      await clientesStore.atualizarCachorro(clienteAtual.value.id, dogAtual.value.id, formCachorro.value)
    } else {
      await clientesStore.adicionarCachorro(clienteAtual.value.id, formCachorro.value)
    }
    showNovoCachorro.value = false
    formCachorro.value = { nome: '', raca: '', porte: 'medio', observacoes: '', cliente_id: null }
    editandoDog.value = false
  } catch (err) { erroForm.value = mensagemErro(err) }
}
async function confirmarExclusao(cliente) {
  if (!confirm(`Excluir o cliente "${cliente.nome}" e todos os seus pets? Esta ação não pode ser desfeita.`)) return
  try {
    await clientesStore.deletarCliente(cliente.id)
    alert('Cliente excluído com sucesso!')
  } catch (err) { alert('Erro ao excluir cliente: ' + (err.response?.data?.detail || err.message || err)) }
}
async function confirmarExclusaoCachorro(clienteId, dog) {
  if (!confirm(`Deseja excluir o pet "${dog.nome}"?`)) return
  try {
    await clientesStore.deletarCachorro(clienteId, dog.id)
    alert('Pet excluído com sucesso!')
  } catch (err) { alert('Erro ao excluir pet: ' + (err.response?.data?.detail || err.message || err)) }
}
onMounted(() => { clientesStore.fetchClientes() })
</script>

<style scoped>
.icone-btn { width: 15px; height: 15px; display: block; }
.btn-danger { display: inline-flex; align-items: center; justify-content: center; }
.form-erro { background: #fdecea; color: #a12622; border-radius: 8px; padding: 8px 12px; margin: 0 0 12px; font-weight: 600; font-size: 0.9rem; }
.clientes-view {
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

.page-header {
  display: flex; justify-content: space-between; align-items: center;
  margin-bottom: 1.2rem;
}
.page-title {
  font-size: 1.6rem; font-weight: 800; color: var(--marrom);
  border-left: 5px solid var(--dourado); padding-left: 0.75rem;
}

/* SEARCH */
.search-card {
  background: var(--white);
  border-radius: var(--radius);
  padding: 1rem 1.2rem;
  box-shadow: 0 2px 8px rgba(59,42,26,0.08);
  margin-bottom: 1.2rem;
}
.search-box { position: relative; }
.search-icone { position: absolute; left: 0.85rem; top: 50%; transform: translateY(-50%); color: var(--text-muted); pointer-events: none; }
.search-limpar {
  position: absolute; right: 0.5rem; top: 50%; transform: translateY(-50%);
  border: none; background: none; cursor: pointer; color: var(--text-muted); display: inline-flex; padding: 0.3rem;
}
.contagem { margin-top: 0.6rem; font-size: 0.85rem; font-weight: 700; color: var(--text-muted); }
.empty-state {
  background: var(--white); border-radius: var(--radius); box-shadow: var(--shadow);
  padding: 2rem; text-align: center; color: var(--text-muted); font-style: italic; margin-bottom: 1rem;
}
.aviso-sem-zap {
  display: inline-flex; align-items: center; gap: 0.3rem;
  background: #fdeaea; color: #b94040; border-radius: 999px;
  padding: 2px 10px; font-size: 0.78rem; font-weight: 800;
}
.search-input {
  width: 100%; padding: 0.7rem 2.4rem;
  border: 2px solid var(--creme-escuro);
  border-radius: 8px; font-size: 0.95rem;
  color: var(--text); background: var(--creme);
  transition: border-color 0.15s;
  box-sizing: border-box;
}
.search-input:focus { border-color: var(--dourado); outline: none; }
.search-input::placeholder { color: var(--text-muted); }

/* LISTA */
.clientes-lista { display: flex; flex-direction: column; gap: 1rem; }

.cliente-card {
  background: var(--white);
  border-radius: var(--radius);
  padding: 1.3rem 1.5rem;
  box-shadow: var(--shadow);
  border-left: 5px solid var(--marrom);
  transition: border-color 0.2s;
}
.cliente-card:hover { border-left-color: var(--dourado); }

.cliente-header {
  display: flex; justify-content: space-between; align-items: flex-start;
  margin-bottom: 0.6rem;
}
.cliente-nome { font-size: 1.1rem; font-weight: 800; color: var(--marrom); margin: 0 0 4px; }
.cliente-nome-link { cursor: pointer; transition: color 0.15s; width: fit-content; }
.cliente-nome-link:hover { color: var(--dourado); text-decoration: underline; }
.cliente-info { display: flex; flex-wrap: wrap; align-items: center; gap: 0.6rem 1rem; color: var(--text-muted); font-size: 0.88rem; font-weight: 600; }
.comanda-badge {
  font-size: 0.75rem; font-weight: 800; padding: 0.2rem 0.55rem; border-radius: 999px;
  background: var(--creme-escuro); color: var(--text-muted);
}
.comanda-badge.whatsapp { background: #dcf3e3; color: #2e7d4f; }
.cliente-actions { display: flex; gap: 0.5rem; flex-shrink: 0; }

/* PETS */
.pets-label { font-size: 0.78rem; font-weight: 800; color: var(--text-muted); text-transform: uppercase; letter-spacing: 0.5px; margin-bottom: 0.5rem; margin-top: 0.8rem; }
.cachorros-lista { border-top: 2px solid var(--creme-escuro); padding-top: 0.8rem; margin-top: 0.8rem; }
.cachorro-item {
  background: var(--creme);
  padding: 0.7rem 1rem;
  border-radius: 8px;
  margin-bottom: 0.5rem;
  border: 1px solid var(--creme-escuro);
}
.dog-header { display: flex; justify-content: space-between; align-items: center; }
.dog-left { display: flex; align-items: center; flex-wrap: wrap; gap: 4px 10px; min-width: 0; flex: 1; }
.dog-nome { font-weight: 800; color: var(--marrom); font-size: 0.95rem; }
.dog-info { font-size: 0.82rem; color: var(--text-muted); }
.dog-actions { display: flex; gap: 0.4rem; }
.dog-obs { font-size: 0.8rem; color: var(--text-muted); font-style: italic; display: block; margin-top: 0.4rem; overflow-wrap: anywhere; white-space: pre-line; }
.no-pets { padding: 0.75rem; color: var(--text-muted); font-size: 0.9rem; font-style: italic; margin-top: 0.6rem; text-align: center; }

/* BOTÕES */
.btn {
  padding: 0.55rem 1rem; border: none; border-radius: 7px;
  font-weight: 700; cursor: pointer; font-size: 0.9rem; transition: all 0.15s;
}
.btn-primario { background: var(--marrom); color: var(--dourado); }
.btn-primario:hover { background: var(--marrom-medio); }
.btn-dourado { background: var(--dourado); color: var(--marrom); }
.btn-dourado:hover { background: #c49838; }
.btn-verde { background: var(--verde-bg); color: var(--verde); border: 1px solid var(--verde); }
.btn-verde:hover { background: var(--verde); color: white; }
.btn-ghost { background: var(--creme-escuro); color: var(--marrom); }
.btn-ghost:hover { background: var(--dourado-claro); }
.btn-danger { background: #fdeaea; color: #b94040; }
.btn-danger:hover { background: #f8c8c8; }
.btn-cancelar { background: var(--creme-escuro); color: var(--marrom); }
.btn-cancelar:hover { background: #e0d5c2; }
.btn-sm { padding: 0.35rem 0.75rem; font-size: 0.8rem; }

/* MODAL */
.modal-wrap {
  position: fixed; inset: 0;
  display: flex; align-items: center; justify-content: center;
  z-index: 1000;
}
.modal-overlay { position: absolute; inset: 0; background: rgba(0,0,0,0.45); }
.modal-content {
  background: var(--white);
  padding: 2rem; border-radius: var(--radius);
  width: 90%; max-width: 480px;
  position: relative; z-index: 1001;
  border-top: 5px solid var(--dourado);
  box-shadow: 0 8px 32px rgba(59,42,26,0.2);
}
.modal-title { font-size: 1.1rem; font-weight: 800; color: var(--marrom); margin-bottom: 1.2rem; }

.form-group { margin-bottom: 1rem; }
.form-group label { display: block; margin-bottom: 0.3rem; font-weight: 700; font-size: 0.9rem; color: var(--marrom); }
.form-group input,
.form-group select,
.form-group textarea {
  width: 100%; padding: 0.6rem 0.75rem;
  border: 2px solid var(--creme-escuro); border-radius: 7px;
  font-size: 0.95rem; color: var(--text); background: var(--creme);
  transition: border-color 0.15s; box-sizing: border-box;
}
.form-group input:focus,
.form-group select:focus,
.form-group textarea:focus { border-color: var(--dourado); outline: none; }
.form-actions { display: flex; gap: 0.75rem; margin-top: 1.5rem; }
.form-actions .btn { flex: 1; }

/* Celular: botões descem para baixo do nome e quebram linha em vez de vazar */
@media (max-width: 700px) {
  .cliente-card { padding-left: 1rem; padding-right: 1rem; }
  .cliente-header { flex-direction: column; gap: 0.7rem; }
  .cliente-actions { flex-wrap: wrap; width: 100%; }
  .cliente-actions .btn { flex: 1 1 auto; min-height: 40px; }
  .cliente-actions .btn-danger { flex: 0 0 auto; }
  .comanda-badge { white-space: nowrap; }
  .dog-header { flex-wrap: wrap; gap: 0.5rem; }
  .dog-actions { flex-wrap: wrap; }
  .dog-actions .btn { min-height: 36px; }
}
</style>
