/**
 * API endpoints para integração com WhatsApp (Evolution API).
 */
import api from "./index";

export const whatsappApi = {
  obterQrCode: () => api.get("/whatsapp/qrcode"),
  obterStatus: () => api.get("/whatsapp/status"),
  obterConfiguracoes: () => api.get("/whatsapp/configuracoes"),
  salvarConfiguracoes: (dados) => api.put("/whatsapp/configuracoes", dados),
  listarComandasPendentes: () => api.get("/whatsapp/comandas-pendentes"),
  buscarComandasEnviadas: (busca) =>
    api.get("/whatsapp/comandas-enviadas", { params: { busca } }),
  // O envio fala com o WhatsApp (até 15 s no servidor): timeout maior que o padrão.
  enviarComanda: (id) =>
    api.post(`/whatsapp/comandas-pendentes/${id}/enviar`, null, { timeout: 30000 }),
};

export default whatsappApi;
