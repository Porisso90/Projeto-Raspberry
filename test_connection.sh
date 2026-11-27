#!/usr/bin/env bash
# ==============================================================================
# Script de Diagnóstico e Verificação de Conexão com Raspberry Pi 2
# Testa resolução mDNS, conectividade ICMP e portas 22 (SSH) e 5000 (Web IoT)
# ==============================================================================

set -uo pipefail

TARGET_HOST="${1:-raspberrypi.local}"
TIMEOUT_SEC=3

GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
BOLD='\033[1m'
NC='\033[0m'

check_port() {
    local host="$1"
    local port="$2"
    if command -v nc >/dev/null 2>&1; then
        nc -z -w "${TIMEOUT_SEC}" "${host}" "${port}" >/dev/null 2>&1
        return $?
    else
        timeout "${TIMEOUT_SEC}" bash -c "</dev/tcp/${host}/${port}" >/dev/null 2>&1
        return $?
    fi
}

echo -e "${BOLD}${BLUE}=== Diagnóstico de Conexão: ${TARGET_HOST} ===${NC}\n"

# 1. Resolução e Ping
echo -n "[1/4] Testando resolução de nome e ping para ${TARGET_HOST}... "
if ping -c 1 -W "${TIMEOUT_SEC}" "${TARGET_HOST}" >/dev/null 2>&1; then
    RESOLVED_IP=$(ping -c 1 -W "${TIMEOUT_SEC}" "${TARGET_HOST}" 2>/dev/null | head -n 1 | awk -F'[()]' '{print $2}')
    echo -e "${GREEN}[OK]${NC} (IP: ${RESOLVED_IP:-desconhecido})"
else
    echo -e "${RED}[FALHA]${NC}"
    echo -e "${YELLOW}Aviso: Não foi possível resolver ou pingar ${TARGET_HOST}.${NC}"
    
    # Tentativa de auxílio para descobrir o IP na sub-rede local
    LOCAL_IP=$(hostname -I 2>/dev/null | awk '{print $1}')
    if [ -n "${LOCAL_IP}" ]; then
        SUBNET=$(echo "${LOCAL_IP}" | cut -d'.' -f1-3).0/24
        echo -e "${BLUE}Dica de varredura na rede local (${SUBNET}):${NC}"
        echo -e "  sudo apt install nmap -y"
        echo -e "  nmap -sn ${SUBNET} | grep -B 2 -i 'Raspberry'\n"
    fi
fi

# 2. Teste da Porta 22 (SSH)
echo -n "[2/4] Verificando porta 22 (SSH)... "
if check_port "${TARGET_HOST}" 22; then
    echo -e "${GREEN}[ABERTA]${NC} - Serviço SSH pronto para conexão."
else
    echo -e "${RED}[FECHADA/INACESSÍVEL]${NC} - Verifique se o SSH foi ativado no MicroSD."
fi

# 3. Teste da Porta 5000 (Servidor Web IoT)
echo -n "[3/4] Verificando porta 5000 (Aplicação Web)... "
if check_port "${TARGET_HOST}" 5000; then
    echo -e "${GREEN}[ABERTA]${NC} - Servidor Web Flask ativo."
else
    echo -e "${YELLOW}[FECHADA/INACESSÍVEL]${NC} - O serviço pode não ter sido iniciado ainda."
fi

# 4. Teste de Endpoint HTTP /health
echo -n "[4/4] Consultando endpoint HTTP (http://${TARGET_HOST}:5000/health)... "
if command -v curl >/dev/null 2>&1; then
    HTTP_RESP=$(curl -s -m "${TIMEOUT_SEC}" -o /tmp/health_test.json -w "%{http_code}" "http://${TARGET_HOST}:5000/health" 2>/dev/null || true)
    if [ "${HTTP_RESP}" = "200" ]; then
        HEALTH_CONTENT=$(cat /tmp/health_test.json 2>/dev/null || echo "")
        echo -e "${GREEN}[HTTP 200 OK]${NC} Resposta: ${HEALTH_CONTENT}"
    elif [ -z "${HTTP_RESP}" ] || [ "${HTTP_RESP}" = "000" ]; then
        echo -e "${RED}[INACESSÍVEL]${NC} Sem resposta HTTP."
    else
        echo -e "${RED}[HTTP ${HTTP_RESP}]${NC} Não respondeu com 200 OK."
    fi
    rm -f /tmp/health_test.json
else
    echo -e "${YELLOW}[PULADO]${NC} (curl não disponível localmente)"
fi

echo -e "\n${BOLD}${BLUE}=== Resumo do Diagnóstico ===${NC}"
echo -e "Para conectar via SSH:"
echo -e "  ssh aluno@${TARGET_HOST}"
echo -e "Para acessar o painel no navegador:"
echo -e "  http://${TARGET_HOST}:5000"
echo -e "===========================================\n"
