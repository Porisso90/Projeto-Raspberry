"""Motor de segurança do cofre inteligente com Contramedida de Autodestruição.

Máquina de Estados:
  - DESARMADO: Sistema em repouso / manutenção liberada.
  - ARMADO: Vigilância ativa dos sensores IR e LDR.
  - BOMBA_ARMADA: Contramedida iniciada com contagem regressiva (35s) e desafio técnico de 6 fios.
  - DETONADO: Morte súbita por corte de fio errado ou tempo esgotado (ativa destruição simulada).
"""

import os
import random
import threading
import time
from database import init_db, listar_eventos, registrar_evento
from sensor_driver import ler_sensores

ESTADO_DESARMADO = "DESARMADO"
ESTADO_ARMADO = "ARMADO"
ESTADO_BOMBA_ARMADA = "BOMBA_ARMADA"
ESTADO_DETONADO = "DETONADO"

TEMPO_BOMBA = 35.0
MAX_TENTATIVAS = 1
FIOS_DISPONIVEIS = ["VERMELHO", "AZUL", "VERDE", "AMARELO", "ROXO", "LARANJA"]


class SecurityEngine:
    def __init__(self, db_path=None, pin=None, auto_start=False):
        self.lock = threading.Lock()
        self.db_path = db_path
        self.pin = str(pin or os.environ.get("COFRE_PIN", "1234")).strip()

        self.estado = ESTADO_DESARMADO
        self.motivo_violacao = None
        self.hora_armado = None

        # Dados da contramedida / bomba
        self.inicio_bomba = None
        self.tempo_limite = TEMPO_BOMBA
        self.penalidade_acumulada = 0.0
        self.tentativas_restantes = MAX_TENTATIVAS
        self.desafio_atual = None

        self._thread = None
        self._stop_event = threading.Event()

        init_db(self.db_path)

        if auto_start:
            self.iniciar_monitoramento()

    def iniciar_monitoramento(self):
        """Inicia a thread de monitoramento em segundo plano (200ms) se ainda não estiver ativa."""
        with self.lock:
            if self._thread is not None and self._thread.is_alive():
                return
            self._stop_event.clear()
            self._thread = threading.Thread(
                target=self._loop_monitoramento, daemon=True, name="CofreSecurityThread"
            )
            self._thread.start()

    def parar_monitoramento(self, timeout=2.0):
        """Para a thread de monitoramento."""
        self._stop_event.set()
        if self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=timeout)
            self._thread = None

    def _loop_monitoramento(self):
        """Loop executado pela thread a cada 200ms."""
        while not self._stop_event.is_set():
            self._verificar_ciclo()
            time.sleep(0.2)

    def _verificar_ciclo(self):
        """Verifica violações de sensores ou estouro de temporizador de detonação."""
        with self.lock:
            agora = time.time()

            # Caso 1: Sistema ARMADO -> verifica sensores físicos/simulados
            if self.estado == ESTADO_ARMADO:
                sensores = ler_sensores()
                violado_ldr = sensores.get("porta_aberta")
                violado_ir = sensores.get("presenca_interna")

                if violado_ldr or violado_ir:
                    self.estado = ESTADO_BOMBA_ARMADA
                    self.inicio_bomba = agora
                    self.tempo_limite = TEMPO_BOMBA
                    self.penalidade_acumulada = 0.0
                    self.tentativas_restantes = MAX_TENTATIVAS

                    if violado_ldr:
                        sensor_tipo = "LDR"
                        self.motivo_violacao = "Violação Óptica: Porta Aberta (LDR)"
                        registrar_evento(
                            "VIOLACAO_LDR", self.motivo_violacao, db_path=self.db_path
                        )
                    else:
                        sensor_tipo = "IR"
                        self.motivo_violacao = (
                            "Violação de Proximidade: Item Movido/Retirado (IR)"
                        )
                        registrar_evento(
                            "VIOLACAO_IR", self.motivo_violacao, db_path=self.db_path
                        )

                    self.desafio_atual = self._gerar_desafio(sensor_violado=sensor_tipo)
                    registrar_evento(
                        "BOMBA_ARMADA",
                        f"Contramedida ativada! Protocolo {self.desafio_atual['codigo_protocolo']}",
                        db_path=self.db_path,
                    )
                return

            # Caso 2: Sistema em BOMBA_ARMADA -> verifica se o tempo esgotou
            if self.estado == ESTADO_BOMBA_ARMADA:
                if self.inicio_bomba is not None:
                    tempo_decorrido = (agora - self.inicio_bomba) + self.penalidade_acumulada
                    segundos_restantes = self.tempo_limite - tempo_decorrido
                    if segundos_restantes <= 0:
                        self.estado = ESTADO_DETONADO
                        self.tentativas_restantes = 0
                        self.motivo_violacao = "DETONAÇÃO: Tempo da contramedida esgotado!"
                        registrar_evento(
                            "BOMBA_DETONADA", self.motivo_violacao, db_path=self.db_path
                        )

    def _gerar_desafio(self, sensor_violado=None):
        """Gera um enigma técnico avançado (Redes, Hex/Bitwise, Lógica, Chmod, SQL, Binário)."""
        fios = list(FIOS_DISPONIVEIS)
        # Mapeamento 1-indexado (1 a 6)
        # 1: VERMELHO, 2: AZUL, 3: VERDE, 4: AMARELO, 5: ROXO, 6: LARANJA
        # Mapeamento 0-indexado (0 a 5)
        # 0: VERMELHO, 1: AZUL, 2: VERDE, 3: AMARELO, 4: ROXO, 5: LARANJA

        modelos = []

        # ---------------------------------------------------------------------
        # Modelo 1: Máscara de Sub-rede / CIDR & Bitwise
        # ---------------------------------------------------------------------
        cidr_options = [
            (29, 6),   # 2^(32-29) - 2 = 6
            (28, 14),  # 2^(32-28) - 2 = 14
            (27, 30),  # 2^(32-27) - 2 = 30
            (30, 2),   # 2^(32-30) - 2 = 2
        ]
        cidr, hosts_val = random.choice(cidr_options)
        xor_val = random.choice([2, 3, 5, 7])
        res1 = (hosts_val ^ xor_val) % 6  # 0 a 5
        wire1 = fios[res1]
        modelos.append({
            "resposta": wire1,
            "dica": (
                f"SUBNET OVERRIDE: Dada a rede 192.168.{random.randint(10, 99)}.0/{cidr}, "
                f"calcule o total de hosts válidos (endereços utilizáveis) e aplique `(hosts_validos XOR {xor_val}) % 6`. "
                f"O resultado (0=Vermelho, 1=Azul, 2=Verde, 3=Amarelo, 4=Roxo, 5=Laranja) indica o fio."
            ),
        })

        # ---------------------------------------------------------------------
        # Modelo 2: Operações Bitwise & Hexadecimal
        # ---------------------------------------------------------------------
        target_wire_idx = random.randint(1, 6)  # 1 a 6
        shift = random.choice([1, 2])
        mask = 0x07
        low_noise = random.randint(0, (1 << shift) - 1)
        high_noise = random.choice([1, 2]) << (3 + shift)
        hex_val = high_noise | (target_wire_idx << shift) | low_noise
        # Validando: (hex_val >> shift) & 0x07 == target_wire_idx
        wire2 = fios[target_wire_idx - 1]
        modelos.append({
            "resposta": wire2,
            "dica": (
                f"KERNEL HEX: Converta 0x{hex_val:02X} para binário, aplique shift à direita (`>> {shift}`) "
                f"e faça `AND 0x07`. O valor decimal resultante (1=Vermelho, 2=Azul, 3=Verde, 4=Amarelo, 5=Roxo, 6=Laranja) define o fio."
            ),
        })

        # ---------------------------------------------------------------------
        # Modelo 3: Lógica Booleana & Estado dos Sensores (Tabela Verdade)
        # ---------------------------------------------------------------------
        is_ldr = 1 if sensor_violado == "LDR" else 0
        is_ir = 1 if sensor_violado == "IR" else 0
        # Expressão: ((NOT A AND B) OR (A NAND B))
        # A NAND B == NOT (A AND B)
        bool_expr = ((not is_ldr and is_ir) or not (is_ldr and is_ir))
        K = random.choice([3, 4])
        pos_offset = 2
        neg_offset = 2
        wire_true_idx = K - pos_offset if bool_expr else K + neg_offset
        wire_true_idx = max(1, min(6, wire_true_idx))
        wire3 = fios[wire_true_idx - 1]
        modelos.append({
            "resposta": wire3,
            "dica": (
                f"GATEWAY LÓGICO: Seja A = (Porta LDR violada? 1:0) e B = (Sensor IR violado? 1:0). "
                f"Resolva a expressão `((NOT A AND B) OR (A NAND B))` em conjunto com o dígito verificador `K = {K}`: "
                f"se a expressão for VERDADEIRA, corte o fio na posição `(K - {pos_offset})`; se FALSA, corte `(K + {neg_offset})` "
                f"(1=Vermelho, 2=Azul, 3=Verde, 4=Amarelo, 5=Roxo, 6=Laranja)."
            ),
        })

        # ---------------------------------------------------------------------
        # Modelo 4: Permissões Linux (chmod Octal)
        # ---------------------------------------------------------------------
        perm_list = [
            ("-rwxr-x--x", 7, 5, 1),
            ("-rwxr-xr-x", 7, 5, 5),
            ("-rw-r--r--", 6, 4, 4),
            ("-rwxrwxr-x", 7, 7, 5),
            ("-rwx------", 7, 0, 0),
            ("-rw-rw-r--", 6, 6, 4),
            ("-r-xr-xr-x", 5, 5, 5),
            ("-rwx-w---x", 7, 2, 1),
            ("-rwxr--r--", 7, 4, 4),
            ("-r-x------", 5, 0, 0),
            ("-rw-------", 6, 0, 0),
        ]
        perm_str, u, g, o = random.choice(perm_list)
        soma_octal = u + g + o
        wire4_idx = (soma_octal % 6) + 1  # 1 a 6
        wire4 = fios[wire4_idx - 1]
        modelos.append({
            "resposta": wire4,
            "dica": (
                f"CHMOD TRAP: Um arquivo possui permissão `{perm_str}`. "
                f"Some os dígitos octais de Usuário + Grupo + Outros (`U + G + O`) e calcule `(SOMA % 6) + 1` "
                f"(1=Vermelho, 2=Azul, 3=Verde, 4=Amarelo, 5=Roxo, 6=Laranja)."
            ),
        })

        # ---------------------------------------------------------------------
        # Modelo 5: Precedência de Operadores SQL / Módulo Primo
        # ---------------------------------------------------------------------
        mult_a = random.choice([11, 13, 17, 19, 23])
        mult_b = random.choice([3, 4, 5])
        sub_c = random.choice([7, 8, 9, 11])
        res5 = (mult_a * mult_b - sub_c) % 6
        # Se 0=ROXO, 1=VERMELHO, 2=AZUL, 3=VERDE, 4=AMARELO, 5=LARANJA
        map_sql = {0: "ROXO", 1: "VERMELHO", 2: "AZUL", 3: "VERDE", 4: "AMARELO", 5: "LARANJA"}
        wire5 = map_sql[res5]
        modelos.append({
            "resposta": wire5,
            "dica": (
                f"DEADLOCK QUERY: Calcule `({mult_a} * {mult_b} - {sub_c}) % 6`. "
                f"Se o resultado for 0, corte ROXO; se 1, VERMELHO; se 2, AZUL; se 3, VERDE; se 4, AMARELO; se 5, LARANJA."
            ),
        })

        # ---------------------------------------------------------------------
        # Modelo 6: Conversão Binária & Offset
        # ---------------------------------------------------------------------
        bin_val = random.randint(9, 15)  # 4 bits (e.g. 1001 a 1111)
        bin_str = f"{bin_val:04b}"
        # Escolhe offset de modo que (bin_val - offset) esteja entre 1 e 6
        possible_sub = [s for s in range(4, 14) if 1 <= (bin_val - s) <= 6]
        sub_offset = random.choice(possible_sub)
        wire6_idx = bin_val - sub_offset  # 1 a 6
        wire6 = fios[wire6_idx - 1]
        modelos.append({
            "resposta": wire6,
            "dica": (
                f"REGISTER DUMP: O registrador de 4 bits marca `{bin_str}`. "
                f"Converta para decimal, subtraia `{sub_offset}` e localize o fio correspondente "
                f"(1=Vermelho, 2=Azul, 3=Verde, 4=Amarelo, 5=Roxo, 6=Laranja)."
            ),
        })

        escolhido = random.choice(modelos)
        codigo_protocolo = f"SEC-{random.randint(1000, 9999)}-X"

        return {
            "codigo_protocolo": codigo_protocolo,
            "dica": escolhido["dica"],
            "resposta_correta": escolhido["resposta"],
            "fios": fios,
        }

    def armar(self):
        """Arma o sistema de segurança do cofre."""
        with self.lock:
            if self.estado == ESTADO_ARMADO:
                return True, "Sistema já se encontra armado."

            if self.estado in (ESTADO_BOMBA_ARMADA, ESTADO_DETONADO):
                return False, "Sistema em estado crítico de contramedida. Reinicie o sistema antes de armar."

            sensores = ler_sensores()
            if sensores.get("porta_aberta") or sensores.get("presenca_interna"):
                registrar_evento(
                    "TENTATIVA_ARMAR_FALHA",
                    "Tentativa de armar com porta aberta ou presença interna",
                    db_path=self.db_path,
                )
                return False, "Feche a porta e posicione o item no sensor antes de armar"

            self.estado = ESTADO_ARMADO
            self.motivo_violacao = None
            self.hora_armado = time.time()
            self.desafio_atual = None
            self.inicio_bomba = None
            self.penalidade_acumulada = 0.0
            self.tentativas_restantes = MAX_TENTATIVAS

            registrar_evento(
                "ARMADO", "Sistema armado com vigilância ativa", db_path=self.db_path
            )
            return True, "Sistema armado com sucesso"

    def desarmar(self, pin):
        """Desarme administrativo normal utilizando o PIN do sistema."""
        with self.lock:
            pin_informado = str(pin).strip() if pin is not None else ""

            if pin_informado != self.pin:
                registrar_evento(
                    "PIN_INVALIDO",
                    "Tentativa de desarme com PIN incorreto",
                    db_path=self.db_path,
                )
                return False, "PIN incorreto"

            self.estado = ESTADO_DESARMADO
            self.motivo_violacao = None
            self.hora_armado = None
            self.desafio_atual = None
            self.inicio_bomba = None
            self.penalidade_acumulada = 0.0

            registrar_evento(
                "DESARMADO",
                "Sistema desarmado com PIN administrativo válido",
                db_path=self.db_path,
            )
            return True, "Sistema desarmado com sucesso"

    def resolver_desafio(self, fio_escolhido):
        """Avalia a tentativa de corte de fio para neutralizar a contramedida.

        Regra de Morte Súbita: Apenas 1 tentativa. Se errar, detonação imediata.
        """
        with self.lock:
            if self.estado != ESTADO_BOMBA_ARMADA:
                return False, "Nenhuma contramedida ativa no momento."

            if not self.desafio_atual:
                return False, "Desafio não inicializado."

            fio_upper = str(fio_escolhido).strip().upper()
            correta = self.desafio_atual.get("resposta_correta", "").upper()

            # Caso 1: Acerto -> Desarma imediatamente
            if fio_upper == correta:
                self.estado = ESTADO_DESARMADO
                self.motivo_violacao = None
                self.desafio_atual = None
                self.inicio_bomba = None
                self.penalidade_acumulada = 0.0

                registrar_evento(
                    "BOMBA_DESARMADA",
                    f"Contramedida neutralizada! Fio {fio_upper} cortado corretamente.",
                    db_path=self.db_path,
                )
                return True, "AMEAÇA NEUTRALIZADA! Sistema desarmado com sucesso."

            # Caso 2: Erro -> Morte Súbita: DETONAÇÃO IMEDIATA
            self.tentativas_restantes = 0
            self.estado = ESTADO_DETONADO
            self.motivo_violacao = f"DETONAÇÃO IMEDIATA: Fio incorreto ({fio_upper}) cortado! Desarme falhou."
            registrar_evento(
                "BOMBA_DETONADA_FIO_ERRADO", self.motivo_violacao, db_path=self.db_path
            )
            return False, "FIO ERRADO! DETONAÇÃO IMEDIATA!"

    def reset_simulacao(self):
        """Restaura o sistema para o estado inicial DESARMADO (acionado por F5/reload)."""
        with self.lock:
            self.estado = ESTADO_DESARMADO
            self.motivo_violacao = None
            self.hora_armado = None
            self.inicio_bomba = None
            self.tempo_limite = TEMPO_BOMBA
            self.penalidade_acumulada = 0.0
            self.tentativas_restantes = MAX_TENTATIVAS
            self.desafio_atual = None

            registrar_evento(
                "SISTEMA_REINICIADO",
                "Sistema restaurado ao estado inicial DESARMADO (F5/Reload)",
                db_path=self.db_path,
            )
            return True, "Sistema reiniciado com sucesso."

    def obter_estado_completo(self):
        """Retorna o estado consolidado para consumo pela API e frontend."""
        with self.lock:
            estado_atual = self.estado
            motivo = self.motivo_violacao
            tentativas = self.tentativas_restantes

            segundos_restantes = 0.0
            if estado_atual == ESTADO_BOMBA_ARMADA and self.inicio_bomba is not None:
                tempo_decorrido = (time.time() - self.inicio_bomba) + self.penalidade_acumulada
                segundos_restantes = max(0.0, round(self.tempo_limite - tempo_decorrido, 1))
            elif estado_atual == ESTADO_DETONADO:
                segundos_restantes = 0.0

            desafio_publico = None
            if estado_atual == ESTADO_BOMBA_ARMADA and self.desafio_atual:
                desafio_publico = {
                    "codigo_protocolo": self.desafio_atual["codigo_protocolo"],
                    "dica": self.desafio_atual["dica"],
                    "fios": self.desafio_atual["fios"],
                }

        return {
            "estado": estado_atual,
            "motivo_violacao": motivo,
            "segundos_restantes": segundos_restantes,
            "tentativas_restantes": tentativas,
            "desafio": desafio_publico,
            "sensores": ler_sensores(),
            "eventos": listar_eventos(limite=15, db_path=self.db_path),
        }


# Instância singleton padrão para o servidor Flask
engine = SecurityEngine()
