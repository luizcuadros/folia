from django.contrib import admin
from django.urls import include, path
from django.views.generic import RedirectView
from rest_framework.routers import DefaultRouter

from core import views as v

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
r.register("ccd", v.CcdVersionViewSet)
r.register("ccd-series", v.CcdSerieViewSet)
r.register("ccd-subseries", v.CcdSubserieViewSet)
r.register("trd", v.TrdVersionViewSet)
r.register("trd-reglas", v.TrdReglaViewSet)

urlpatterns = [
    path("", RedirectView.as_view(url="/api/auth/login/?next=/api/", permanent=False)),
    path("admin/", admin.site.urls),
    path("api/salud/", v.salud),
    path("api/yo/", v.Yo.as_view()),
    path("api/auth/", include("rest_framework.urls")),
    path("api/", include(r.urls)),
]
