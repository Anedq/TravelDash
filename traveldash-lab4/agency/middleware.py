from django.contrib.sessions.middleware import SessionMiddleware
from django.db import InterfaceError, OperationalError
from django.http import HttpResponse, JsonResponse
from django.utils.deprecation import MiddlewareMixin
from django.views.csrf import csrf_failure as default_csrf_failure

DB_ERRORS = (OperationalError, InterfaceError)


def unavailable(request):
    message = "Нет соединения с PostgreSQL. Запустите базу данных и повторите запрос."
    response = (
        JsonResponse({"error": message}, status=503)
        if request.path.startswith("/api/")
        else HttpResponse(message, status=503, content_type="text/plain; charset=utf-8")
    )
    response["Retry-After"] = "5"
    response["Cache-Control"] = "no-store"
    return response


class DatabaseErrorMiddleware(MiddlewareMixin):
    def process_exception(self, request, exception):
        if isinstance(exception, DB_ERRORS):
            return unavailable(request)
        return None


class DatabaseSessionMiddleware(SessionMiddleware):
    def process_response(self, request, response):
        try:
            return super().process_response(request, response)
        except DB_ERRORS:
            return unavailable(request)


def csrf_failure(request, reason=""):
    if request.path.startswith("/api/"):
        return JsonResponse({"error": "Обновите страницу и повторите действие."}, status=403)
    return default_csrf_failure(request, reason=reason)
