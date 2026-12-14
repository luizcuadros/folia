from django.db import transaction
from rest_framework import serializers

from . import models as m


def _simple(modelo):
    class Meta:
        model = modelo
        fields = "__all__"
        read_only_fields = ("id",)

    return type(f"{modelo.__name__}Serializer", (serializers.ModelSerializer,), {"Meta": Meta})


EmpresaSerializer = _simple(m.Empresa)
ActoSoporteSerializer = _simple(m.ActoSoporte)
PeriodoOrganicoSerializer = _simple(m.PeriodoOrganico)
DependenciaSerializer = _simple(m.Dependencia)
ComiteSerializer = _simple(m.Comite)
ActaSerializer = _simple(m.Acta)
NormaSerializer = _simple(m.Norma)
TipoDocumentalSerializer = _simple(m.TipoDocumental)
EncuestaOficinaSerializer = _simple(m.EncuestaOficina)
CcdSerieSerializer = _simple(m.CcdSerie)
CcdSubserieSerializer = _simple(m.CcdSubserie)


class CcdVersionSerializer(serializers.ModelSerializer):
    class Meta:
        model = m.CcdVersion
        fields = "__all__"
        read_only_fields = ("id", "estado", "acta", "vigente_desde", "vigente_hasta")


class TrdVersionSerializer(serializers.ModelSerializer):
    class Meta:
        model = m.TrdVersion
        fields = "__all__"
        # El estado y la aprobación solo cambian con la acción /aprobar/
        read_only_fields = ("id", "estado", "acta", "fecha_aprobacion", "vigente_desde", "vigente_hasta")


class TrdReglaTipoSerializer(serializers.ModelSerializer):
    class Meta:
        model = m.TrdReglaTipo
        fields = ("orden", "tipo_documental", "soporte", "extension")


class TrdReglaSerializer(serializers.ModelSerializer):
    """Regla de retención con sus tipos documentales en orden del trámite."""

    tipos = TrdReglaTipoSerializer(many=True, required=False)

    class Meta:
        model = m.TrdRegla
        fields = "__all__"
        read_only_fields = ("id",)

    def _guardar_tipos(self, regla, tipos):
        m.TrdReglaTipo.objects.filter(trd_regla=regla).delete()
        for t in tipos:
            m.TrdReglaTipo.objects.create(empresa_id=regla.empresa_id, trd_regla=regla, **t)

    @transaction.atomic
    def create(self, datos):
        tipos = datos.pop("tipos", [])
        regla = super().create(datos)
        self._guardar_tipos(regla, tipos)
        return regla

    @transaction.atomic
    def update(self, regla, datos):
        tipos = datos.pop("tipos", None)
        regla = super().update(regla, datos)
        if tipos is not None:
            self._guardar_tipos(regla, tipos)
        return regla


class TrdReglaTipoDetalleSerializer(TrdReglaTipoSerializer):
    tipo_documental_nombre = serializers.CharField(source="tipo_documental.nombre", read_only=True)

    class Meta(TrdReglaTipoSerializer.Meta):
        fields = TrdReglaTipoSerializer.Meta.fields + ("tipo_documental_nombre",)


class TrdReglaDetalleSerializer(TrdReglaSerializer):
    """Regla con los nombres que la interfaz necesita para pintar la tabla."""

    tipos = TrdReglaTipoDetalleSerializer(many=True, required=False)
    serie_codigo = serializers.CharField(source="serie.codigo", read_only=True)
    serie_nombre = serializers.CharField(source="serie.nombre", read_only=True)
    subserie_codigo = serializers.CharField(source="subserie.codigo", read_only=True, default=None)
    subserie_nombre = serializers.CharField(source="subserie.nombre", read_only=True, default=None)
    dependencia_id = serializers.UUIDField(source="serie.dependencia_id", read_only=True)
    dependencia_codigo = serializers.CharField(source="serie.dependencia.codigo", read_only=True)
    dependencia_nombre = serializers.CharField(source="serie.dependencia.nombre", read_only=True)

    def _guardar_tipos(self, regla, tipos):
        tipos = [{k: v for k, v in t.items() if k != "tipo_documental_nombre"} for t in tipos]
        super()._guardar_tipos(regla, tipos)


class EncuestaUnidadTipoSerializer(serializers.ModelSerializer):
    class Meta:
        model = m.EncuestaUnidadTipo
        fields = ("orden", "nombre_tipo", "tipo_documental")


class EncuestaUnidadSerializer(serializers.ModelSerializer):
    tipos = EncuestaUnidadTipoSerializer(many=True, required=False)
    serie_codigo = serializers.CharField(source="ccd_serie.codigo", read_only=True, default=None)
    serie_nombre = serializers.CharField(source="ccd_serie.nombre", read_only=True, default=None)

    class Meta:
        model = m.EncuestaUnidad
        fields = "__all__"
        read_only_fields = ("id",)

    def _guardar_tipos(self, unidad, tipos):
        m.EncuestaUnidadTipo.objects.filter(encuesta_unidad=unidad).delete()
        for t in tipos:
            m.EncuestaUnidadTipo.objects.create(empresa_id=unidad.empresa_id, encuesta_unidad=unidad, **t)

    @transaction.atomic
    def create(self, datos):
        tipos = datos.pop("tipos", [])
        unidad = super().create(datos)
        self._guardar_tipos(unidad, tipos)
        return unidad

    @transaction.atomic
    def update(self, unidad, datos):
        tipos = datos.pop("tipos", None)
        unidad = super().update(unidad, datos)
        if tipos is not None:
            self._guardar_tipos(unidad, tipos)
        return unidad


class EncuestaOficinaDetalleSerializer(serializers.ModelSerializer):
    dependencia_codigo = serializers.CharField(source="dependencia.codigo", read_only=True)
    dependencia_nombre = serializers.CharField(source="dependencia.nombre", read_only=True)
    total_unidades = serializers.IntegerField(source="unidades.count", read_only=True)

    class Meta:
        model = m.EncuestaOficina
        fields = "__all__"
        read_only_fields = ("id", "encuestador", "validada_por")
