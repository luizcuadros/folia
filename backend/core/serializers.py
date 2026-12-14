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
