"""Traduce errores de PostgreSQL (reglas del AGN) a respuestas 400 legibles."""
from django.db import DatabaseError
from rest_framework.response import Response
from rest_framework.views import exception_handler, set_rollback


def manejador_errores(exc, context):
    respuesta = exception_handler(exc, context)
    if respuesta is not None:
        return respuesta
    if isinstance(exc, DatabaseError):
        causa = getattr(exc, "__cause__", None)
        diag = getattr(causa, "diag", None)
        mensaje = (getattr(diag, "message_primary", None) or str(exc)).strip()
        restriccion = getattr(diag, "constraint_name", None)
        set_rollback()
        return Response({"error": mensaje, "restriccion": restriccion}, status=400)
    return None
