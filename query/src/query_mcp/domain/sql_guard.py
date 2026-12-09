"""Regla pura: ¿esta consulta es una sola instrucción de lectura?

Es la primera barrera, para dar al LLM un error claro. No es la única: la infraestructura corre
cada consulta en una transacción READ ONLY con statement_timeout, y el rol `query_reader` solo
tiene SELECT sobre las tablas del catálogo.
"""

from __future__ import annotations

import re

from .errors import UnsafeQueryError

MAX_SQL_LENGTH = 8_000

# Palabras que no deben aparecer fuera de literales en una consulta de lectura.
_FORBIDDEN = (
    "insert", "update", "delete", "merge", "upsert", "drop", "alter", "create", "truncate",
    "grant", "revoke", "copy", "call", "do", "execute", "prepare", "deallocate", "vacuum",
    "analyze", "cluster", "reindex", "refresh", "comment", "lock", "listen", "notify",
    "unlisten", "set", "reset", "discard", "begin", "commit", "rollback", "savepoint",
    "into", "load", "security", "checkpoint",
)
# Funciones que leen archivos, duermen el servidor o tocan otras sesiones.
_FORBIDDEN_FUNCTIONS = (
    "pg_sleep", "pg_read_file", "pg_read_binary_file", "pg_ls_dir", "pg_stat_file",
    "lo_import", "lo_export", "lo_get", "dblink", "pg_terminate_backend",
    "pg_cancel_backend", "pg_reload_conf", "set_config", "current_setting",
    "pg_advisory_lock", "txid_current", "nextval", "setval",
)

_KEYWORD_RE = re.compile(r"\b(" + "|".join(_FORBIDDEN) + r")\b", re.IGNORECASE)
_FUNCTION_RE = re.compile(r"\b(" + "|".join(_FORBIDDEN_FUNCTIONS) + r")\s*\(", re.IGNORECASE)
# Catálogos del sistema y funciones que revelan el servidor, la sesión o los permisos: el
# agente solo necesita las tablas y vistas de datos del catálogo curado.
_SYSTEM_RE = re.compile(
    r"\b(pg_catalog|information_schema|pg_[a-z_]+)\b"
    r"|\b(version|current_user|session_user|current_role|current_database|current_schema|"
    r"inet_(?:server|client)_(?:addr|port)|has_\w+_privilege|to_reg\w+|\w+_to_xml\w*|xmlparse|lo_\w+)\s*\("
    r"|\b(current_user|session_user|current_role)\b"
    r"|::\s*reg\w+",
    re.IGNORECASE,
)
_FIRST_WORD_RE = re.compile(r"^\s*\(*\s*(select|with|values|table)\b", re.IGNORECASE)


def _strip_comments_and_literals(sql: str) -> str:
    """Quita comentarios y reemplaza literales por marcadores, para no confundir 'delete' en un texto."""
    out: list[str] = []
    i, n = 0, len(sql)
    while i < n:
        ch = sql[i]
        nxt = sql[i + 1] if i + 1 < n else ""
        if ch == "-" and nxt == "-":
            end = sql.find("\n", i)
            i = n if end == -1 else end
            out.append(" ")
        elif ch == "/" and nxt == "*":
            end = sql.find("*/", i + 2)
            if end == -1:
                raise UnsafeQueryError("Comentario /* sin cerrar.")
            i = end + 2
            out.append(" ")
        elif ch == "'":
            j = i + 1
            while True:
                j = sql.find("'", j)
                if j == -1:
                    raise UnsafeQueryError("Literal de texto sin cerrar.")
                if j + 1 < n and sql[j + 1] == "'":  # comilla escapada ''
                    j += 2
                    continue
                break
            i = j + 1
            out.append("''")
        elif ch == '"':
            end = sql.find('"', i + 1)
            if end == -1:
                raise UnsafeQueryError("Identificador entre comillas sin cerrar.")
            out.append('"x"')
            i = end + 1
        elif ch == "$":
            # Literales $tag$...$tag$: no se aceptan, abren la puerta a cuerpos de funciones.
            m = re.match(r"\$[A-Za-z_]*\$", sql[i:])
            if m:
                raise UnsafeQueryError("Los literales con $$ no están permitidos.")
            out.append(ch)
            i += 1
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def ensure_read_only(sql: str) -> str:
    """Valida y devuelve la consulta limpia (sin `;` final). Lanza UnsafeQueryError si no sirve."""
    if not sql or not sql.strip():
        raise UnsafeQueryError("La consulta está vacía.")
    if len(sql) > MAX_SQL_LENGTH:
        raise UnsafeQueryError(f"La consulta supera {MAX_SQL_LENGTH} caracteres.")

    cleaned = sql.strip()
    while cleaned.endswith(";"):
        cleaned = cleaned[:-1].rstrip()

    skeleton = _strip_comments_and_literals(cleaned)
    if ";" in skeleton:
        raise UnsafeQueryError("Solo se permite una instrucción por consulta.")
    if not _FIRST_WORD_RE.match(skeleton):
        raise UnsafeQueryError("Solo se permiten consultas de lectura (SELECT o WITH ... SELECT).")
    if m := _KEYWORD_RE.search(skeleton):
        raise UnsafeQueryError(f"Palabra no permitida en una consulta de lectura: {m.group(1).upper()}.")
    if m := _FUNCTION_RE.search(skeleton):
        raise UnsafeQueryError(f"Función no permitida: {m.group(1)}().")
    if re.search(r"\bfor\s+(update|share|no\s+key|key)\b", skeleton, re.IGNORECASE):
        raise UnsafeQueryError("FOR UPDATE / FOR SHARE no están permitidos.")
    if m := _SYSTEM_RE.search(skeleton):
        raise UnsafeQueryError(f"Objeto del sistema no permitido: {m.group(0).strip()}. Usa las tablas y vistas del catálogo.")
    if re.search(r"\bquery_app\b", skeleton, re.IGNORECASE):
        raise UnsafeQueryError("El esquema query_app es interno del servidor.")
    return cleaned


def has_top_level_order_by(sql: str) -> bool:
    """¿La consulta trae ORDER BY fuera de subconsultas y paréntesis? Decide cómo se pagina."""
    skeleton = _strip_comments_and_literals(sql)
    depth = 0
    for match in re.finditer(r"[()]|\border\s+by\b", skeleton, re.IGNORECASE):
        token = match.group(0)
        if token == "(":
            depth += 1
        elif token == ")":
            depth = max(0, depth - 1)
        elif depth == 0:
            return True
    return False
