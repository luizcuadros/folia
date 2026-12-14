"""Vistas que usa el frontend: sesión, resumen del grupo y la página de la SPA."""
import json

from django.conf import settings
from django.contrib.auth import authenticate, login, logout
from django.db import connection
from django.http import HttpResponse, JsonResponse
from django.middleware.csrf import get_token
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_http_methods
from rest_framework.response import Response
from rest_framework.views import APIView

from . import models as m
from .contexto import usuario_sgd
from .views import ConContexto

FASES = {1: "Gobierno", 2: "Diagnóstico", 3: "Instrumentos", 4: "PGD y PINAR", 5: "Implementación", 6: "Ciclo vital", 7: "Mejora"}
OBJETOS = {
    "trd_regla": "una regla de la TRD", "trd_regla_tipo": "los tipos de una regla", "trd_version": "la TRD",
    "ccd_version": "el cuadro de clasificación", "ccd_serie": "una serie", "ccd_subserie": "una subserie",
    "acta": "un acta", "encuesta_oficina": "una encuesta", "encuesta_unidad": "una unidad documental",
    "dependencia": "una dependencia", "comite": "el comité de archivo", "empresa": "la empresa",
}
VERBOS = {"INSERT": "creó", "UPDATE": "modificó", "DELETE": "eliminó"}


@ensure_csrf_cookie
@require_http_methods(["GET", "POST", "DELETE"])
def sesion(request):
    """GET: estado de la sesión (y cookie CSRF). POST: ingresar. DELETE: salir."""
    if request.method == "POST":
        try:
            datos = json.loads(request.body or "{}")
        except ValueError:
            datos = {}
        email = (datos.get("email") or "").strip().lower()
        user = authenticate(request, username=email, password=datos.get("password") or "")
        if user is None or usuario_sgd(user) is None:
            return JsonResponse({"error": "Correo o contraseña incorrectos."}, status=400)
        login(request, user)
    elif request.method == "DELETE":
        logout(request)
    u = usuario_sgd(request.user)
    return JsonResponse({"autenticado": u is not None, "csrf": get_token(request),
                         "usuario": {"nombre": u.nombre, "email": u.email} if u else None})


class Resumen(ConContexto, APIView):
    """Estado del programa de gestión documental de cada empresa visible."""

    def get(self, request):
        empresas = []
        for e in m.Empresa.objects.all().order_by("razon_social"):
            deps = m.Dependencia.objects.filter(empresa=e, activa=True)
            ccd = m.CcdVersion.objects.filter(empresa=e).order_by("-version").first()
            series = m.CcdSerie.objects.filter(ccd_version=ccd).count() if ccd else 0
            trd = m.TrdVersion.objects.filter(empresa=e, tipo="TRD").order_by("-version").first()
            errores = advertencias = 0
            if trd and trd.estado in ("BORRADOR", "EN_REVISION"):
                with connection.cursor() as cur:
                    cur.execute("SELECT severidad, count(*) FROM fn_validar_trd(%s) GROUP BY 1", [trd.id])
                    conteo = dict(cur.fetchall())
                errores, advertencias = conteo.get("ERROR", 0), conteo.get("ADVERTENCIA", 0)
            encuestas = m.EncuestaOficina.objects.filter(empresa=e)
            cerradas = encuestas.filter(estado__in=["VALIDADA_JEFE", "CERRADA"]).count()
            productoras = deps.filter(produce_documentos=True).count()
            if trd and trd.estado == "VIGENTE":
                fase, avance = 4, 0
            elif series:
                fase = 3
                avance = 60 if trd else 30
            elif deps.exists():
                fase, avance = 2, 50
            else:
                fase, avance = 1, 0
            empresas.append({
                "id": e.id, "razon_social": e.razon_social, "codigo_fondo": e.codigo_fondo,
                "fase": fase, "fase_nombre": FASES[fase], "fase_avance": avance,
                "dependencias": deps.count(), "dependencias_productoras": productoras, "series": series,
                "encuestas_cerradas": cerradas, "encuestas_meta": productoras,
                "ccd": {"id": ccd.id, "version": ccd.version, "estado": ccd.estado} if ccd else None,
                "trd": {"id": trd.id, "version": trd.version, "estado": trd.estado,
                        "errores": errores, "advertencias": advertencias} if trd else None,
                "comite": m.Comite.objects.filter(empresa=e).exists(),
                "actas": m.Acta.objects.filter(empresa=e).count(),
            })

        with connection.cursor() as cur:
            cur.execute("""
                SELECT e.fecha_hora, u.nombre, e.tabla, e.operacion, emp.razon_social
                FROM evento_auditoria e
                LEFT JOIN usuario u ON u.id = e.usuario_id
                LEFT JOIN empresa emp ON emp.id = e.empresa_id
                WHERE e.usuario_id IS NOT NULL
                ORDER BY e.id DESC LIMIT 6""")
            actividad = [
                {"fecha": f, "texto": f"{(n or 'Carga inicial')} {VERBOS.get(op, op.lower())} {OBJETOS.get(t, t)}"
                                      + (f" · {emp}" if emp else "")}
                for f, n, t, op, emp in cur.fetchall()
            ]
            cur.execute("SELECT coalesce(bool_and(ok), true) FROM fn_verificar_auditoria()")
            integra = cur.fetchone()[0]
        return Response({"empresas": empresas, "actividad": actividad, "bitacora_integra": integra})


@ensure_csrf_cookie
def spa(request, ruta=""):
    """Sirve la aplicación React. Las rutas internas las resuelve el navegador."""
    indice = settings.SPA_DIR / "index.html"
    if not indice.exists():
        return HttpResponse(
            "<h1>Folia</h1><p>El frontend no está compilado. Ejecuta <code>npm run build</code> en la carpeta "
            "<code>frontend</code>, o usa la API en <a href='/api/'>/api/</a>.</p>", status=503)
    return HttpResponse(indice.read_text(encoding="utf-8"))
