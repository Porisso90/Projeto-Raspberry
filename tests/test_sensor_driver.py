"""Testes unitários para o módulo sensor_driver.py (Sensores IR e LDR do Cofre)."""

from unittest.mock import MagicMock
import pytest
import sensor_driver


def test_ler_sensores_chaves_e_tipos():
    """Valida o schema e tipos retornados por ler_sensores()."""
    dados = sensor_driver.ler_sensores()
    assert "porta_aberta" in dados
    assert "presenca_interna" in dados
    assert "modo" in dados

    assert isinstance(dados["porta_aberta"], bool)
    assert isinstance(dados["presenca_interna"], bool)
    assert isinstance(dados["modo"], str)
    assert dados["modo"] in ["hardware", "simulacao"]


def test_configurar_simulacao():
    """Valida se a função configurar_simulacao altera o retorno em modo simulação."""
    # Garante que está em simulação
    sensor_driver.HARDWARE_DISPONIVEL = False

    sensor_driver.configurar_simulacao(porta_aberta=True, presenca_interna=False)
    d1 = sensor_driver.ler_sensores()
    assert d1["porta_aberta"] is True
    assert d1["presenca_interna"] is False
    assert d1["modo"] == "simulacao"

    sensor_driver.configurar_simulacao(porta_aberta=False, presenca_interna=True)
    d2 = sensor_driver.ler_sensores()
    assert d2["porta_aberta"] is False
    assert d2["presenca_interna"] is True

    sensor_driver.configurar_simulacao(porta_aberta=False, presenca_interna=False)
    d3 = sensor_driver.ler_sensores()
    assert d3["porta_aberta"] is False
    assert d3["presenca_interna"] is False


def test_hardware_mock_leitura_ativa_e_inativa(monkeypatch):
    """Valida a lógica do hardware GPIO (LDR Active-Low e IR Presença Contínua)."""
    mock_ir = MagicMock()
    mock_ldr = MagicMock()

    monkeypatch.setattr(sensor_driver, "HARDWARE_DISPONIVEL", True)
    monkeypatch.setattr(sensor_driver, "sensor_ir", mock_ir)
    monkeypatch.setattr(sensor_driver, "sensor_ldr", mock_ldr)

    # Caso 1: LDR=0 (luz/porta aberta -> alarme), IR=0 (item no lugar/ligado -> seguro)
    mock_ldr.value = 0
    mock_ir.value = 0
    d1 = sensor_driver.ler_sensores()
    assert d1["porta_aberta"] is True
    assert d1["presenca_interna"] is False
    assert d1["modo"] == "hardware"

    # Caso 2: LDR=1 (escuro/porta fechada -> seguro), IR=1 (item retirado/desligado -> alarme)
    mock_ldr.value = 1
    mock_ir.value = 1
    d2 = sensor_driver.ler_sensores()
    assert d2["porta_aberta"] is False
    assert d2["presenca_interna"] is True
    assert d2["modo"] == "hardware"


def test_hardware_mock_excecao(monkeypatch):
    """Valida fallback se ocorrer exceção ao ler os pinos de hardware."""
    mock_ir = MagicMock()
    mock_ldr = MagicMock()
    type(mock_ldr).value = property(lambda self: (_ for _ in ()).throw(RuntimeError("Erro I/O GPIO")))

    monkeypatch.setattr(sensor_driver, "HARDWARE_DISPONIVEL", True)
    monkeypatch.setattr(sensor_driver, "sensor_ir", mock_ir)
    monkeypatch.setattr(sensor_driver, "sensor_ldr", mock_ldr)
    sensor_driver.configurar_simulacao(porta_aberta=False, presenca_interna=False)

    dados = sensor_driver.ler_sensores()
    assert dados["modo"] == "simulacao"
    assert dados["porta_aberta"] is False
    assert dados["presenca_interna"] is False
