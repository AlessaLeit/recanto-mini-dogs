// Ícone (nome do componente Icone) de cada status de presença do banho.
const ICONES = { pendente: 'relogio', concluido: 'check', faltou: 'fechar' }

export function iconeStatus(status) {
  return ICONES[status] || 'relogio'
}
