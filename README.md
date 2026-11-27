# 🔒 Cofre Inteligente IoT — Sistema de Segurança com Contramedida Ativa

Sistema completo de segurança para cofre/armário inteligente desenvolvido para **Raspberry Pi 3 Model B** em Python (Flask), utilizando sensores digitais de luminosidade (LDR) e proximidade infravermelha (IR LM393), máquina de estados em tempo real, auditoria em SQLite e um painel web tático interativo com efeitos sonoros sintéticos (Web Audio API).

> **Nota de Segurança:** A sequência de "autodestruição" exibida em caso de violação é **100% simulada no navegador** (nenhum arquivo real é apagado no servidor ou no Raspberry Pi). Recarregar a página (`F5`) restaura imediatamente o sistema ao estado inicial seguro.

---

## 🎯 O que é e Como Funciona

O sistema protege um cofre físico monitorando simultaneamente a abertura da porta (entrada de luz) e a permanência do objeto guardado em seu interior:

1. **`DESARMADO` (Standby):** Monitora os sensores em tempo real sem disparar alertas.
2. **`ARMADO` (Vigilância Ativa):** Só permite armar se a porta estiver fechada (escuro no LDR) e o item estiver posicionado no sensor IR. Uma thread em background verifica os pinos GPIO a cada **200ms**.
3. **`BOMBA_ARMADA` (Contramedida — Morte Súbita):** Caso a porta seja aberta ou o item seja movido/retirado enquanto armado, o sistema inicia uma contagem regressiva de **35 segundos** e gera um desafio técnico aleatório (Redes/CIDR, Bitwise/Hex, Lógica Booleana, `chmod` Octal, SQL ou Binário). O operador tem **apenas 1 chance** para cortar o fio correto entre **6 opções** (`VERMELHO`, `AZUL`, `VERDE`, `AMARELO`, `ROXO`, `LARANJA`).
   - **Acertou o fio:** Contramedida neutralizada e sistema volta para `DESARMADO`.
   - **Errou o fio ou tempo zerou:** Transição imediata para `DETONADO`.
4. **`DETONADO` (Destruição Simulada):** O navegador dispara o áudio de explosão e executa um terminal Linux simulado em duas fases (~20s) — comandos críticos pausados seguidos de enxurrada de logs — encerrando em uma tela de *Kernel Panic*.

---

## 🔌 Hardware e Pinagem (Raspberry Pi 3 Model B)

| Componente | Pino Físico | GPIO (BCM) | Lógica de Leitura |
| :--- | :---: | :---: | :--- |
| **Sensor de Luminosidade (LDR)** | Pino 13 | **GPIO 27** | **Active-Low:** `0` = Luz detectada / Porta aberta (Violação) • `1` = Escuro / Porta fechada (Seguro) |
| **Sensor de Proximidade IR (LM393)** | Pino 11 | **GPIO 17** | **Presença Contínua:** `0` = Sensor ligado / Item no lugar (Seguro) • `1` = Sensor desligado / Item movido ou retirado (Violação) |

*Quando executado em um computador comum (Linux/Ubuntu sem barramentos GPIO), o módulo `sensor_driver.py` ativa automaticamente o **modo simulação** para desenvolvimento e testes.*

---

## ✨ Principais Recursos

- **Motor de Áudio Sintético (Web Audio API):** Sem arquivos MP3 externos. Sintetiza bipe duplo piezoelétrico estilo C4 (`2950 Hz` / `3100 Hz` com filtro *bandpass*) com aceleração exponencial conforme o tempo acaba, batimento cardíaco *sub-bass* (`55 Hz -> 35 Hz`) e explosão com ruído branco e *tinnitus*.
- **6 Modelos Dinâmicos de Desafios Técnicos:** Enigmas gerados dinamicamente a cada violação sem expor a resposta correta ao frontend.
- **Auditoria Persistente em SQLite:** Registra eventos (`ARMADO`, `DESARMADO`, `VIOLACAO_LDR`, `VIOLACAO_IR`, `BOMBA_ARMADA`, `BOMBA_DESARMADA`, `BOMBA_DETONADA`, `BOMBA_DETONADA_FIO_ERRADO`, `SISTEMA_REINICIADO`, `PIN_INVALIDO`, `TENTATIVA_ARMAR_FALHA`) em `cofre_auditoria.db`.
- **Exportação de Relatório:** Download direto do histórico completo em CSV (`/api/exportar-csv`).

---

## 📁 Estrutura do Projeto

```text
projeto-iot/
├── app.py                  # Servidor Flask e endpoints da API REST
├── security_engine.py      # Máquina de estados, thread 200ms e gerador de desafios
├── sensor_driver.py        # Driver GPIO 17 (IR) e GPIO 27 (LDR) com fallback simulado
├── database.py             # Persistência e consultas no SQLite
├── templates/
│   └── index.html          # Painel web tático, sintetizador Web Audio e terminal simulado
├── tests/
│   ├── test_app.py             # Testes de integração das rotas Flask
│   ├── test_security_engine.py # Testes da máquina de estados, desafios e SQLite
│   └── test_sensor_driver.py   # Testes de leitura GPIO mockada e modo simulação
├── requirements-dev.txt    # Dependências de desenvolvimento (Flask, pytest)
├── requirements-pi.txt     # Dependências do Raspberry Pi (Flask, gpiozero, lgpio)
├── projeto-iot.service     # Unit file do systemd para inicialização automática no boot
├── setup.sh                # Script de instalação idempotente no Raspberry Pi
└── test_connection.sh      # Diagnóstico de rede, SSH e API HTTP no Raspberry Pi
```

---

## 🌐 Endpoints da API REST

| Método | Rota | Descrição |
| :---: | :--- | :--- |
| `GET` | `/` | Renderiza o painel web tático (`index.html`). |
| `GET` | `/api/status` | Retorna estado atual, sensores, cronômetro, desafio público e últimos 15 eventos. |
| `POST` | `/api/armar` | Arma o cofre (bloqueia caso a porta esteja aberta ou o item não esteja no sensor IR). |
| `POST` | `/api/desarmar` | Desarma o sistema com PIN administrativo JSON `{"pin": "1234"}` (configurável via `COFRE_PIN`). |
| `POST` | `/api/cortar-fio` | Avalia o fio escolhido `{"fio": "AZUL"}` no modo `BOMBA_ARMADA`. |
| `POST` | `/api/reset-simulacao` | Restaura o estado para `DESARMADO` (chamado automaticamente ao recarregar a página). |
| `GET` | `/api/exportar-csv` | Gera e baixa o arquivo `auditoria_cofre.csv`. |
| `GET` | `/health` | Verificação de saúde do servidor (`{"status": "healthy"}`). |

---

## 🚀 Como Executar

### 1. Localmente (Modo Simulação / Desenvolvimento)

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements-dev.txt

# Rodar testes automatizados
pytest -v

# Iniciar servidor Flask na porta 5000
python app.py
```

Acesse `http://localhost:5000` no navegador.

### 2. No Raspberry Pi (Produção com Hardware)

```bash
chmod +x setup.sh
./setup.sh
```

O script cria o ambiente virtual, instala `requirements-pi.txt` (`Flask`, `gpiozero`, `lgpio`) e configura o serviço `projeto-iot.service` no `systemd` para iniciar automaticamente na porta `5000`.

---

## 🧪 Testes Automatizados

O projeto conta com **26 testes unitários e de integração** cobrindo leitura de sensores (hardware mockado e simulação), persistência SQLite, máquina de estados, regra de morte súbita e rotas HTTP:

```bash
pytest -v
```
