from django.apps import AppConfig
from django.db.backends.signals import connection_created


def register_sqlite_functions(sender, connection, **kwargs):
    """Функции для SQLite (тесты, локальный запуск); в PostgreSQL они не нужны"""
    if connection.vendor != 'sqlite':
        return
    from .filters import SQLITE_SEARCH_FOLD, fold_search_text
    connection.connection.create_function(
        SQLITE_SEARCH_FOLD, 1, lambda value: None if value is None else fold_search_text(value),
        deterministic=True,
    )


class ServerConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'server'

    def ready(self):
        connection_created.connect(register_sqlite_functions)
