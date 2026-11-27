"""Aplicação Web IoT - Sistema de Segurança de Cofre Inteligente e Contramedida.

Servidor Flask com monitoramento tático de sensores IR e LDR,
máquina de estados de segurança, desafio de corte de fios e auditoria SQLite.
"""

import csv
import io
from database import exportar_todos_eventos, init_db
from flask import Flask, Response, jsonify, render_template, request
from security_engine import engine

app = Flask(__name__)

# Inicialização do banco de dados e motor de monitoramento
init_db(engine.db_path)
engine.iniciar_monitoramento()


@app.route("/")
def index():
    """Renderiza a interface tática do cofre."""
    return render_template("index.html")


@app.route("/api/status", methods=["GET"])
def api_status():
    """Retorna o estado consolidado da segurança, contramedidas e telemetria."""
    estado = engine.obter_estado_completo()
    return jsonify(estado), 200


@app.route("/api/armar", methods=["POST"])
def api_armar():
    """Arma o sistema de vigilância do cofre."""
    sucesso, mensagem = engine.armar()
    codigo_http = 200 if sucesso else 400
    return jsonify({"sucesso": sucesso, "mensagem": mensagem}), codigo_http


@app.route("/api/desarmar", methods=["POST"])
def api_desarmar():
    """Desarma o sistema com PIN administrativo (padrão 1234)."""
    dados = request.get_json(silent=True) or {}
    pin = dados.get("pin", "")

    sucesso, mensagem = engine.desarmar(pin)
    codigo_http = 200 if sucesso else 401
    return jsonify({"sucesso": sucesso, "mensagem": mensagem}), codigo_http


@app.route("/api/cortar-fio", methods=["POST"])
def api_cortar_fio():
    """Recebe o fio escolhido pelo operador durante o desafio de contramedida."""
    dados = request.get_json(silent=True) or {}
    fio = dados.get("fio", "")

    sucesso, mensagem = engine.resolver_desafio(fio)
    codigo_http = 200 if sucesso else 400
    return jsonify({"sucesso": sucesso, "mensagem": mensagem}), codigo_http


@app.route("/api/reset-simulacao", methods=["POST"])
def api_reset_simulacao():
    """Restaura o sistema para o estado inicial DESARMADO (chamado ao recarregar a página)."""
    sucesso, mensagem = engine.reset_simulacao()
    return jsonify({"sucesso": sucesso, "mensagem": mensagem}), 200


@app.route("/api/exportar-csv", methods=["GET"])
def api_exportar_csv():
    """Gera e retorna o arquivo de auditoria auditoria_cofre.csv para download."""
    eventos = exportar_todos_eventos(db_path=engine.db_path)

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["ID", "Data_Hora", "Evento", "Descricao"])

    for ev in eventos:
        writer.writerow(
            [ev["id"], ev["timestamp"], ev["tipo_evento"], ev["descricao"]]
        )

    csv_conteudo = output.getvalue()
    return Response(
        csv_conteudo,
        mimetype="text/csv",
        headers={
            "Content-Disposition": "attachment; filename=auditoria_cofre.csv",
            "Content-Type": "text/csv; charset=utf-8",
        },
    )


@app.route("/health", methods=["GET"])
def health():
    """Endpoint de verificação de integridade."""
    return jsonify({"status": "healthy"}), 200


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)
