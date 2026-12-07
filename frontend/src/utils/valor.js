// Quanto o pacote custa de fato: o valor cobrado menos os banhos com falta
// (falta não é cobrada) mais os extras. Pacote antigo sem o campo usa o cobrado.
export function valorDevido(pacote) {
  if (!pacote) return 0
  const devido = pacote.valor_devido ?? pacote.valor_cobrado
  return Number(devido) || 0
}

// Quanto ainda falta pagar no pacote (nunca negativo).
export function saldoDoPacote(pacote) {
  if (!pacote) return 0
  return Math.max(0, Math.round((valorDevido(pacote) - (Number(pacote.valor_pago) || 0)) * 100) / 100)
}

// Valor em reais no padrão brasileiro, com separador de milhar: 1762 → "1.762,00".
export function formatarValor(valor) {
  return Number(valor || 0).toLocaleString('pt-BR', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
}
