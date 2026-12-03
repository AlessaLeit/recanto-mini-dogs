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
