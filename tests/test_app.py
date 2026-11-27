"""Testes de integração para as rotas HTTP da API do Cofre Inteligente (app.py)."""

import pytest
from app import app
from security_engine import (
    ESTADO_ARMADO,
    ESTADO_BOMBA_ARMADA,
    ESTADO_DESARMADO,
    ESTADO_DETONADO,
    FIOS_DISPONIVEIS,
    engine,
)
import sensor_driver


@pytest.fixture(autouse=True)
def reset_engine_state():
    """Garante que cada teste comece com o cofre em estado seguro e desarmado."""
    sensor_driver.HARDWARE_DISPONIVEL = False
    sensor_driver.configurar_simulacao(porta_aberta=False, presenca_interna=False)
    engine.reset_simulacao()
    yield
    engine.reset_simulacao()


@pytest.fixture
def client():
    """Fixture que instancia o cliente de testes da aplicação Flask."""
    app.config["TESTING"] = True
    with app.test_client() as client:
        yield client


def test_health_check_endpoint(client):
    """Testa se o endpoint /health retorna HTTP 200 e status healthy."""
    response = client.get("/health")
    assert response.status_code == 200
    assert response.is_json
    assert response.get_json() == {"status": "healthy"}


def test_index_route(client):
    """Testa se a rota raiz / renderiza o painel HTML tático do cofre."""
    response = client.get("/")
    assert response.status_code == 200
    assert "text/html" in response.content_type

    html = response.get_data(as_text=True)
    assert "<!DOCTYPE html>" in html
    assert "Cofre Inteligente" in html
    assert "main-banner" in html
    assert "pin-input" in html
    assert "audit-table-body" in html


def test_api_status_endpoint(client):
    """Testa se /api/status retorna a estrutura completa do estado do cofre com 6 fios."""
    response = client.get("/api/status")
    assert response.status_code == 200
    assert response.is_json

    data = response.get_json()
    assert "estado" in data
    assert "motivo_violacao" in data
    assert "segundos_restantes" in data
    assert "tentativas_restantes" in data
    assert "desafio" in data
    assert "sensores" in data
    assert "eventos" in data

    assert data["estado"] in [
        ESTADO_DESARMADO,
        ESTADO_ARMADO,
        ESTADO_BOMBA_ARMADA,
        ESTADO_DETONADO,
    ]
    assert isinstance(data["sensores"], dict)
    assert "porta_aberta" in data["sensores"]
    assert "presenca_interna" in data["sensores"]


def test_api_armar_sucesso_e_bloqueio(client):
    """Testa endpoint POST /api/armar tanto no cenário de sucesso quanto bloqueio."""
    # Cenário 1: Cofre fechado e seguro -> Deve armar com HTTP 200
    sensor_driver.configurar_simulacao(porta_aberta=False, presenca_interna=False)
    res_ok = client.post("/api/armar")
    assert res_ok.status_code == 200
    assert res_ok.get_json()["sucesso"] is True

    # Desarma para o próximo teste
    engine.desarmar(engine.pin)

    # Cenário 2: Porta aberta -> Deve recusar com HTTP 400
    sensor_driver.configurar_simulacao(porta_aberta=True, presenca_interna=False)
    res_erro = client.post("/api/armar")
    assert res_erro.status_code == 400
    assert res_erro.get_json()["sucesso"] is False
    assert "feche a porta" in res_erro.get_json()["mensagem"].lower()


def test_api_desarmar_pin_invalido_e_valido(client):
    """Testa endpoint POST /api/desarmar com validação de PIN."""
    sensor_driver.configurar_simulacao(porta_aberta=False, presenca_interna=False)
    client.post("/api/armar")

    # PIN inválido -> HTTP 401
    res_invalido = client.post("/api/desarmar", json={"pin": "0000"})
    assert res_invalido.status_code == 401
    assert res_invalido.get_json()["sucesso"] is False

    # PIN correto -> HTTP 200
    res_valido = client.post("/api/desarmar", json={"pin": engine.pin})
    assert res_valido.status_code == 200
    assert res_valido.get_json()["sucesso"] is True


def test_api_cortar_fio_morte_subita_e_acerto(client):
    """Testa morte súbita no endpoint /api/cortar-fio: erro detona imediatamente."""
    # Primeiro armar e disparar violação
    sensor_driver.configurar_simulacao(porta_aberta=False, presenca_interna=False)
    client.post("/api/armar")
    sensor_driver.configurar_simulacao(porta_aberta=True, presenca_interna=False)
    engine._verificar_ciclo()

    assert engine.estado == ESTADO_BOMBA_ARMADA
    assert len(engine.desafio_atual["fios"]) == 6

    correta = engine.desafio_atual["resposta_correta"]
    fio_errado = next(f for f in FIOS_DISPONIVEIS if f != correta)

    # Tentativa com fio errado -> HTTP 400, Morte Súbita imediata
    res_err = client.post("/api/cortar-fio", json={"fio": fio_errado})
    assert res_err.status_code == 400
    assert res_err.get_json()["sucesso"] is False
    assert "detonação imediata" in res_err.get_json()["mensagem"].lower()
    assert engine.estado == ESTADO_DETONADO

    # Reset e reteste com acerto
    engine.reset_simulacao()
    sensor_driver.configurar_simulacao(porta_aberta=False, presenca_interna=False)
    client.post("/api/armar")
    sensor_driver.configurar_simulacao(porta_aberta=True, presenca_interna=False)
    engine._verificar_ciclo()

    nova_correta = engine.desafio_atual["resposta_correta"]
    res_ok = client.post("/api/cortar-fio", json={"fio": nova_correta})
    assert res_ok.status_code == 200
    assert res_ok.get_json()["sucesso"] is True
    assert "neutralizada" in res_ok.get_json()["mensagem"].lower()
    assert engine.estado == ESTADO_DESARMADO


def test_api_reset_simulacao(client):
    """Testa endpoint POST /api/reset-simulacao acionado no recarregamento da página (F5)."""
    engine.estado = ESTADO_DETONADO
    res = client.post("/api/reset-simulacao")
    assert res.status_code == 200
    assert res.get_json()["sucesso"] is True
    assert engine.estado == ESTADO_DESARMADO


def test_api_exportar_csv(client):
    """Testa download do arquivo auditoria_cofre.csv gerado pela API."""
    response = client.get("/api/exportar-csv")
    assert response.status_code == 200
    assert "text/csv" in response.content_type
    assert "auditoria_cofre.csv" in response.headers.get("Content-Disposition", "")

    conteudo = response.get_data(as_text=True)
    assert "ID,Data_Hora,Evento,Descricao" in conteudo
