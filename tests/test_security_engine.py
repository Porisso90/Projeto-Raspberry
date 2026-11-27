"""Testes unitários para o SecurityEngine e persistência no SQLite."""

import os
import tempfile
import time
import pytest
from database import exportar_todos_eventos, init_db, listar_eventos, registrar_evento
from security_engine import (
    ESTADO_ARMADO,
    ESTADO_BOMBA_ARMADA,
    ESTADO_DESARMADO,
    ESTADO_DETONADO,
    FIOS_DISPONIVEIS,
    MAX_TENTATIVAS,
    TEMPO_BOMBA,
    SecurityEngine,
)
import sensor_driver


@pytest.fixture
def temp_db():
    """Cria um banco de dados temporário para isolar os testes."""
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    init_db(path)
    yield path
    if os.path.exists(path):
        os.remove(path)


@pytest.fixture
def engine(temp_db):
    """Instancia um SecurityEngine com banco temporário e sem thread automática."""
    sensor_driver.HARDWARE_DISPONIVEL = False
    sensor_driver.configurar_simulacao(porta_aberta=False, presenca_interna=False)
    eng = SecurityEngine(db_path=temp_db, pin="1234", auto_start=False)
    yield eng
    eng.parar_monitoramento()


def test_database_crud(temp_db):
    """Valida registro, listagem e exportação no SQLite."""
    id1 = registrar_evento("ARMADO", "Sistema armado", db_path=temp_db)
    id2 = registrar_evento("DESARMADO", "Sistema desarmado", db_path=temp_db)

    assert id1 > 0
    assert id2 > id1

    eventos = listar_eventos(limite=5, db_path=temp_db)
    assert len(eventos) == 2
    assert eventos[0]["tipo_evento"] == "DESARMADO"
    assert eventos[1]["tipo_evento"] == "ARMADO"

    todos = exportar_todos_eventos(db_path=temp_db)
    assert len(todos) == 2
    assert todos[0]["tipo_evento"] == "ARMADO"
    assert todos[1]["tipo_evento"] == "DESARMADO"


def test_engine_estado_inicial(engine):
    """Valida estado inicial desarmado e 1 tentativa (morte súbita)."""
    assert engine.estado == ESTADO_DESARMADO
    assert engine.motivo_violacao is None

    status = engine.obter_estado_completo()
    assert status["estado"] == ESTADO_DESARMADO
    assert status["segundos_restantes"] == 0.0
    assert status["tentativas_restantes"] == 1
    assert status["desafio"] is None


def test_armar_sucesso(engine):
    """Valida armar com porta fechada e interior livre."""
    sensor_driver.configurar_simulacao(porta_aberta=False, presenca_interna=False)
    sucesso, msg = engine.armar()
    assert sucesso is True
    assert "sucesso" in msg.lower()
    assert engine.estado == ESTADO_ARMADO

    eventos = listar_eventos(db_path=engine.db_path)
    assert eventos[0]["tipo_evento"] == "ARMADO"


def test_bloquear_armar_com_porta_aberta(engine):
    """Valida que não permite armar se a porta estiver aberta."""
    sensor_driver.configurar_simulacao(porta_aberta=True, presenca_interna=False)
    sucesso, msg = engine.armar()
    assert sucesso is False
    assert "feche a porta" in msg.lower()
    assert engine.estado == ESTADO_DESARMADO

    eventos = listar_eventos(db_path=engine.db_path)
    assert eventos[0]["tipo_evento"] == "TENTATIVA_ARMAR_FALHA"


def test_bloquear_armar_com_presenca_interna(engine):
    """Valida que não permite armar se houver presença interna."""
    sensor_driver.configurar_simulacao(porta_aberta=False, presenca_interna=True)
    sucesso, msg = engine.armar()
    assert sucesso is False
    assert engine.estado == ESTADO_DESARMADO

    eventos = listar_eventos(db_path=engine.db_path)
    assert eventos[0]["tipo_evento"] == "TENTATIVA_ARMAR_FALHA"


def test_bloquear_armar_se_em_contramedida(engine):
    """Valida que não permite armar se já estiver em contramedida ou detonado."""
    engine.estado = ESTADO_BOMBA_ARMADA
    sucesso, msg = engine.armar()
    assert sucesso is False
    assert "reinicie o sistema" in msg.lower()

    engine.estado = ESTADO_DETONADO
    sucesso2, _ = engine.armar()
    assert sucesso2 is False


def test_violacao_por_ldr_transiciona_para_bomba_armada(engine):
    """Valida transição ARMADO -> BOMBA_ARMADA com 6 fios e timer de 35s."""
    sensor_driver.configurar_simulacao(porta_aberta=False, presenca_interna=False)
    engine.armar()
    assert engine.estado == ESTADO_ARMADO

    sensor_driver.configurar_simulacao(porta_aberta=True, presenca_interna=False)
    engine._verificar_ciclo()

    assert engine.estado == ESTADO_BOMBA_ARMADA
    assert "LDR" in engine.motivo_violacao
    assert engine.desafio_atual is not None
    assert engine.desafio_atual["resposta_correta"] in FIOS_DISPONIVEIS
    assert len(engine.desafio_atual["fios"]) == 6
    assert engine.tentativas_restantes == 1
    assert engine.tempo_limite == 35.0

    eventos = listar_eventos(db_path=engine.db_path)
    tipos = [e["tipo_evento"] for e in eventos]
    assert "VIOLACAO_LDR" in tipos
    assert "BOMBA_ARMADA" in tipos


def test_violacao_por_ir_transiciona_para_bomba_armada(engine):
    """Valida transição ARMADO -> BOMBA_ARMADA ao detectar objeto/mão."""
    sensor_driver.configurar_simulacao(porta_aberta=False, presenca_interna=False)
    engine.armar()

    sensor_driver.configurar_simulacao(porta_aberta=False, presenca_interna=True)
    engine._verificar_ciclo()

    assert engine.estado == ESTADO_BOMBA_ARMADA
    assert "IR" in engine.motivo_violacao

    eventos = listar_eventos(db_path=engine.db_path)
    tipos = [e["tipo_evento"] for e in eventos]
    assert "VIOLACAO_IR" in tipos
    assert "BOMBA_ARMADA" in tipos


def test_resolver_desafio_acerto(engine):
    """Valida corte do fio correto neutralizando a contramedida."""
    sensor_driver.configurar_simulacao(porta_aberta=False, presenca_interna=False)
    engine.armar()
    sensor_driver.configurar_simulacao(porta_aberta=True, presenca_interna=False)
    engine._verificar_ciclo()

    fio_correto = engine.desafio_atual["resposta_correta"]
    sucesso, msg = engine.resolver_desafio(fio_correto)

    assert sucesso is True
    assert "neutralizada" in msg.lower()
    assert engine.estado == ESTADO_DESARMADO
    assert engine.desafio_atual is None

    eventos = listar_eventos(db_path=engine.db_path)
    assert eventos[0]["tipo_evento"] == "BOMBA_DESARMADA"


def test_resolver_desafio_morte_subita_erro_imediato(engine):
    """Valida morte súbita: primeiro erro de corte causa detonação imediata."""
    sensor_driver.configurar_simulacao(porta_aberta=False, presenca_interna=False)
    engine.armar()
    sensor_driver.configurar_simulacao(porta_aberta=True, presenca_interna=False)
    engine._verificar_ciclo()

    correta = engine.desafio_atual["resposta_correta"]
    fio_errado = next(f for f in FIOS_DISPONIVEIS if f != correta)

    sucesso, msg = engine.resolver_desafio(fio_errado)
    assert sucesso is False
    assert "detonação imediata" in msg.lower()
    assert engine.estado == ESTADO_DETONADO
    assert engine.tentativas_restantes == 0

    eventos = listar_eventos(db_path=engine.db_path)
    assert eventos[0]["tipo_evento"] == "BOMBA_DETONADA_FIO_ERRADO"


def test_estouro_tempo_detonacao(engine):
    """Valida transição para DETONADO quando o tempo limite de 35s expira."""
    sensor_driver.configurar_simulacao(porta_aberta=False, presenca_interna=False)
    engine.armar()
    sensor_driver.configurar_simulacao(porta_aberta=True, presenca_interna=False)
    engine._verificar_ciclo()

    assert engine.estado == ESTADO_BOMBA_ARMADA

    # Força tempo no passado para simular estouro do timer
    engine.inicio_bomba = time.time() - (TEMPO_BOMBA + 5.0)
    engine._verificar_ciclo()

    assert engine.estado == ESTADO_DETONADO
    eventos = listar_eventos(db_path=engine.db_path)
    assert eventos[0]["tipo_evento"] == "BOMBA_DETONADA"


def test_desarme_administrativo_pin(engine):
    """Valida desarme normal com PIN."""
    sensor_driver.configurar_simulacao(porta_aberta=False, presenca_interna=False)
    engine.armar()

    # PIN inválido
    sucesso, msg = engine.desarmar("0000")
    assert sucesso is False
    assert engine.estado == ESTADO_ARMADO

    # PIN válido
    sucesso, msg = engine.desarmar("1234")
    assert sucesso is True
    assert engine.estado == ESTADO_DESARMADO


def test_reset_simulacao(engine):
    """Valida reset da simulação (equivalente a F5 / reload)."""
    engine.estado = ESTADO_DETONADO
    engine.motivo_violacao = "Bomba detonada"
    engine.tentativas_restantes = 0

    sucesso, msg = engine.reset_simulacao()
    assert sucesso is True
    assert engine.estado == ESTADO_DESARMADO
    assert engine.tentativas_restantes == 1
    assert engine.desafio_atual is None

    eventos = listar_eventos(db_path=engine.db_path)
    assert eventos[0]["tipo_evento"] == "SISTEMA_REINICIADO"


def test_obter_estado_completo_sanitizacao_desafio(engine):
    """Valida que obter_estado_completo retorna os 6 fios sem expor resposta_correta."""
    sensor_driver.configurar_simulacao(porta_aberta=False, presenca_interna=False)
    engine.armar()
    sensor_driver.configurar_simulacao(porta_aberta=True, presenca_interna=False)
    engine._verificar_ciclo()

    status = engine.obter_estado_completo()
    assert status["estado"] == ESTADO_BOMBA_ARMADA
    assert status["desafio"] is not None
    assert "codigo_protocolo" in status["desafio"]
    assert "dica" in status["desafio"]
    assert "fios" in status["desafio"]
    assert len(status["desafio"]["fios"]) == 6
    assert set(status["desafio"]["fios"]) == set(FIOS_DISPONIVEIS)
    assert "resposta_correta" not in status["desafio"]
