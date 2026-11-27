"""Módulo de abstração e leitura dos sensores do Cofre Inteligente.

Sensores conectados:
- GPIO 17 (Pino 11): Sensor de Proximidade / Obstáculos Infravermelho (IR).
  Lógica de Presença Contínua (LM393):
    - value == 0 -> Sensor ligado / Item no lugar (Seguro -> False para violação)
    - value == 1 -> Sensor desligado / Item movido ou retirado (Violação -> True)

- GPIO 27 (Pino 13): Sensor de Luminosidade (LDR).
  Lógica Active-Low (LM393):
    - value == 0 -> Luz detectada / Porta aberta (True)
    - value == 1 -> Escuro / Porta fechada (False)

Fallback automático para modo_simulacao em ambiente de desenvolvimento (Ubuntu).
"""

HARDWARE_DISPONIVEL = False
sensor_ir = None
sensor_ldr = None

# Variáveis para simulação e testes unitários
_sim_porta_aberta = False
_sim_presenca_interna = False

try:
    from gpiozero import DigitalInputDevice

    sensor_ir = DigitalInputDevice(17)
    sensor_ldr = DigitalInputDevice(27)
    HARDWARE_DISPONIVEL = True
except Exception:
    sensor_ir = None
    sensor_ldr = None
    HARDWARE_DISPONIVEL = False


def configurar_simulacao(porta_aberta=None, presenca_interna=None):
    """Configura o estado dos sensores simulados para testes unitários ou dev."""
    global _sim_porta_aberta, _sim_presenca_interna
    if porta_aberta is not None:
        _sim_porta_aberta = bool(porta_aberta)
    if presenca_interna is not None:
        _sim_presenca_interna = bool(presenca_interna)


def ler_sensores():
    """Realiza a leitura simultânea dos sensores físicos ou simulados.

    Retorna um dicionário no formato:
        {
            "porta_aberta": bool,       # True quando LDR.value == 0 (luz detectada)
            "presenca_interna": bool,   # True quando IR.value == 1 (item movido/retirado)
            "modo": str                 # "hardware" | "simulacao"
        }
    """
    if HARDWARE_DISPONIVEL and sensor_ir is not None and sensor_ldr is not None:
        try:
            # LDR Active-Low: 0 = luz (porta aberta), 1 = escuro (porta fechada)
            # IR Presença Contínua: 0 = item presente/ligado (seguro), 1 = item retirado (violação)
            porta_aberta = bool(sensor_ldr.value == 0)
            presenca_interna = bool(sensor_ir.value == 1)
            return {
                "porta_aberta": porta_aberta,
                "presenca_interna": presenca_interna,
                "modo": "hardware",
            }
        except Exception:
            # Fallback seguro caso ocorra erro no barramento GPIO físico
            pass

    return {
        "porta_aberta": bool(_sim_porta_aberta),
        "presenca_interna": bool(_sim_presenca_interna),
        "modo": "simulacao",
    }
