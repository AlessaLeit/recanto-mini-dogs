// Exibe uma data AAAA-MM-DD como DD/MM/AAAA. new Date('AAAA-MM-DD') é lida como
// UTC e mostraria o dia anterior no Brasil; por isso o horário local explícito.
export function formatarDataBR(iso) {
  if (!iso) return '-'
  return new Date(`${String(iso).slice(0, 10)}T00:00:00`).toLocaleDateString('pt-BR')
}

// Data de hoje (AAAA-MM-DD) no fuso do computador. Não use toISOString() para isso:
// ele converte para UTC e, à noite no Brasil, já devolve o dia seguinte.
export function hojeLocal() {
  const d = new Date()
  const mes = String(d.getMonth() + 1).padStart(2, '0')
  const dia = String(d.getDate()).padStart(2, '0')
  return `${d.getFullYear()}-${mes}-${dia}`
}
