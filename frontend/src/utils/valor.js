// Valor em reais no padrão brasileiro, com separador de milhar: 1762 → "1.762,00".
export function formatarValor(valor) {
  return Number(valor || 0).toLocaleString('pt-BR', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
}
