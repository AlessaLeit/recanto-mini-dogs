import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.database import Base, get_db
from app.main import app
from app.auth import get_current_user
# Importar modelos explicitamente para garantir registro no Base.metadata
from app.models import Cliente, Cachorro, Pacote, Agendamento, Banho

# Configuração do banco de dados de teste (em memória)
SQLALCHEMY_DATABASE_URL = "sqlite:///:memory:"
engine = create_engine(
    SQLALCHEMY_DATABASE_URL, 
    connect_args={"check_same_thread": False},
    poolclass=StaticPool
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()

def override_get_current_user():
    return {"id": 1, "username": "admin"}

app.dependency_overrides[get_db] = override_get_db
app.dependency_overrides[get_current_user] = override_get_current_user
client = TestClient(app)

@pytest.fixture(scope="function", autouse=True)
def setup_db():
    # Cria as tabelas antes de cada teste no engine de teste
    Base.metadata.create_all(bind=engine)
    yield
    # Remove as tabelas após cada teste
    Base.metadata.drop_all(bind=engine)

# --- FUNCIONALIDADE 1: Gestão de Clientes ---

def test_ct01_cadastro_cliente_valido():
    """CT01: Cadastro de Cliente Válido (Positivo)
    Tentar cadastrar um cliente fornecendo apenas o campo obrigatório nome.
    O cliente deve ser salvo no banco de dados com sucesso e um ID único deve ser gerado.
    """
    # Act
    response = client.post("/api/v1/clientes/", json={"nome": "João Silva"})
    
    # Assert
    assert response.status_code == 201
    data = response.json()
    assert data["nome"] == "João Silva"
    assert "id" in data
    cliente_id = data["id"]
    assert isinstance(cliente_id, int) and cliente_id > 0

    # Assert (Persistence check)
    get_resp = client.get(f"/api/v1/clientes/{cliente_id}")
    assert get_resp.status_code == 200
    assert get_resp.json()["nome"] == "João Silva"


@pytest.mark.parametrize("payload", [
    {"telefone": "11999999999"},          # campo nome ausente
    {"nome": "", "telefone": "11999999999"},  # campo nome vazio
])
def test_ct02_cadastro_cliente_sem_nome(payload):
    """CT02: Cadastro de Cliente sem Nome (Negativo)
    Tentar cadastrar um cliente enviando o campo nome vazio ou nulo.
    O sistema deve retornar um erro de validação (422 Unprocessable Entity)
    informando que o nome é obrigatório.
    """
    # Act
    response = client.post("/api/v1/clientes/", json=payload)
    
    # Assert
    assert response.status_code == 422
    detail = response.json().get("detail", [])
    # Verifica se há alguma mensagem de erro relacionada ao campo 'nome'
    assert any("nome" in str(err).lower() for err in detail), (
        f"Esperava erro de validação para o campo 'nome', mas recebeu: {detail}"
    )

# --- FUNCIONALIDADE 2: Controle de Pacotes ---

def test_ct03_criacao_pacote_com_agendamentos():
    """CT03: Criação de Pacote com Geração de Agendamentos (Positivo)"""
    # Arrange
    cli_resp = client.post("/api/v1/clientes/", json={"nome": "Maria"})
    cli_id = cli_resp.json()["id"]
    dog_resp = client.post("/api/v1/cachorros/", json={"nome": "Rex", "porte": "grande", "cliente_id": cli_id})
    dog_id = dog_resp.json()["id"]
    
    # Act
    pac_resp = client.post("/api/v1/pacotes/", json={
        "cachorro_id": dog_id, 
        "tipo_plano": "semanal", 
        "valor_cobrado": 50.0,
        "dia_da_semana": "terca",
        "valor_banho_base": 12.5
    })
    
    # Assert
    assert pac_resp.status_code == 201
    pac_id = pac_resp.json()["id"]
    ag_resp = client.get(f"/api/v1/agendamentos/?pacote_id={pac_id}")
    assert ag_resp.status_code == 200
    assert len(ag_resp.json()) > 0

def test_ct04_registro_pagamento_pacote():
    """CT04: Registro de Pagamento de Pacote (Positivo)"""
    # Arrange
    cli_id = client.post("/api/v1/clientes/", json={"nome": "Pedro"}).json()["id"]
    dog_id = client.post("/api/v1/cachorros/", json={"nome": "Bob", "porte": "medio", "cliente_id": cli_id}).json()["id"]
    pac_id = client.post("/api/v1/pacotes/", json={
        "cachorro_id": dog_id, 
        "tipo_plano": "mensal", 
        "valor_cobrado": 80.0,
        "dia_da_semana": "quarta",
        "valor_banho_base": 80.0
    }).json()["id"]
    
    # Act
    # Nota: o endpoint recebe os dados no corpo da requisição, não em query params.
    pay_resp = client.patch(f"/api/v1/pacotes/{pac_id}/pagar", json={
        "valor_pago": 80.0,
        "data_pagamento": "2024-05-20",
    })
    
    # Assert
    assert pay_resp.status_code == 200
    check_resp = client.get(f"/api/v1/pacotes/{pac_id}")
    assert check_resp.json()["status_pagamento"] == "pago"

# --- FUNCIONALIDADE 3: Agenda Dinâmica ---

def test_ct05_visualizacao_banhos_dashboard():
    """CT05: Visualização de Banhos no Calendário (Positivo)"""
    # Arrange
    cli_id = client.post("/api/v1/clientes/", json={"nome": "Ana"}).json()["id"]
    dog_id = client.post("/api/v1/cachorros/", json={"nome": "Mel", "porte": "pequeno", "cliente_id": cli_id}).json()["id"]
    pac_id = client.post("/api/v1/pacotes/", json={
        "cachorro_id": dog_id, 
        "tipo_plano": "mensal", 
        "valor_cobrado": 60.0,
        "dia_da_semana": "sexta",
        "valor_banho_base": 60.0
    }).json()["id"]
    
    # Obtém a data real de um dos agendamentos gerados para o teste ser determinístico
    ags = client.get(f"/api/v1/agendamentos/?pacote_id={pac_id}").json()
    assert len(ags) > 0, "Nenhum agendamento foi gerado automaticamente"
    data_agendada = ags[0]["data_banho"]
    
    # Act
    dash_resp = client.get(f"/api/v1/agendamentos/dashboard/{data_agendada}")
    
    # Assert
    assert dash_resp.status_code == 200
    assert any(item["pet_nome"] == "Mel" for item in dash_resp.json())

def test_ct06_edicao_status_presenca():
    """CT06: Edição de Status de Presença (Positivo)"""
    # Arrange
    cli_id = client.post("/api/v1/clientes/", json={"nome": "Bia"}).json()["id"]
    dog_id = client.post("/api/v1/cachorros/", json={"nome": "Luna", "porte": "pequeno", "cliente_id": cli_id}).json()["id"]
    pac_id = client.post("/api/v1/pacotes/", json={
        "cachorro_id": dog_id, 
        "tipo_plano": "mensal", 
        "valor_cobrado": 60.0,
        "dia_da_semana": "sabado",
        "valor_banho_base": 60.0
    }).json()["id"]
    ag_id = client.get(f"/api/v1/agendamentos/?pacote_id={pac_id}").json()[0]["id"]
    
    # Act
    up_resp = client.put(f"/api/v1/agendamentos/{ag_id}", json={"status_presenca": "concluido"})
    
    # Assert
    assert up_resp.status_code == 200
    assert up_resp.json()["status_presenca"] == "concluido"


def _criar_pacote_dois_cachorros(valor_base=50.0, valor_segundo=30.0):
    """
    Cria um pacote com dois cachorros e valores de banho diferentes. Usa o plano
    semanal (4 datas) para que resolver um agendamento não feche o ciclo todo,
    o que bloquearia as edições seguintes do teste.
    """
    cli_id = client.post("/api/v1/clientes/", json={"nome": "Familia Souza"}).json()["id"]
    dog1 = client.post("/api/v1/cachorros/", json={"nome": "Thor", "porte": "medio", "cliente_id": cli_id}).json()["id"]
    dog2 = client.post("/api/v1/cachorros/", json={"nome": "Nina", "porte": "pequeno", "cliente_id": cli_id}).json()["id"]
    pac = client.post("/api/v1/pacotes/", json={
        "cachorro_id": dog1,
        "tipo_plano": "semanal",
        "valor_cobrado": 320.0,
        "dia_da_semana": "quarta",
        "valor_banho_base": valor_base,
        "cachorros_adicionais_ids": [dog2],
        "valores_adicionais": {str(dog2): valor_segundo},
    })
    assert pac.status_code == 201, pac.text
    return pac.json()["id"], dog1, dog2


def test_ct07_presenca_individual_cobra_somente_pet_presente():
    """CT07: Em pacote com 2 pets, marcar só um como concluído cobra apenas o valor dele."""
    # Arrange
    pac_id, dog1, dog2 = _criar_pacote_dois_cachorros(valor_base=50.0, valor_segundo=30.0)
    ag_id = client.get(f"/api/v1/agendamentos/?pacote_id={pac_id}").json()[0]["id"]

    # Act: Thor tomou banho, Nina faltou
    up = client.put(f"/api/v1/agendamentos/{ag_id}", json={
        "presencas": {str(dog1): "concluido", str(dog2): "faltou"}
    })

    # Assert
    assert up.status_code == 200, up.text
    corpo = up.json()
    assert corpo["status_presenca"] == "concluido"  # o dia conta como realizado
    assert corpo["valor_banho_dia"] == 50.0         # só o valor do Thor
    assert corpo["presencas"] == {str(dog1): "concluido", str(dog2): "faltou"}


def test_ct08_presenca_individual_pendente_mantem_dia_pendente():
    """CT08: Enquanto um pet estiver pendente, o dia continua pendente e nada é cobrado por ele."""
    # Arrange
    pac_id, dog1, dog2 = _criar_pacote_dois_cachorros()
    ag_id = client.get(f"/api/v1/agendamentos/?pacote_id={pac_id}").json()[0]["id"]

    # Act
    up = client.put(f"/api/v1/agendamentos/{ag_id}", json={
        "presencas": {str(dog1): "concluido", str(dog2): "pendente"}
    })

    # Assert
    assert up.status_code == 200, up.text
    assert up.json()["status_presenca"] == "pendente"
    assert up.json()["valor_banho_dia"] == 50.0


def test_ct09_ambos_faltaram_zera_valor_do_dia():
    """CT09: Se os dois pets faltarem, o dia fica como faltou e não gera cobrança."""
    # Arrange
    pac_id, dog1, dog2 = _criar_pacote_dois_cachorros()
    ag_id = client.get(f"/api/v1/agendamentos/?pacote_id={pac_id}").json()[0]["id"]

    # Act
    up = client.put(f"/api/v1/agendamentos/{ag_id}", json={
        "presencas": {str(dog1): "faltou", str(dog2): "faltou"}
    })

    # Assert
    assert up.status_code == 200, up.text
    assert up.json()["status_presenca"] == "faltou"
    assert up.json()["valor_banho_dia"] == 0.0


def test_ct10_extras_nao_apagam_presenca_individual():
    """CT10: Salvar itens extras (payload sem presencas) preserva o status por pet."""
    # Arrange
    pac_id, dog1, dog2 = _criar_pacote_dois_cachorros()
    ag_id = client.get(f"/api/v1/agendamentos/?pacote_id={pac_id}").json()[0]["id"]
    client.put(f"/api/v1/agendamentos/{ag_id}", json={
        "presencas": {str(dog1): "concluido", str(dog2): "faltou"}
    })

    # Act
    up = client.put(f"/api/v1/agendamentos/{ag_id}", json={
        "extras": {"info": "Tosa higienica", "valor_extra": 15.0}
    })

    # Assert
    assert up.status_code == 200, up.text
    assert up.json()["presencas"] == {str(dog1): "concluido", str(dog2): "faltou"}
    assert up.json()["valor_banho_dia"] == 50.0


def test_ct11_status_do_dia_aplica_a_todos_os_pets():
    """CT11: Definir o status do dia inteiro (ex.: pela agenda) reaplica a todos os pets."""
    # Arrange
    pac_id, dog1, dog2 = _criar_pacote_dois_cachorros()
    ag_id = client.get(f"/api/v1/agendamentos/?pacote_id={pac_id}").json()[0]["id"]
    client.put(f"/api/v1/agendamentos/{ag_id}", json={
        "presencas": {str(dog1): "concluido", str(dog2): "faltou"}
    })

    # Act
    up = client.put(f"/api/v1/agendamentos/{ag_id}", json={"status_presenca": "concluido"})

    # Assert
    assert up.status_code == 200, up.text
    assert up.json()["presencas"] == {str(dog1): "concluido", str(dog2): "concluido"}
    assert up.json()["valor_banho_dia"] == 80.0


# --- Pacote: período (manhã/tarde) e tratamento dos dados do novo pacote ---

def _novo_cachorro_para_pacote(nome="Rex"):
    c = client.post("/api/v1/clientes/", json={"nome": "Dono Teste"}).json()
    d = client.post(f"/api/v1/clientes/{c['id']}/cachorros", json={"nome": nome, "porte": "medio"})
    if d.status_code not in (200, 201):
        d = client.post("/api/v1/cachorros/", json={"cliente_id": c["id"], "nome": nome, "porte": "medio"})
    return d.json()["id"]


def test_pacote_turno_padrao_manha_e_agendamentos_herdam():
    cid = _novo_cachorro_para_pacote()
    r = client.post("/api/v1/pacotes/", json={
        "cachorro_id": cid, "tipo_plano": "semanal", "dia_da_semana": "terca",
        "valor_banho_base": 80, "valor_cobrado": 320,
    })
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["turno"] == "manha"
    assert body["agendamentos"] and all(a["turno"] == "manha" for a in body["agendamentos"])


def test_pacote_turno_tarde_e_tratamento_de_dados():
    cid = _novo_cachorro_para_pacote("Mel")
    r = client.post("/api/v1/pacotes/", json={
        "cachorro_id": cid, "cachorros_adicionais_ids": [cid, cid],
        "tipo_plano": "quinzenal", "dia_da_semana": "Terça-feira", "turno": "TARDE",
        "valor_banho_base": 70.456, "valor_transporte": None, "valor_cobrado": 140.999,
    })
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["turno"] == "tarde"
    assert body["dia_da_semana"] == "terca"
    assert body["valor_banho_base"] == 70.46
    assert body["valor_cobrado"] == 141.0
    assert body["valor_transporte"] == 0.0
    assert all(a["turno"] == "tarde" for a in body["agendamentos"])


def test_pacote_recusa_valores_invalidos_e_turno_invalido():
    cid = _novo_cachorro_para_pacote("Thor")
    base = {"cachorro_id": cid, "tipo_plano": "mensal", "dia_da_semana": "quarta",
            "valor_banho_base": 50, "valor_cobrado": 50}
    assert client.post("/api/v1/pacotes/", json={**base, "turno": "noite"}).status_code == 422
    assert client.post("/api/v1/pacotes/", json={**base, "valor_transporte": -5}).status_code == 422
    assert client.post("/api/v1/pacotes/", json={**base, "valor_cobrado": 0}).status_code == 422
    assert client.post("/api/v1/pacotes/", json={**base, "valor_banho_base": 99999999}).status_code == 422


def test_pacote_atualizar_turno_move_banhos_pendentes():
    cid = _novo_cachorro_para_pacote("Lua")
    p = client.post("/api/v1/pacotes/", json={
        "cachorro_id": cid, "tipo_plano": "semanal", "dia_da_semana": "sexta",
        "valor_banho_base": 80, "valor_cobrado": 320}).json()
    r = client.put(f"/api/v1/pacotes/{p['id']}", json={"turno": "tarde"})
    assert r.status_code == 200, r.text
    assert r.json()["turno"] == "tarde"
    ags = client.get(f"/api/v1/pacotes/{p['id']}/agendamentos").json()
    assert ags and all(a["turno"] == "tarde" for a in ags)


def test_agendamento_do_pacote_permite_editar_turno_individual():
    cid = _novo_cachorro_para_pacote("Mia")
    p = client.post("/api/v1/pacotes/", json={
        "cachorro_id": cid, "tipo_plano": "semanal", "dia_da_semana": "sexta",
        "valor_banho_base": 80, "valor_cobrado": 320}).json()
    ags = client.get(f"/api/v1/pacotes/{p['id']}/agendamentos").json()
    assert ags and all(a["turno"] == "manha" for a in ags)

    r = client.put(f"/api/v1/agendamentos/{ags[0]['id']}", json={"turno": "tarde"})
    assert r.status_code == 200, r.text
    assert r.json()["turno"] == "tarde"

    depois = client.get(f"/api/v1/pacotes/{p['id']}/agendamentos").json()
    turnos = {a["id"]: a["turno"] for a in depois}
    assert turnos[ags[0]["id"]] == "tarde"
    assert all(t == "manha" for i, t in turnos.items() if i != ags[0]["id"])

    # turno inválido é recusado
    assert client.put(f"/api/v1/agendamentos/{ags[0]['id']}", json={"turno": "noite"}).status_code == 422


def test_fechar_pacote_exige_todos_os_banhos_resolvidos():
    cid = _novo_cachorro_para_pacote("Nina")
    p = client.post("/api/v1/pacotes/", json={
        "cachorro_id": cid, "tipo_plano": "quinzenal", "dia_da_semana": "terca",
        "valor_banho_base": 60, "valor_cobrado": 120}).json()
    ags = client.get(f"/api/v1/pacotes/{p['id']}/agendamentos").json()
    assert len(ags) >= 2

    # Tudo pendente: não fecha
    r = client.patch(f"/api/v1/pacotes/{p['id']}/fechar")
    assert r.status_code == 400 and "pendente" in r.json()["detail"]

    # Fechar junto com o pagamento segue a mesma regra e não grava o pagamento
    r = client.patch(f"/api/v1/pacotes/{p['id']}/pagar", json={
        "valor_pago": 120, "data_pagamento": "2026-12-03", "tipo_pagamento": "pix", "fechar_pacote": True})
    assert r.status_code == 400, r.text
    det = client.get(f"/api/v1/pacotes/{p['id']}").json()
    assert det["fechado"] is False and not det.get("valor_pago")

    # Resolve só um: ainda há pendente
    client.put(f"/api/v1/agendamentos/{ags[0]['id']}", json={"status_presenca": "concluido"})
    assert client.patch(f"/api/v1/pacotes/{p['id']}/fechar").status_code == 400

    # Resolve o último (faltou também vale): fecha automaticamente
    for ag in ags[1:]:
        client.put(f"/api/v1/agendamentos/{ag['id']}", json={"status_presenca": "faltou"})
    assert client.get(f"/api/v1/pacotes/{p['id']}").json()["fechado"] is True


# --- Comandas por WhatsApp: envio automático ligado/desligado + lista "Comandas para Enviar" ---

def _pacote_fechado_whatsapp(nome_pet="Bolt", whatsapp="(47) 98868-6391", envio="whatsapp"):
    """Cria cliente + pet + pacote e resolve todos os banhos (o pacote fecha sozinho)."""
    corpo = {"nome": "Cliente Zap", "envio_comanda": envio}
    if whatsapp:
        corpo["whatsapp"] = whatsapp
    c = client.post("/api/v1/clientes/", json=corpo).json()
    d = client.post("/api/v1/cachorros/", json={"cliente_id": c["id"], "nome": nome_pet, "porte": "medio"}).json()
    p = client.post("/api/v1/pacotes/", json={
        "cachorro_id": d["id"], "tipo_plano": "quinzenal", "dia_da_semana": "terca",
        "valor_banho_base": 60, "valor_cobrado": 120}).json()
    for ag in client.get(f"/api/v1/pacotes/{p['id']}/agendamentos").json():
        client.put(f"/api/v1/agendamentos/{ag['id']}", json={"status_presenca": "concluido"})
    assert client.get(f"/api/v1/pacotes/{p['id']}").json()["fechado"] is True
    return p["id"]


@pytest.fixture
def zap_enviados(monkeypatch):
    """Substitui o envio real: guarda (numero, texto) de cada mensagem enviada."""
    from app.services import whatsapp_service
    enviados = []
    monkeypatch.setattr(whatsapp_service, "enviar_texto", lambda numero, texto: enviados.append((numero, texto)) or {})
    return enviados


def test_whatsapp_configuracao_automatica_comeca_desligada_e_persiste():
    assert client.get("/api/v1/whatsapp/configuracoes").json() == {"comanda_automatica": False}
    assert client.put("/api/v1/whatsapp/configuracoes", json={"comanda_automatica": True}).json() == {"comanda_automatica": True}
    assert client.get("/api/v1/whatsapp/configuracoes").json()["comanda_automatica"] is True
    assert client.put("/api/v1/whatsapp/configuracoes", json={"comanda_automatica": False}).json()["comanda_automatica"] is False
    assert client.put("/api/v1/whatsapp/configuracoes", json={"comanda_automatica": "talvez"}).status_code == 422


def test_whatsapp_automatico_desligado_comanda_fica_na_lista_ate_enviar(zap_enviados):
    pacote_id = _pacote_fechado_whatsapp()
    assert zap_enviados == []  # nada saiu sozinho

    lista = client.get("/api/v1/whatsapp/comandas-pendentes").json()
    assert len(lista) == 1
    item = lista[0]
    assert item["pacote_id"] == pacote_id
    assert item["cliente_nome"] == "Cliente Zap" and item["pet_nome"] == "Bolt"
    assert item["sem_whatsapp"] is False

    r = client.post(f"/api/v1/whatsapp/comandas-pendentes/{item['id']}/enviar")
    assert r.status_code == 200, r.text
    assert len(zap_enviados) == 1 and "Comanda" in zap_enviados[0][1]
    assert client.get("/api/v1/whatsapp/comandas-pendentes").json() == []

    # Não envia duas vezes a mesma comanda
    assert client.post(f"/api/v1/whatsapp/comandas-pendentes/{item['id']}/enviar").status_code == 409
    assert len(zap_enviados) == 1


def test_whatsapp_automatico_ligado_envia_ao_fechar(zap_enviados):
    client.put("/api/v1/whatsapp/configuracoes", json={"comanda_automatica": True})
    _pacote_fechado_whatsapp()
    assert len(zap_enviados) == 1
    assert client.get("/api/v1/whatsapp/comandas-pendentes").json() == []


def test_whatsapp_automatico_com_falha_deixa_na_lista_com_o_motivo(monkeypatch):
    from app.services import whatsapp_service

    def falha(numero, texto):
        raise whatsapp_service.WhatsAppError("WhatsApp desconectado")

    monkeypatch.setattr(whatsapp_service, "enviar_texto", falha)
    client.put("/api/v1/whatsapp/configuracoes", json={"comanda_automatica": True})
    _pacote_fechado_whatsapp()  # fecha normalmente mesmo com o envio falhando

    lista = client.get("/api/v1/whatsapp/comandas-pendentes").json()
    assert len(lista) == 1 and "desconectado" in lista[0]["ultimo_erro"]

    # Reenvio manual depois que o WhatsApp voltou
    enviados = []
    monkeypatch.setattr(whatsapp_service, "enviar_texto", lambda n, t: enviados.append(n) or {})
    assert client.post(f"/api/v1/whatsapp/comandas-pendentes/{lista[0]['id']}/enviar").status_code == 200
    assert len(enviados) == 1
    assert client.get("/api/v1/whatsapp/comandas-pendentes").json() == []


def test_whatsapp_envio_em_lote_um_por_vez_falha_de_um_nao_impede_os_outros(monkeypatch):
    from app.services import whatsapp_service
    for nome in ("Rex", "Mel", "Thor"):
        _pacote_fechado_whatsapp(nome_pet=nome)
    lista = client.get("/api/v1/whatsapp/comandas-pendentes").json()
    assert [i["pet_nome"] for i in lista] == ["Rex", "Mel", "Thor"]  # mais antigas primeiro

    ordem = []

    def enviar(numero, texto):
        pet = next(p for p in ("Rex", "Mel", "Thor") if p in texto)
        ordem.append(pet)
        if pet == "Mel":
            raise whatsapp_service.WhatsAppError("número inválido")
        return {}

    monkeypatch.setattr(whatsapp_service, "enviar_texto", enviar)
    codigos = [client.post(f"/api/v1/whatsapp/comandas-pendentes/{i['id']}/enviar").status_code for i in lista]
    assert codigos == [200, 502, 200]
    assert ordem == ["Rex", "Mel", "Thor"]
    restantes = client.get("/api/v1/whatsapp/comandas-pendentes").json()
    assert [i["pet_nome"] for i in restantes] == ["Mel"] and "inválido" in restantes[0]["ultimo_erro"]


def test_whatsapp_cliente_impresso_nao_entra_na_lista_do_whatsapp(zap_enviados):
    _pacote_fechado_whatsapp(envio="impresso")
    assert client.get("/api/v1/whatsapp/comandas-pendentes").json() == []
    assert len(client.get("/api/v1/comandas-impressao/pendentes").json()) == 1
    assert zap_enviados == []


def test_whatsapp_cliente_sem_numero_aparece_marcado_e_nao_envia(zap_enviados):
    _pacote_fechado_whatsapp(whatsapp=None)
    item = client.get("/api/v1/whatsapp/comandas-pendentes").json()[0]
    assert item["sem_whatsapp"] is True
    r = client.post(f"/api/v1/whatsapp/comandas-pendentes/{item['id']}/enviar")
    assert r.status_code == 400 and "WhatsApp" in r.json()["detail"]
    assert zap_enviados == []


def test_whatsapp_pacote_reaberto_sai_da_lista_e_volta_ao_fechar_sem_duplicar(zap_enviados):
    pacote_id = _pacote_fechado_whatsapp()
    assert len(client.get("/api/v1/whatsapp/comandas-pendentes").json()) == 1
    client.patch(f"/api/v1/pacotes/{pacote_id}/reabrir")
    assert client.get("/api/v1/whatsapp/comandas-pendentes").json() == []
    client.patch(f"/api/v1/pacotes/{pacote_id}/fechar")
    assert len(client.get("/api/v1/whatsapp/comandas-pendentes").json()) == 1


def test_whatsapp_botao_do_pacote_da_baixa_na_lista(zap_enviados):
    pacote_id = _pacote_fechado_whatsapp()
    assert client.post(f"/api/v1/pacotes/{pacote_id}/enviar-comanda").status_code == 200
    assert client.get("/api/v1/whatsapp/comandas-pendentes").json() == []
    assert len(zap_enviados) == 1


def test_erros_do_whatsapp_sao_traduzidos_sem_detalhe_tecnico():
    """O usuário vê só o motivo em português, sem código HTTP nem JSON."""
    import httpx
    from app.services import whatsapp_service

    inexistente_real = httpx.Response(400, json={
        "status": 400, "error": "Bad Request",
        "response": {"message": [{"jid": "5547999999999@s.whatsapp.net", "exists": False, "number": "5547999999999"}]},
    })
    assert str(whatsapp_service._erro_amigavel("enviar", inexistente_real)) == "Número não existe no WhatsApp."

    casos = {
        401: "autorização",
        404: "não está conectado",
        500: "indisponível",
        422: "Tente novamente",
    }
    for codigo, trecho in casos.items():
        msg = str(whatsapp_service._erro_amigavel("enviar a mensagem", httpx.Response(codigo, text='{"x": 1}')))
        assert trecho in msg
        assert str(codigo) not in msg and "{" not in msg


def test_historico_de_comandas_enviadas_busca_por_cliente_ou_pet(zap_enviados):
    enviado = _pacote_fechado_whatsapp(nome_pet="Pipóca")
    _pacote_fechado_whatsapp(nome_pet="Toby")  # fica pendente: não é histórico
    item = next(i for i in client.get("/api/v1/whatsapp/comandas-pendentes").json() if i["pacote_id"] == enviado)
    assert client.post(f"/api/v1/whatsapp/comandas-pendentes/{item['id']}/enviar").status_code == 200

    # Busca pelo pet, sem acento e em maiúsculas
    r = client.get("/api/v1/whatsapp/comandas-enviadas", params={"busca": "PIPOCA"}).json()
    assert [h["pacote_id"] for h in r] == [enviado]
    assert r[0]["pet_nome"] == "Pipóca" and r[0]["enviado_em"]

    # Busca pelo cliente: só a enviada aparece, a pendente não
    r = client.get("/api/v1/whatsapp/comandas-enviadas", params={"busca": "cliente zap"}).json()
    assert [h["pacote_id"] for h in r] == [enviado]

    # Sem termo ou sem resultado: lista vazia
    assert client.get("/api/v1/whatsapp/comandas-enviadas").json() == []
    assert client.get("/api/v1/whatsapp/comandas-enviadas", params={"busca": "zzz"}).json() == []


def test_historico_inclui_envio_feito_pelo_botao_do_pacote(zap_enviados):
    """Cliente de comanda impressa: não entra na fila, mas o envio manual vai para o histórico."""
    pacote_id = _pacote_fechado_whatsapp(nome_pet="Thor", envio="impresso")
    assert client.get("/api/v1/whatsapp/comandas-enviadas", params={"busca": "thor"}).json() == []
    assert client.post(f"/api/v1/pacotes/{pacote_id}/enviar-comanda").status_code == 200
    r = client.get("/api/v1/whatsapp/comandas-enviadas", params={"busca": "thor"}).json()
    assert [h["pacote_id"] for h in r] == [pacote_id]
    assert client.get("/api/v1/whatsapp/comandas-pendentes").json() == []


# --- Sobra de pagamento vira crédito e é descontada no próximo pacote ---

def _cliente_pet_pacote(nome_pet="Bob", valor=120):
    c = client.post("/api/v1/clientes/", json={"nome": "Cliente Crédito"}).json()
    d = client.post("/api/v1/cachorros/", json={"cliente_id": c["id"], "nome": nome_pet, "porte": "medio"}).json()
    p = client.post("/api/v1/pacotes/", json={
        "cachorro_id": d["id"], "tipo_plano": "quinzenal", "dia_da_semana": "terca",
        "valor_banho_base": valor / 2, "valor_cobrado": valor}).json()
    return c, d, p


def _concluir_banhos(pacote_id):
    for ag in client.get(f"/api/v1/pacotes/{pacote_id}/agendamentos").json():
        client.put(f"/api/v1/agendamentos/{ag['id']}", json={"status_presenca": "concluido"})


def _pagar(pacote_id, valor, data="2026-12-05"):
    r = client.patch(f"/api/v1/pacotes/{pacote_id}/pagar", json={"valor_pago": valor, "data_pagamento": data})
    assert r.status_code == 200, r.text
    return r.json()


def _saldo_credito(cliente_id):
    return client.get("/api/v1/creditos/", params={"cliente_id": cliente_id}).json()["saldo"]


def _proximo_pacote(pet_id, depois_de):
    return next(p for p in client.get("/api/v1/pacotes/?incluir_inativos=true").json()
                if p["cachorro_id"] == pet_id and p["id"] > depois_de)


def test_sobra_paga_depois_do_fechamento_e_descontada_no_proximo_pacote():
    """Caso comum: o pacote fecha (o próximo já nasce) e a cliente paga a mais depois."""
    c, d, p1 = _cliente_pet_pacote()
    _concluir_banhos(p1["id"])
    p2 = _proximo_pacote(d["id"], p1["id"])
    assert p2["valor_pago"] == 0

    p1_pago = _pagar(p1["id"], 150)  # custava 120
    assert p1_pago["valor_pago"] == 120 and p1_pago["status_pagamento"] == "pago"

    p2 = client.get(f"/api/v1/pacotes/{p2['id']}").json()
    assert p2["valor_pago"] == 30 and p2["status_pagamento"] == "parcial"
    assert p2["pagamentos"][0]["observacao"].startswith("Crédito da sobra do pacote de")
    assert _saldo_credito(c["id"]) == 0

    # Histórico do pacote de origem mostra que a sobra virou crédito e já foi usada
    p1 = client.get(f"/api/v1/pacotes/{p1['id']}").json()
    assert [(g["valor"], g["saldo"]) for g in p1["creditos_gerados"]] == [(30, 0)]


def test_sobra_sem_proximo_pacote_fica_aberta_e_e_usada_quando_ele_nasce():
    c, d, p1 = _cliente_pet_pacote()
    _pagar(p1["id"], 150)  # paga antes de fechar: ainda não existe próximo pacote

    assert _saldo_credito(c["id"]) == 30
    p1 = client.get(f"/api/v1/pacotes/{p1['id']}").json()
    assert p1["cliente_credito_aberto"] == 30
    assert [(g["valor"], g["saldo"]) for g in p1["creditos_gerados"]] == [(30, 30)]

    _concluir_banhos(p1["id"])  # fecha e cria o próximo
    p2 = _proximo_pacote(d["id"], p1["id"])
    assert p2["valor_pago"] == 30
    assert _saldo_credito(c["id"]) == 0


def test_sobra_maior_que_o_proximo_pacote_quita_e_guarda_o_resto():
    c, d, p1 = _cliente_pet_pacote()
    _concluir_banhos(p1["id"])
    p2 = _proximo_pacote(d["id"], p1["id"])

    _pagar(p1["id"], 120 + p2["valor_cobrado"] + 15)

    p2 = client.get(f"/api/v1/pacotes/{p2['id']}").json()
    assert p2["status_pagamento"] == "pago"
    assert _saldo_credito(c["id"]) == 15
    assert client.get(f"/api/v1/pacotes/{p2['id']}").json()["cliente_credito_aberto"] == 15


def test_sobra_nao_paga_pacote_de_outro_pet_nem_pacote_anterior():
    c, d, p1 = _cliente_pet_pacote(nome_pet="Bob")
    outro = client.post("/api/v1/cachorros/", json={"cliente_id": c["id"], "nome": "Rex", "porte": "pequeno"}).json()
    p_outro = client.post("/api/v1/pacotes/", json={
        "cachorro_id": outro["id"], "tipo_plano": "quinzenal", "dia_da_semana": "quarta",
        "valor_banho_base": 50, "valor_cobrado": 100}).json()

    _concluir_banhos(p1["id"])
    _pagar(p1["id"], 150)

    assert client.get(f"/api/v1/pacotes/{p_outro['id']}").json()["valor_pago"] == 0
    assert client.get(f"/api/v1/pacotes/{_proximo_pacote(d['id'], p1['id'])['id']}").json()["valor_pago"] == 30


def test_falta_nao_e_cobrada_e_sobra_vira_credito_ao_fechar():
    """Regra (b): pagou o pacote inteiro adiantado e o cachorro faltou num banho."""
    c, d, p1 = _cliente_pet_pacote(valor=151)  # 2 banhos de 75,50
    _pagar(p1["id"], 151)
    ags = client.get(f"/api/v1/pacotes/{p1['id']}/agendamentos").json()
    client.put(f"/api/v1/agendamentos/{ags[0]['id']}", json={"status_presenca": "concluido"})
    client.put(f"/api/v1/agendamentos/{ags[1]['id']}", json={"status_presenca": "faltou"})  # fecha sozinho

    p1 = client.get(f"/api/v1/pacotes/{p1['id']}").json()
    assert p1["fechado"] is True
    assert p1["valor_devido"] == 75.5
    assert p1["valor_pago"] == 75.5 and p1["status_pagamento"] == "pago"
    estorno = [pg for pg in p1["pagamentos"] if pg["valor_pago"] < 0]
    assert len(estorno) == 1 and estorno[0]["valor_pago"] == -75.5
    assert estorno[0]["observacao"].startswith("Sobra virou crédito (1 banho(s) com falta")
    assert [g["valor"] for g in p1["creditos_gerados"]] == [75.5]

    # O próximo pacote já nasce com os R$ 75,50 descontados
    p2 = client.get(f"/api/v1/pacotes/{_proximo_pacote(d['id'], p1['id'])['id']}").json()
    assert p2["valor_pago"] == 75.5
    assert _saldo_credito(c["id"]) == 0

    # Fechar de novo (reabrir/fechar) não gera crédito em dobro
    client.patch(f"/api/v1/pacotes/{p1['id']}/reabrir")
    client.patch(f"/api/v1/pacotes/{p1['id']}/fechar")
    p1 = client.get(f"/api/v1/pacotes/{p1['id']}").json()
    assert len([pg for pg in p1["pagamentos"] if pg["valor_pago"] < 0]) == 1


def test_converter_sobra_de_pacote_antigo_em_credito():
    """Pacote resolvido antes da regra, sem passar pelo fechamento: botão manual."""
    c, d, p1 = _cliente_pet_pacote(valor=151)
    ags = client.get(f"/api/v1/pacotes/{p1['id']}/agendamentos").json()
    url = f"/api/v1/pacotes/{p1['id']}/converter-sobra"
    assert client.post(url).status_code == 400  # banhos pendentes

    # Simula o pacote antigo: banhos resolvidos e pago cheio, sem conversão
    client.put(f"/api/v1/agendamentos/{ags[0]['id']}", json={"status_presenca": "concluido"})
    client.patch(f"/api/v1/pacotes/{p1['id']}/reabrir")
    db = TestingSessionLocal()
    try:
        from datetime import date
        from app.models import Agendamento, Pagamento
        db.get(Agendamento, ags[1]["id"]).status_presenca = "faltou"
        db.add(Pagamento(pacote_id=p1["id"], valor_pago=151, data_pagamento=date(2026, 12, 1), tipo_pagamento="pix"))
        db.commit()
    finally:
        db.close()

    r = client.post(url)
    assert r.status_code == 200, r.text
    assert r.json()["valor_pago"] == 75.5
    assert _saldo_credito(c["id"]) == 75.5  # sem próximo pacote ainda: fica aberto
    assert client.post(url).status_code == 400  # não converte duas vezes
    assert client.post("/api/v1/pacotes/999999/converter-sobra").status_code == 404


def test_falta_reduz_o_que_falta_pagar_e_status_fica_pago():
    c, d, p1 = _cliente_pet_pacote(valor=151)
    ags = client.get(f"/api/v1/pacotes/{p1['id']}/agendamentos").json()
    client.put(f"/api/v1/agendamentos/{ags[0]['id']}", json={"status_presenca": "concluido"})
    client.put(f"/api/v1/agendamentos/{ags[1]['id']}", json={"status_presenca": "faltou"})
    p1 = client.get(f"/api/v1/pacotes/{p1['id']}").json()
    assert p1["valor_devido"] == 75.5 and p1["status_pagamento"] != "pago"

    _pagar(p1["id"], 75.5)
    p1 = client.get(f"/api/v1/pacotes/{p1['id']}").json()
    assert p1["status_pagamento"] == "pago"
    assert not [pg for pg in p1["pagamentos"] if pg["valor_pago"] < 0]
    assert _saldo_credito(c["id"]) == 0


def test_desconto_negociado_continua_valendo_com_falta():
    """Pacote de 2 banhos de 80 cobrado por 150: a falta tira o banho (80) e o desconto de 10 continua."""
    c = client.post("/api/v1/clientes/", json={"nome": "Cliente Desconto"}).json()
    d = client.post("/api/v1/cachorros/", json={"cliente_id": c["id"], "nome": "Mel", "porte": "medio"}).json()
    p = client.post("/api/v1/pacotes/", json={
        "cachorro_id": d["id"], "tipo_plano": "quinzenal", "dia_da_semana": "terca",
        "valor_banho_base": 80, "valor_cobrado": 150}).json()
    ags = client.get(f"/api/v1/pacotes/{p['id']}/agendamentos").json()
    client.put(f"/api/v1/agendamentos/{ags[1]['id']}", json={"status_presenca": "faltou"})
    p = client.get(f"/api/v1/pacotes/{p['id']}").json()
    assert p["valor_devido"] == 70
    assert p["ajustes_banhos"]["qtd_faltas"] == 1

    # A comanda mostra o desconto numa linha própria e soma certo
    from app.services import whatsapp_service
    from app.models import Pacote
    client.put(f"/api/v1/agendamentos/{ags[0]['id']}", json={"status_presenca": "concluido"})
    db = TestingSessionLocal()
    try:
        dados = whatsapp_service.montar_dados_comanda(db.get(Pacote, p["id"]))
        texto = whatsapp_service.formatar_comanda_mensagem(db.get(Pacote, p["id"]))
    finally:
        db.close()
    assert dados["total"] == 70 and dados["ajuste"] == -10
    assert "Desconto do pacote: -R$ 10,00" in texto and "Total: R$ 70,00" in texto


# --- Pagamento adiantado (crédito sem pacote) ---

def test_pagamento_adiantado_fica_aberto_e_entra_no_proximo_pacote():
    c = client.post("/api/v1/clientes/", json={"nome": "Cliente Adiantado"}).json()
    d = client.post("/api/v1/cachorros/", json={"cliente_id": c["id"], "nome": "Lola", "porte": "pequeno"}).json()
    assert _saldo_credito(c["id"]) == 0

    r = client.post("/api/v1/creditos/", json={
        "cliente_id": c["id"], "valor": 100, "data_pagamento": "2026-12-01", "tipo_pagamento": "dinheiro"})
    assert r.status_code == 201 and r.json()["saldo"] == 100
    assert _saldo_credito(c["id"]) == 100

    # Pacote novo de R$ 120: usa os R$ 100 e fica faltando R$ 20
    p = client.post("/api/v1/pacotes/", json={
        "cachorro_id": d["id"], "tipo_plano": "quinzenal", "dia_da_semana": "terca",
        "valor_banho_base": 60, "valor_cobrado": 120}).json()
    p = client.get(f"/api/v1/pacotes/{p['id']}").json()
    assert p["valor_pago"] == 100 and p["status_pagamento"] == "parcial"
    pg = p["pagamentos"][0]
    assert pg["tipo_pagamento"] == "dinheiro" and pg["data_pagamento"] == "2026-12-01"
    assert pg["observacao"] == "Crédito adiantado de 01/12/2026"
    assert _saldo_credito(c["id"]) == 0


def test_pagamento_adiantado_maior_que_o_pacote_guarda_o_resto():
    c = client.post("/api/v1/clientes/", json={"nome": "Cliente Adiantado"}).json()
    d = client.post("/api/v1/cachorros/", json={"cliente_id": c["id"], "nome": "Lola", "porte": "pequeno"}).json()
    client.post("/api/v1/creditos/", json={"cliente_id": c["id"], "valor": 200})
    p = client.post("/api/v1/pacotes/", json={
        "cachorro_id": d["id"], "tipo_plano": "quinzenal", "dia_da_semana": "terca",
        "valor_banho_base": 60, "valor_cobrado": 120}).json()
    assert client.get(f"/api/v1/pacotes/{p['id']}").json()["status_pagamento"] == "pago"
    assert _saldo_credito(c["id"]) == 80


def test_pagamento_adiantado_valida_valor_e_cliente():
    c = client.post("/api/v1/clientes/", json={"nome": "Cliente Adiantado"}).json()
    assert client.post("/api/v1/creditos/", json={"cliente_id": c["id"], "valor": 0}).status_code == 422
    assert client.post("/api/v1/creditos/", json={"cliente_id": c["id"], "valor": -5}).status_code == 422
    assert client.post("/api/v1/creditos/", json={"cliente_id": 99999, "valor": 50}).status_code == 404


# ---------------------------------------------------------------------------
# Banho avulso: edição de nome, valor e data
# ---------------------------------------------------------------------------

def test_banho_avulso_permite_corrigir_nome_valor_e_data():
    av = client.post("/api/v1/agendamentos/avulso", json={
        "pet_nome_avulso": "Nina", "cliente_nome_avulso": "Paula",
        "data_banho": "2026-12-04", "valor_avulso": 0}).json()
    r = client.put(f"/api/v1/agendamentos/{av['id']}", json={
        "pet_nome_avulso": "  Nina Maria ", "cliente_nome_avulso": "Paula Souza",
        "valor_avulso": 65.5, "data_banho": "2026-12-05", "turno": "tarde",
        "extras": {"info": "Tosa higiênica"}})
    assert r.status_code == 200, r.text
    lista = client.get("/api/v1/agendamentos/avulsos").json()
    editado = next(a for a in lista if a["id"] == av["id"])
    assert editado["pet_nome_avulso"] == "Nina Maria"
    assert editado["cliente_nome_avulso"] == "Paula Souza"
    assert editado["valor_avulso"] == 65.5
    assert editado["data_banho"] == "2026-12-05"
    assert editado["turno"] == "tarde"
    assert editado["extras"]["info"] == "Tosa higiênica"


def test_banho_avulso_recusa_nome_vazio_e_valor_negativo():
    av = client.post("/api/v1/agendamentos/avulso", json={
        "pet_nome_avulso": "Nina", "cliente_nome_avulso": "Paula",
        "data_banho": "2026-12-04", "valor_avulso": 50}).json()
    assert client.put(f"/api/v1/agendamentos/{av['id']}", json={"pet_nome_avulso": "   "}).status_code == 400
    assert client.put(f"/api/v1/agendamentos/{av['id']}", json={"valor_avulso": -1}).status_code == 422


def test_agendamento_de_pacote_nao_aceita_campos_de_avulso():
    _, _, p = _cliente_pet_pacote()
    ag = client.get(f"/api/v1/pacotes/{p['id']}/agendamentos").json()[0]
    r = client.put(f"/api/v1/agendamentos/{ag['id']}", json={"valor_avulso": 10})
    assert r.status_code == 400


def test_banho_avulso_marca_e_desmarca_aviso_de_pronto():
    av = client.post("/api/v1/agendamentos/avulso", json={
        "pet_nome_avulso": "Nina", "cliente_nome_avulso": "Paula",
        "data_banho": "2026-12-04", "valor_avulso": 50}).json()
    assert av["avisado_em"] is None

    r = client.put(f"/api/v1/agendamentos/{av['id']}", json={"avisado": True})
    assert r.status_code == 200, r.text
    assert r.json()["avisado_em"] is not None
    lista = client.get("/api/v1/agendamentos/avulsos").json()
    assert next(a for a in lista if a["id"] == av["id"])["avisado_em"] is not None

    r = client.put(f"/api/v1/agendamentos/{av['id']}", json={"avisado": False})
    assert r.json()["avisado_em"] is None


def test_whatsapp_cadastrar_numero_na_lista_permite_enviar(zap_enviados):
    """Cliente sem número: a lista traz o cliente_id, o número é salvo no
    cliente e a mesma comanda passa a poder ser enviada."""
    _pacote_fechado_whatsapp(whatsapp=None)
    item = client.get("/api/v1/whatsapp/comandas-pendentes").json()[0]
    assert item["sem_whatsapp"] is True and item["cliente_id"]

    r = client.put(f"/api/v1/clientes/{item['cliente_id']}", json={"whatsapp": "(47) 98877-6655"})
    assert r.status_code == 200, r.text

    item = client.get("/api/v1/whatsapp/comandas-pendentes").json()[0]
    assert item["sem_whatsapp"] is False and item["cliente_whatsapp"]
    r = client.post(f"/api/v1/whatsapp/comandas-pendentes/{item['id']}/enviar")
    assert r.status_code == 200, r.text
    assert len(zap_enviados) == 1
    assert client.get("/api/v1/whatsapp/comandas-pendentes").json() == []


# ---------------------------------------------------------------------------
# Comandas impressas: lista das já impressas e reimpressão
# ---------------------------------------------------------------------------

def test_comanda_impressa_vai_para_impressas_e_pode_ser_reimpressa():
    _pacote_fechado_whatsapp(nome_pet="Bidu", envio="impresso")
    pendentes = client.get("/api/v1/comandas-impressao/pendentes").json()
    assert len(pendentes) == 1 and pendentes[0]["total"] == 120
    assert client.get("/api/v1/comandas-impressao/impressas").json() == []

    r = client.get("/api/v1/comandas-impressao/pdf")
    assert r.status_code == 200 and r.content.startswith(b"%PDF")
    assert client.get("/api/v1/comandas-impressao/pendentes").json() == []

    impressas = client.get("/api/v1/comandas-impressao/impressas").json()
    assert [i["pet_nome"] for i in impressas] == ["Bidu"]
    assert impressas[0]["impresso_em"]

    r = client.post("/api/v1/comandas-impressao/pdf/reimprimir", json={"ids": [impressas[0]["id"]]})
    assert r.status_code == 200 and r.content.startswith(b"%PDF")
    # Reimprimir não devolve nada para a fila
    assert client.get("/api/v1/comandas-impressao/pendentes").json() == []


def test_reimprimir_recusa_lista_vazia_e_id_inexistente():
    assert client.post("/api/v1/comandas-impressao/pdf/reimprimir", json={"ids": []}).status_code == 422
    assert client.post("/api/v1/comandas-impressao/pdf/reimprimir", json={"ids": [9999]}).status_code == 404


def test_pdf_modelo_de_exemplo_e_gerado():
    r = client.get("/api/v1/comandas-impressao/pdf/exemplo")
    assert r.status_code == 200 and r.content.startswith(b"%PDF")


# ---------------------------------------------------------------------------
# Comanda: banho com falta não é cobrado; total = o que foi feito
# ---------------------------------------------------------------------------

def test_comanda_total_soma_so_banhos_feitos_extras_e_transporte():
    from app.services import whatsapp_service
    from app.models import Pacote
    c = client.post("/api/v1/clientes/", json={"nome": "Cliente Falta"}).json()
    d = client.post("/api/v1/cachorros/", json={"cliente_id": c["id"], "nome": "Bolt", "porte": "medio"}).json()
    p = client.post("/api/v1/pacotes/", json={
        "cachorro_id": d["id"], "tipo_plano": "quinzenal", "dia_da_semana": "terca",
        "valor_banho_base": 75.5, "valor_transporte": 10, "valor_cobrado": 161}).json()
    ags = client.get(f"/api/v1/pacotes/{p['id']}/agendamentos").json()
    client.put(f"/api/v1/agendamentos/{ags[0]['id']}", json={
        "status_presenca": "concluido", "extras": {"info": "Tosa hig.", "valor_extra": 1000}})
    client.put(f"/api/v1/agendamentos/{ags[1]['id']}", json={"status_presenca": "faltou"})

    db = TestingSessionLocal()
    try:
        pacote = db.get(Pacote, p["id"])
        dados = whatsapp_service.montar_dados_comanda(pacote)
        texto = whatsapp_service.formatar_comanda_mensagem(pacote)
    finally:
        db.close()

    assert len(dados["banhos"]) == 1
    assert dados["total"] == 75.5 + 1000 + 10  # a falta não entra
    assert "Total: R$ 1.085,50" in texto       # separador de milhar
    assert "Tosa hig." in texto                # ponto do texto não vira vírgula


# ---------------------------------------------------------------------------
# Relatório mensal
# ---------------------------------------------------------------------------

def _relatorio(ano, mes):
    r = client.get("/api/v1/relatorios/mensal", params={"ano": ano, "mes": mes})
    assert r.status_code == 200, r.text
    return r.json()


def test_relatorio_mensal_conta_pacotes_do_mes_avulsos_e_cobrancas():
    # Mês isolado dos outros testes
    c = client.post("/api/v1/clientes/", json={"nome": "Cliente Relatório", "whatsapp": "11999990000"}).json()
    d = client.post("/api/v1/cachorros/", json={"cliente_id": c["id"], "nome": "Duque", "porte": "medio"}).json()
    p = client.post("/api/v1/pacotes/", json={
        "cachorro_id": d["id"], "tipo_plano": "quinzenal", "dia_da_semana": "terca",
        "valor_banho_base": 75.5, "valor_cobrado": 151}).json()
    ags = client.get(f"/api/v1/pacotes/{p['id']}/agendamentos").json()
    for ag, dia in zip(ags, ("2029-03-06", "2029-03-20")):
        assert client.put(f"/api/v1/agendamentos/{ag['id']}/data", params={"data_banho": dia}).status_code == 200
    client.put(f"/api/v1/agendamentos/{ags[0]['id']}", json={
        "status_presenca": "concluido", "extras": {"info": "Hidratação", "valor_extra": 20}})
    client.put(f"/api/v1/agendamentos/{ags[1]['id']}", json={"status_presenca": "faltou"})
    _pagar(p["id"], 50)

    # Avulso com observação: antes derrubava o relatório (erro 500)
    av = client.post("/api/v1/agendamentos/avulso", json={
        "pet_nome_avulso": "Nina", "cliente_nome_avulso": "Paula",
        "data_banho": "2029-03-10", "valor_avulso": 60}).json()
    client.put(f"/api/v1/agendamentos/{av['id']}", json={
        "status_presenca": "concluido", "extras": {"info": "Tosa higiênica", "valor_extra": 0}})
    av2 = client.post("/api/v1/agendamentos/avulso", json={
        "pet_nome_avulso": "Fred", "cliente_nome_avulso": "Ana",
        "data_banho": "2029-03-11", "valor_avulso": 40}).json()
    client.put(f"/api/v1/agendamentos/{av2['id']}", json={"status_presenca": "concluido", "pago_avulso": True})

    rel = _relatorio(2029, 3)
    # Pacote: 151 - 75,50 (falta) + 20 (extra) = 95,50; pagou 50
    assert rel["origem"]["pacotes"] == {"quantidade": 1, "previsto": 95.5, "recebido": 50}
    assert rel["origem"]["avulsos"] == {"quantidade": 2, "previsto": 100, "recebido": 40}
    assert rel["resumo"]["receita_prevista"] == 195.5
    assert rel["resumo"]["receita_recebida"] == 90
    assert rel["resumo"]["receita_pendente"] == 105.5
    assert rel["banhos"]["realizados"] == 3 and rel["banhos"]["faltas"] == 1
    assert rel["banhos"]["realizados_pacote"] == 1 and rel["banhos"]["realizados_avulso"] == 2

    cobr = {(i["tipo"], i["id"]): i for i in rel["detalhes"]["cobrancas_pendentes"]}
    assert cobr[("pacote", p["id"])]["saldo"] == 45.5
    assert cobr[("pacote", p["id"])]["mes"] == "Março/2029"
    assert cobr[("avulso", av["id"])]["saldo"] == 60
    assert ("avulso", av2["id"]) not in cobr  # já pago

    obs = {o["banho_id"]: o for o in rel["detalhes"]["banhos_com_observacoes"]}
    assert obs[av["id"]]["cachorro"]["nome"] == "Nina" and obs[av["id"]]["pacote_id"] is None
    assert obs[ags[0]["id"]]["observacao"] == "Hidratação"

    # Um mês antes, nada disso aparece; o pacote de março não entra em fevereiro
    rel_fev = _relatorio(2029, 2)
    assert ("pacote", p["id"]) not in {(i["tipo"], i["id"]) for i in rel_fev["detalhes"]["cobrancas_pendentes"]}
    # Um mês depois, o saldo de março continua aparecendo para cobrar
    rel_abr = _relatorio(2029, 4)
    assert ("pacote", p["id"]) in {(i["tipo"], i["id"]) for i in rel_abr["detalhes"]["cobrancas_pendentes"]}


def test_caixa_do_mes_conta_dinheiro_que_entrou_sem_duplicar_credito():
    c, d, p1 = _cliente_pet_pacote(valor=120)
    # Paga 150 num pacote de 120: 120 entram no pacote e 30 viram crédito
    client.patch(f"/api/v1/pacotes/{p1['id']}/pagar", json={
        "valor_pago": 150, "data_pagamento": "2029-05-10", "tipo_pagamento": "pix"})
    # Adiantamento em dinheiro
    client.post("/api/v1/creditos/", json={
        "cliente_id": c["id"], "valor": 50, "data_pagamento": "2029-05-12", "tipo_pagamento": "dinheiro"})
    # Fecha o pacote: nasce o próximo e os créditos (30 + 50) são usados nele.
    # Esse uso é o mesmo dinheiro mudando de lugar e não pode entrar de novo.
    _concluir_banhos(p1["id"])
    p2 = client.get(f"/api/v1/pacotes/{_proximo_pacote(d['id'], p1['id'])['id']}").json()
    assert p2["valor_pago"] == 80
    assert {pg["origem"] for pg in p2["pagamentos"]} == {"credito"}

    caixa = _relatorio(2029, 5)["caixa"]
    meus = [l for l in caixa["lancamentos"] if l["cliente"] == "Cliente Crédito" and l["data"].startswith("2029-05")]
    assert sorted((l["tipo"], l["valor"]) for l in meus) == [("credito", 30), ("credito", 50), ("pacote", 120)]
    assert caixa["total"] == 200
    assert caixa["por_origem"] == {"pacotes": 120, "creditos": 80, "avulsos": 0}
    assert {f["forma"]: f["valor"] for f in caixa["por_forma"]} == {"pix": 150, "dinheiro": 50}


def test_caixa_do_mes_conta_avulso_no_dia_em_que_foi_pago():
    from datetime import date
    hoje = date.today()
    av = client.post("/api/v1/agendamentos/avulso", json={
        "pet_nome_avulso": "Caixa", "cliente_nome_avulso": "Teste Caixa",
        "data_banho": "2029-06-03", "valor_avulso": 70}).json()

    antes = _relatorio(hoje.year, hoje.month)["caixa"]["total"]
    r = client.put(f"/api/v1/agendamentos/{av['id']}", json={"pago_avulso": True})
    assert r.status_code == 200
    depois = _relatorio(hoje.year, hoje.month)["caixa"]
    assert round(depois["total"] - antes, 2) == 70
    assert any(l["pet"] == "Caixa" and l["tipo"] == "avulso" and l["data"] == hoje.isoformat()
               for l in depois["lancamentos"])
    # O banho é de junho/2029, mas o dinheiro entrou hoje
    assert not any(l["pet"] == "Caixa" for l in _relatorio(2029, 6)["caixa"]["lancamentos"])

    client.put(f"/api/v1/agendamentos/{av['id']}", json={"pago_avulso": False})
    assert _relatorio(hoje.year, hoje.month)["caixa"]["total"] == antes


def test_banho_avulso_guarda_forma_e_dia_do_pagamento():
    av = client.post("/api/v1/agendamentos/avulso", json={
        "pet_nome_avulso": "Forma", "cliente_nome_avulso": "Teste Forma",
        "data_banho": "2029-07-02", "valor_avulso": 80}).json()
    url = f"/api/v1/agendamentos/{av['id']}"

    r = client.put(url, json={"pago_avulso": True, "forma_pagamento_avulso": "dinheiro", "pago_avulso_em": "2029-07-05"})
    assert r.status_code == 200, r.text
    ag = r.json()
    assert ag["pago_avulso"] is True and ag["forma_pagamento_avulso"] == "dinheiro" and ag["pago_avulso_em"] == "2029-07-05"

    caixa = _relatorio(2029, 7)["caixa"]
    lanc = [l for l in caixa["lancamentos"] if l["pet"] == "Forma"]
    assert lanc == [{"data": "2029-07-05", "tipo": "avulso", "cliente": "Teste Forma", "pet": "Forma",
                     "descricao": "Banho avulso de 02/07/2029", "forma": "dinheiro", "valor": 80, "pacote_id": None}]

    # Corrige a forma sem desmarcar
    ag = client.put(url, json={"forma_pagamento_avulso": "pix"}).json()
    assert ag["forma_pagamento_avulso"] == "pix" and ag["pago_avulso_em"] == "2029-07-05"

    # Forma inválida é recusada
    assert client.put(url, json={"forma_pagamento_avulso": "cheque"}).status_code == 422

    # Desmarcar apaga forma e dia
    ag = client.put(url, json={"pago_avulso": False}).json()
    assert ag["pago_avulso"] is False and ag["forma_pagamento_avulso"] is None and ag["pago_avulso_em"] is None
    assert not [l for l in _relatorio(2029, 7)["caixa"]["lancamentos"] if l["pet"] == "Forma"]


def test_forma_de_pagamento_avulso_nao_vale_para_banho_de_pacote():
    c, d, p = _cliente_pet_pacote()
    ag = client.get(f"/api/v1/pacotes/{p['id']}/agendamentos").json()[0]
    r = client.put(f"/api/v1/agendamentos/{ag['id']}", json={"forma_pagamento_avulso": "pix"})
    assert r.status_code == 400


# --- Busca (precisa buscar o cachorro) ---

def test_busca_do_pacote_aparece_na_agenda_e_passa_para_o_proximo_pacote():
    c, d, p1 = _cliente_pet_pacote()
    assert p1["busca"] is False

    r = client.put(f"/api/v1/pacotes/{p1['id']}", json={"busca": True})
    assert r.status_code == 200 and r.json()["busca"] is True

    ag = client.get(f"/api/v1/pacotes/{p1['id']}/agendamentos").json()[0]
    itens = client.get(f"/api/v1/agendamentos/dashboard/{ag['data_banho']}").json()
    assert next(i for i in itens if i["pacote_id"] == p1["id"])["busca"] is True

    # o pacote seguinte nasce com a mesma busca
    _concluir_banhos(p1["id"])
    assert _proximo_pacote(d["id"], p1["id"])["busca"] is True


def test_pacote_criado_com_busca():
    c = client.post("/api/v1/clientes/", json={"nome": "Cli Busca"}).json()
    d = client.post("/api/v1/cachorros/", json={"cliente_id": c["id"], "nome": "Zeca", "porte": "medio"}).json()
    p = client.post("/api/v1/pacotes/", json={
        "cachorro_id": d["id"], "tipo_plano": "quinzenal", "dia_da_semana": "terca",
        "valor_banho_base": 50, "valor_cobrado": 110, "valor_transporte": 10, "busca": True}).json()
    assert p["busca"] is True


def test_busca_do_banho_avulso():
    r = client.post("/api/v1/agendamentos/avulso", json={
        "pet_nome_avulso": "Duda", "cliente_nome_avulso": "Rita", "data_banho": "2026-12-10",
        "valor_avulso": 60, "busca_avulso": True})
    assert r.status_code == 201 and r.json()["busca_avulso"] is True
    ag_id = r.json()["id"]

    itens = client.get("/api/v1/agendamentos/dashboard/2026-12-10").json()
    assert next(i for i in itens if i["id"] == ag_id)["busca"] is True

    r = client.put(f"/api/v1/agendamentos/{ag_id}", json={"busca_avulso": False})
    assert r.status_code == 200 and r.json()["busca_avulso"] is False


def test_busca_avulso_nao_vale_para_banho_de_pacote():
    c, d, p = _cliente_pet_pacote()
    ag = client.get(f"/api/v1/pacotes/{p['id']}/agendamentos").json()[0]
    r = client.put(f"/api/v1/agendamentos/{ag['id']}", json={"busca_avulso": True})
    assert r.status_code == 400


def test_migracao_liga_busca_nos_pacotes_que_ja_tem_transporte(tmp_path, monkeypatch):
    """Ao criar a coluna, pacotes antigos com transporte ficam com busca; os outros não."""
    from sqlalchemy import text as sql
    import app.database as banco

    eng = create_engine(f"sqlite:///{tmp_path / 'antigo.db'}")
    with eng.begin() as conn:
        conn.execute(sql("CREATE TABLE pacotes (id INTEGER PRIMARY KEY, valor_transporte FLOAT)"))
        conn.execute(sql("INSERT INTO pacotes (id, valor_transporte) VALUES (1, 10), (2, 0)"))
    monkeypatch.setattr(banco, "engine", eng)
    banco.ensure_schema_upgrades()
    banco.ensure_schema_upgrades()  # rodar de novo não muda nada

    with eng.connect() as conn:
        linhas = dict(conn.execute(sql("SELECT id, busca FROM pacotes ORDER BY id")).fetchall())
    assert bool(linhas[1]) is True and bool(linhas[2]) is False
