// A observação do banho indica tosa? Vale "tosa" (e variações como "tosar",
// "tosada", "banho e tosa", "tosa higiênica") e a abreviação "B/T".
// "tosse" não conta.
const TOSA = /(^|[^a-zà-ú])tos(a|as|ar|ado|ada)([^a-zà-ú]|$)/i
const BT = /(^|[^a-z])b\s*\/\s*t([^a-z]|$)/i

export function temTosa(observacao) {
  const texto = String(observacao || '')
  return TOSA.test(texto) || BT.test(texto)
}
