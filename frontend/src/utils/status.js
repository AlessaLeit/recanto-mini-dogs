// Ícone (nome do componente Icone) de cada status de presença do banho.
const ICONES = { pendente: 'relogio', concluido: 'check', faltou: 'fechar' }

export function iconeStatus(status) {
  return ICONES[status] || 'relogio'
}

// Nome do status de presença do banho, com acentuação correta.
const ROTULOS = { pendente: 'Pendente', concluido: 'Concluído', faltou: 'Faltou' }

export function rotuloStatus(status) {
  return ROTULOS[status] || status || ''
}
