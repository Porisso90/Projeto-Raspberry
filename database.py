"""Módulo de persistência em SQLite para auditoria de eventos de segurança do cofre."""

from datetime import datetime
import os
import sqlite3

DEFAULT_DB_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "cofre_auditoria.db"
)


def get_db_path(db_path=None):
    """Retorna o caminho do banco de dados configurado ou o padrão."""
    if db_path is not None:
        return db_path
    return os.environ.get("COFRE_DB_PATH", DEFAULT_DB_PATH)


def init_db(db_path=None):
    """Cria a tabela de eventos se ela ainda não existir."""
    path = get_db_path(db_path)
    with sqlite3.connect(path) as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS eventos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                tipo_evento TEXT NOT NULL,
                descricao TEXT NOT NULL
            )
            """
        )
        conn.commit()


def registrar_evento(tipo_evento, descricao, db_path=None):
    """Registra um evento de auditoria no banco de dados SQLite.

    Tipos de evento válidos:
        ARMADO, DESARMADO, VIOLACAO_LDR, VIOLACAO_IR, TENTATIVA_ARMAR_FALHA, PIN_INVALIDO
    """
    path = get_db_path(db_path)
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    with sqlite3.connect(path) as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO eventos (timestamp, tipo_evento, descricao)
            VALUES (?, ?, ?)
            """,
            (timestamp, tipo_evento, descricao),
        )
        conn.commit()
        return cursor.lastrowid


def listar_eventos(limite=15, db_path=None):
    """Retorna os últimos eventos de auditoria ordenados do mais recente para o mais antigo."""
    path = get_db_path(db_path)
    init_db(path)

    with sqlite3.connect(path) as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT id, timestamp, tipo_evento, descricao
            FROM eventos
            ORDER BY id DESC
            LIMIT ?
            """,
            (limite,),
        )
        rows = cursor.fetchall()
        return [
            {
                "id": row["id"],
                "timestamp": row["timestamp"],
                "tipo_evento": row["tipo_evento"],
                "descricao": row["descricao"],
            }
            for row in rows
        ]


def exportar_todos_eventos(db_path=None):
    """Retorna todos os eventos em ordem cronológica para exportação (ex.: CSV)."""
    path = get_db_path(db_path)
    init_db(path)

    with sqlite3.connect(path) as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT id, timestamp, tipo_evento, descricao
            FROM eventos
            ORDER BY id ASC
            """
        )
        rows = cursor.fetchall()
        return [
            {
                "id": row["id"],
                "timestamp": row["timestamp"],
                "tipo_evento": row["tipo_evento"],
                "descricao": row["descricao"],
            }
            for row in rows
        ]
