#!/usr/bin/env bash
# ==============================================================================
# Script de Instalação e Configuração Idempotente no Raspberry Pi 2 Model B
# Projeto: Monitoramento Web IoT
# ==============================================================================

set -euo pipefail

# Cores para formatação de saída
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

echo -e "${BLUE}=== Iniciando Configuração do Projeto Web IoT no Raspberry Pi ===${NC}"

# Diretório base e usuário
APP_USER="${SUDO_USER:-$(whoami)}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SERVICE_NAME="projeto-iot.service"
VENV_DIR="${SCRIPT_DIR}/venv"

echo -e "${BLUE}[1/5] Atualizando repositórios e instalando dependências do sistema...${NC}"
sudo apt-get update -y
sudo apt-get install -y python3-full python3-pip python3-venv git i2c-tools

echo -e "${BLUE}[2/5] Configurando ambiente virtual Python...${NC}"
if [ ! -d "${VENV_DIR}" ]; then
    echo -e "${YELLOW}Criando venv em: ${VENV_DIR}${NC}"
    python3 -m venv "${VENV_DIR}"
else
    echo -e "${GREEN}Ambiente virtual já existente em: ${VENV_DIR}${NC}"
fi

echo -e "${BLUE}[3/5] Instalando dependências Python (requirements-pi.txt)...${NC}"
"${VENV_DIR}/bin/pip" install --upgrade pip
if [ -f "${SCRIPT_DIR}/requirements-pi.txt" ]; then
    "${VENV_DIR}/bin/pip" install -r "${SCRIPT_DIR}/requirements-pi.txt"
else
    echo -e "${RED}Arquivo requirements-pi.txt não encontrado!${NC}"
    exit 1
fi

echo -e "${BLUE}[4/5] Configurando unidade systemd (${SERVICE_NAME})...${NC}"
TARGET_SERVICE="/etc/systemd/system/${SERVICE_NAME}"

# Gera/Adapta o arquivo de serviço com o usuário e caminho reais
sudo bash -c "cat <<EOF > ${TARGET_SERVICE}
[Unit]
Description=Sistema de Segurança de Cofre Inteligente IoT
After=network.target

[Service]
Type=simple
User=${APP_USER}
WorkingDirectory=${SCRIPT_DIR}
ExecStart=${VENV_DIR}/bin/python ${SCRIPT_DIR}/app.py
Restart=always
RestartSec=5
Environment=PYTHONUNBUFFERED=1
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
EOF"

echo -e "${BLUE}[5/5] Recarregando systemd e inicializando serviço...${NC}"
sudo systemctl daemon-reload
sudo systemctl enable "${SERVICE_NAME}"
sudo systemctl restart "${SERVICE_NAME}"

echo -e "\n${GREEN}=== Configuração concluída com sucesso! ===${NC}"
echo -e "Status do serviço:"
sudo systemctl status "${SERVICE_NAME}" --no-pager || true

echo -e "\n${YELLOW}Para acompanhar os logs em tempo real:${NC}"
echo -e "  journalctl -u ${SERVICE_NAME} -f"

