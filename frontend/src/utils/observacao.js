// A observação do banho indica tosa? Vale "tosa", "tosar", "banho e tosa" e as
// abreviações "B/T" e "BT". Não contam: "tosa higiênica" (nem "tosa hig."),
// "tosada" e "tosse".
const TOSA = /(^|[^a-zà-ú])tos(a|as|ar)(?![a-zà-ú])(?!\s*hig)/i
const BT = /(^|[^a-z0-9])b(\s*\/\s*)?t(?![a-z0-9])/i

export function temTosa(observacao) {
  const texto = String(observacao || '')
  return TOSA.test(texto) || BT.test(texto)
}
