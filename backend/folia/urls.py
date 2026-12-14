from django.contrib import admin
from django.urls import include, path, re_path
from rest_framework.routers import DefaultRouter

from core import views as v
from core import vistas_app as app

r = DefaultRouter()
r.register("empresas", v.EmpresaViewSet)
r.register("actos-soporte", v.ActoSoporteViewSet)
r.register("periodos", v.PeriodoOrganicoViewSet)
r.register("dependencias", v.DependenciaViewSet)
r.register("comites", v.ComiteViewSet)
r.register("actas", v.ActaViewSet)
r.register("tipos-documentales", v.TipoDocumentalViewSet)
r.register("normas", v.NormaViewSet)
r.register("encuestas", v.EncuestaOficinaViewSet)
r.register("encuesta-unidades", v.EncuestaUnidadViewSet)
r.register("ccd", v.CcdVersionViewSet)
r.register("ccd-series", v.CcdSerieViewSet)
r.register("ccd-subseries", v.CcdSubserieViewSet)
r.register("trd", v.TrdVersionViewSet)
r.register("trd-reglas", v.TrdReglaViewSet)

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/salud/", v.salud),
    path("api/sesion/", app.sesion),
    path("api/yo/", v.Yo.as_view()),
    path("api/resumen/", app.Resumen.as_view()),
    path("api/auth/", include("rest_framework.urls")),
    path("api/", include(r.urls)),
    # Todo lo demás es la aplicación React
    re_path(r"^(?!api/|admin/|static/).*$", app.spa),
]
