"""Errores del dominio. La presentación los traduce a errores de herramienta MCP o a HTTP."""


class QueryDomainError(Exception):
    """Base: un error que se le puede explicar al LLM tal cual."""


class UnknownTableError(QueryDomainError):
    def __init__(self, table: str) -> None:
        super().__init__(f"La tabla '{table}' no existe o no está expuesta. Usa list_datasets para ver las disponibles.")
        self.table = table


class UnsafeQueryError(QueryDomainError):
    """La consulta no es una sola instrucción de lectura."""


class InvalidArgumentError(QueryDomainError):
    pass


class SavedQueryNotFoundError(QueryDomainError):
    def __init__(self, query_id: str) -> None:
        super().__init__(f"La consulta guardada '{query_id}' no existe o ya caducó. Vuelve a guardarla con save_query.")


class DataSourceUnavailableError(QueryDomainError):
    """La base no responde. No se debe filtrar el detalle de conexión al LLM."""
