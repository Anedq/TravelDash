from django.core.management.base import BaseCommand, CommandError
from django.db import connections

from agency.middleware import DB_ERRORS


class Command(BaseCommand):
    help = "Проверить соединение с PostgreSQL без раскрытия пароля."

    def handle(self, *args, **options):
        database = connections["default"]
        try:
            with database.cursor() as cursor:
                cursor.execute("SELECT current_database(), current_setting('server_version')")
                name, version = cursor.fetchone()
        except DB_ERRORS:
            raise CommandError(
                "Не удалось подключиться к PostgreSQL. Проверьте, запущена ли БД, "
                "и сравните POSTGRES_HOST, POSTGRES_PORT, POSTGRES_DB, POSTGRES_USER и пароль с .env."
            ) from None
        self.stdout.write(self.style.SUCCESS(f"Подключение успешно: {name}, PostgreSQL {version}"))
