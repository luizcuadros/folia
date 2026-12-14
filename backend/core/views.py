from io import BytesIO

from django.db import connection
from django.http import HttpResponse
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font
from rest_framework import viewsets
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from . import models as m
from . import serializers as s
from .contexto import activar, desactivar, usuario_sgd


class ConContexto:
    """Baja el privilegio a `sgd_app` y fija el usuario para RLS en cada petición."""

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        usuario = usuario_sgd(request.user)
        if usuario is None:
            raise PermissionDenied("El usuario no está vinculado a ninguna empresa.")
        request.usuario_sgd = usuario
        activar(usuario.id)

    def finalize_response(self, request, response, *args, **kwargs):
        desactivar()
        return super().finalize_response(request, response, *args, **kwargs)


class PorEmpresa(ConContexto, viewsets.ModelViewSet):
    """CRUD filtrado por la empresa elegida en el selector (cabecera X-Empresa-Id).

    El filtro es comodidad para la interfaz; la seguridad la da RLS.
    """

    def get_queryset(self):
        # .all() crea una consulta nueva en cada petición. Sin él, Django reutiliza el
        # resultado guardado en el queryset de la clase y lo entrega a otros usuarios.
        qs = self.queryset.all()
        empresa = self.request.headers.get("X-Empresa-Id")
        if empresa:
            qs = qs.filter(empresa_id=empresa)
        return qs


def _vista(modelo, serializer, orden=("id",)):
    return type(
        f"{modelo.__name__}ViewSet",
        (PorEmpresa,),
        {"queryset": modelo.objects.all().order_by(*orden), "serializer_class": serializer},
    )


ActoSoporteViewSet = _vista(m.ActoSoporte, s.ActoSoporteSerializer, ("fecha",))
PeriodoOrganicoViewSet = _vista(m.PeriodoOrganico, s.PeriodoOrganicoSerializer, ("fecha_inicio",))
DependenciaViewSet = _vista(m.Dependencia, s.DependenciaSerializer, ("codigo",))
ComiteViewSet = _vista(m.Comite, s.ComiteSerializer)
ActaViewSet = _vista(m.Acta, s.ActaSerializer, ("fecha",))
CcdSerieViewSet = _vista(m.CcdSerie, s.CcdSerieSerializer, ("codigo",))
CcdSubserieViewSet = _vista(m.CcdSubserie, s.CcdSubserieSerializer, ("codigo",))


class TrdReglaViewSet(PorEmpresa):
    queryset = m.TrdRegla.objects.select_related("serie__dependencia", "subserie").prefetch_related(
        "tipos__tipo_documental").order_by("serie__dependencia__codigo", "serie__codigo", "subserie__codigo")
    serializer_class = s.TrdReglaDetalleSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        version = self.request.query_params.get("trd_version")
        return qs.filter(trd_version_id=version) if version else qs


class EncuestaOficinaViewSet(PorEmpresa):
    queryset = m.EncuestaOficina.objects.select_related("dependencia").order_by("dependencia__codigo")
    serializer_class = s.EncuestaOficinaDetalleSerializer

    def perform_create(self, serializer):
        serializer.save(encuestador_id=self.request.usuario_sgd.id)

    @action(detail=True, methods=["post"])
    def cerrar(self, request, pk=None):
        """El jefe de la dependencia valida la encuesta (Parte I y II completas)."""
        enc = self.get_object()
        if not enc.unidades.exists():
            raise ValidationError("La encuesta no tiene unidades documentales.")
        m.EncuestaOficina.objects.filter(id=enc.id).update(estado="VALIDADA_JEFE", validada_por_id=request.usuario_sgd.id)
        enc.refresh_from_db()
        return Response(self.get_serializer(enc).data)


class EncuestaUnidadViewSet(PorEmpresa):
    queryset = m.EncuestaUnidad.objects.select_related("ccd_serie").prefetch_related("tipos").order_by("nombre_unidad")
    serializer_class = s.EncuestaUnidadSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        enc = self.request.query_params.get("encuesta")
        return qs.filter(encuesta_oficina_id=enc) if enc else qs


class EmpresaViewSet(ConContexto, viewsets.ReadOnlyModelViewSet):
    queryset = m.Empresa.objects.all().order_by("razon_social")
    serializer_class = s.EmpresaSerializer


class CatalogoViewSet(ConContexto, viewsets.ModelViewSet):
    """Catálogos de grupo o de empresa (tipos documentales, normograma)."""

    def get_queryset(self):
        empresa = self.request.headers.get("X-Empresa-Id")
        qs = self.queryset.all()
        if empresa:
            emp = m.Empresa.objects.filter(id=empresa).first()
            if emp is None:
                return qs.none()
            qs = qs.filter(empresa_id=emp.id) | qs.filter(grupo_id=emp.grupo_id, grupo_id__isnull=False)
        return qs


class TipoDocumentalViewSet(CatalogoViewSet):
    queryset = m.TipoDocumental.objects.all().order_by("nombre")
    serializer_class = s.TipoDocumentalSerializer


class NormaViewSet(CatalogoViewSet):
    queryset = m.Norma.objects.all().order_by("tipo", "anio")
    serializer_class = s.NormaSerializer


class CcdVersionViewSet(PorEmpresa):
    queryset = m.CcdVersion.objects.all().order_by("version")
    serializer_class = s.CcdVersionSerializer

    @action(detail=True, methods=["get"])
    def arbol(self, request, pk=None):
        """CCD como árbol: dependencia → serie → subserie."""
        ccd = self.get_object()
        series = (
            m.CcdSerie.objects.filter(ccd_version=ccd)
            .select_related("dependencia")
            .prefetch_related("subseries")
            .order_by("dependencia__codigo", "codigo")
        )
        deps = {}
        for se in series:
            d = deps.setdefault(
                se.dependencia_id,
                {"id": se.dependencia_id, "codigo": se.dependencia.codigo, "nombre": se.dependencia.nombre, "series": []},
            )
            d["series"].append(
                {
                    "id": se.id, "codigo": se.codigo, "nombre": se.nombre, "es_ddhh": se.es_ddhh,
                    "subseries": [{"id": x.id, "codigo": x.codigo, "nombre": x.nombre}
                                  for x in sorted(se.subseries.all(), key=lambda x: x.codigo)],
                }
            )
        return Response({"ccd": s.CcdVersionSerializer(ccd).data, "dependencias": list(deps.values())})

    @action(detail=True, methods=["post"])
    def aprobar(self, request, pk=None):
        ccd = self.get_object()
        acta, desde = request.data.get("acta"), request.data.get("vigente_desde")
        if not acta or not desde:
            raise ValidationError("Se requieren 'acta' y 'vigente_desde'.")
        if not m.Acta.objects.filter(id=acta, empresa_id=ccd.empresa_id, tipo="APROBACION_CCD").exists():
            raise ValidationError("El acta debe ser de tipo APROBACION_CCD y de la misma empresa.")
        m.CcdVersion.objects.filter(empresa_id=ccd.empresa_id, periodo_id=ccd.periodo_id, estado="VIGENTE").update(
            estado="HISTORICA"
        )
        m.CcdVersion.objects.filter(id=ccd.id).update(estado="VIGENTE", acta_id=acta, vigente_desde=desde)
        ccd.refresh_from_db()
        return Response(s.CcdVersionSerializer(ccd).data)


COLUMNAS_TRD = [
    ("codigo", "Código"), ("serie", "Serie"), ("subserie", "Subserie"), ("tipos_documentales", "Tipos documentales"),
    ("archivo_gestion", "Archivo de gestión (años)"), ("archivo_central", "Archivo central (años)"),
    ("ct", "CT"), ("s", "S"), ("e", "E"), ("reproduccion", "Reproducción técnica (M/D)"),
    ("serie_ddhh_dih", "Serie DD.HH./DIH"), ("procedimiento", "Procedimiento"),
]


class TrdVersionViewSet(PorEmpresa):
    queryset = m.TrdVersion.objects.all().order_by("tipo", "version")
    serializer_class = s.TrdVersionSerializer

    @action(detail=True, methods=["get"])
    def validar(self, request, pk=None):
        trd = self.get_object()
        with connection.cursor() as cur:
            cur.execute("SELECT severidad, regla, referencia, mensaje FROM fn_validar_trd(%s) ORDER BY 1, 2", [trd.id])
            hallazgos = [dict(zip(("severidad", "regla", "referencia", "mensaje"), r)) for r in cur.fetchall()]
        errores = sum(1 for h in hallazgos if h["severidad"] == "ERROR")
        return Response({"aprobable": errores == 0, "errores": errores,
                         "advertencias": len(hallazgos) - errores, "hallazgos": hallazgos})

    @action(detail=True, methods=["post"])
    def aprobar(self, request, pk=None):
        trd = self.get_object()
        acta, desde = request.data.get("acta"), request.data.get("vigente_desde")
        if not acta or not desde:
            raise ValidationError("Se requieren 'acta' y 'vigente_desde'.")
        with connection.cursor() as cur:
            cur.execute("SELECT fn_aprobar_trd(%s, %s, %s)", [trd.id, acta, desde])
        trd.refresh_from_db()
        return Response(s.TrdVersionSerializer(trd).data)

    @action(detail=True, methods=["get"])
    def exportar(self, request, pk=None):
        """TRD en Excel con las columnas del formato oficial (Anexo 6, Acuerdo AGN 001 de 2024)."""
        trd = self.get_object()
        with connection.cursor() as cur:
            cur.execute(
                "SELECT * FROM v_trd_formato_oficial WHERE trd_version_id = %s ORDER BY codigo_dependencia, codigo",
                [trd.id],
            )
            nombres = [c.name for c in cur.description]
            filas = [dict(zip(nombres, f)) for f in cur.fetchall()]

        libro = Workbook()
        negrita = Font(bold=True)
        por_dep = {}
        for f in filas:
            por_dep.setdefault((f["codigo_dependencia"], f["oficina_productora"]), []).append(f)
        libro.remove(libro.active)
        for (cod, oficina), regs in por_dep.items():
            hoja = libro.create_sheet(title=f"{cod}"[:31])
            hoja.append([f"FORMATO DE TABLA DE RETENCIÓN DOCUMENTAL ({trd.tipo}) · versión {trd.version}"])
            hoja.append(["ENTIDAD PRODUCTORA:", regs[0]["entidad_productora"]])
            hoja.append(["OFICINA PRODUCTORA:", f"{cod} {oficina}"])
            hoja.append([])
            hoja.append([t for _, t in COLUMNAS_TRD])
            for c in hoja[5]:
                c.font = negrita
                c.alignment = Alignment(wrap_text=True, vertical="center")
            for r in regs:
                hoja.append([r[k] for k, _ in COLUMNAS_TRD])
            hoja.append([])
            hoja.append(["Fecha de aprobación:", str(trd.fecha_aprobacion or "")])
            hoja.append(["Fecha de convalidación:", str(trd.fecha_convalidacion or "No aplica")])
            hoja.append(["CONVENCIONES: CT Conservación Total · S Selección · E Eliminación · M Microfilmación · D Digitalización"])
            hoja["A1"].font = negrita
            for col, ancho in zip("ABCDEFGHIJKL", (12, 24, 28, 50, 12, 12, 5, 5, 5, 14, 12, 80)):
                hoja.column_dimensions[col].width = ancho
        if not libro.sheetnames:
            libro.create_sheet("TRD")
        buf = BytesIO()
        libro.save(buf)
        resp = HttpResponse(buf.getvalue(),
                            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        resp["Content-Disposition"] = f'attachment; filename="TRD_v{trd.version:02d}.xlsx"'
        return resp


class Yo(ConContexto, APIView):
    """Usuario actual, empresas visibles y roles (para el selector de subsidiaria)."""

    def get(self, request):
        u = request.usuario_sgd
        with connection.cursor() as cur:
            cur.execute(
                "SELECT empresa_id, array_agg(rol ORDER BY rol) FROM usuario_empresa_rol "
                "WHERE usuario_id = %s GROUP BY empresa_id", [u.id])
            roles = {str(e): r for e, r in cur.fetchall()}
        empresas = [
            {**s.EmpresaSerializer(e).data, "roles": roles.get(str(e.id), [])}
            for e in m.Empresa.objects.all().order_by("razon_social")
        ]
        return Response({"id": u.id, "nombre": u.nombre, "email": u.email, "empresas": empresas})


@api_view(["GET"])
@permission_classes([AllowAny])
def salud(request):
    return Response({"estado": "ok"})
