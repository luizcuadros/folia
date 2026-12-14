"""Contexto de seguridad por petición.

Cada petición autenticada corre dentro de una transacción (ATOMIC_REQUESTS)
en la que se baja el privilegio al rol `sgd_app` y se fija `app.usuario_id`.
Así las políticas RLS de PostgreSQL deciden qué empresas ve el usuario,
aunque el código de la API tenga un error.
"""
from django.db import connection

from .models import Usuario


def usuario_sgd(user):
    """Usuario del dominio (sgd.usuario) vinculado por correo al usuario de Django."""
    if not user or not user.is_authenticated:
        return None
    return Usuario.objects.filter(email__iexact=user.email, activo=True).first()


def activar(usuario_id):
    with connection.cursor() as cur:
        cur.execute("SELECT set_config('app.usuario_id', %s, true)", [str(usuario_id)])
        cur.execute("SET LOCAL ROLE sgd_app")


def desactivar():
    # Si la transacción quedó abortada por un error, el rollback ya revierte el rol.
    if connection.in_atomic_block and not connection.needs_rollback:
        with connection.cursor() as cur:
            cur.execute("RESET ROLE")
            cur.execute("SELECT set_config('app.usuario_id', '', true)")
