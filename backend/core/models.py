"""Modelos no gestionados sobre el esquema `sgd`.

La estructura, las restricciones y las reglas viven en
db/esquema/01_esquema_levantamiento.sql. Aquí solo se mapean las tablas.
"""
import uuid

from django.contrib.postgres.fields import ArrayField
from django.db import models


class Base(models.Model):
    class Meta:
        abstract = True
        managed = False


class GrupoEmpresarial(Base):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4)
    nombre = models.TextField()
    nit = models.TextField(null=True)

    class Meta(Base.Meta):
        db_table = "grupo_empresarial"


class Empresa(Base):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4)
    grupo = models.ForeignKey(GrupoEmpresarial, models.DO_NOTHING, null=True, db_column="grupo_id")
    codigo_fondo = models.TextField()
    razon_social = models.TextField()
    nit = models.TextField()
    sigla = models.TextField(null=True)
    cumple_funciones_publicas = models.BooleanField(default=False)
    activa = models.BooleanField(default=True)

    class Meta(Base.Meta):
        db_table = "empresa"


class Usuario(Base):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4)
    email = models.TextField()
    nombre = models.TextField()
    documento = models.TextField(null=True)
    activo = models.BooleanField(default=True)

    class Meta(Base.Meta):
        db_table = "usuario"


class ActoSoporte(Base):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4)
    empresa = models.ForeignKey(Empresa, models.DO_NOTHING, db_column="empresa_id")
    tipo = models.TextField()
    numero = models.TextField(null=True)
    fecha = models.DateField()
    descripcion = models.TextField()
    archivo_uri = models.TextField(null=True)
    archivo_hash = models.TextField(null=True)

    class Meta(Base.Meta):
        db_table = "acto_soporte"


class PeriodoOrganico(Base):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4)
    empresa = models.ForeignKey(Empresa, models.DO_NOTHING, db_column="empresa_id")
    nombre = models.TextField()
    fecha_inicio = models.DateField()
    fecha_fin = models.DateField(null=True)
    acto = models.ForeignKey(ActoSoporte, models.DO_NOTHING, null=True, db_column="acto_id")

    class Meta(Base.Meta):
        db_table = "periodo_organico"


class Dependencia(Base):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4)
    empresa = models.ForeignKey(Empresa, models.DO_NOTHING, db_column="empresa_id")
    periodo = models.ForeignKey(PeriodoOrganico, models.DO_NOTHING, db_column="periodo_id")
    padre = models.ForeignKey("self", models.DO_NOTHING, null=True, db_column="padre_id")
    codigo = models.TextField()
    nombre = models.TextField()
    nivel = models.TextField()
    acto_creacion = models.ForeignKey(ActoSoporte, models.DO_NOTHING, null=True, db_column="acto_creacion_id")
    produce_documentos = models.BooleanField(default=True)
    justificacion_no_produce = models.TextField(null=True)
    activa = models.BooleanField(default=True)

    class Meta(Base.Meta):
        db_table = "dependencia"


class Comite(Base):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4)
    empresa = models.ForeignKey(Empresa, models.DO_NOTHING, db_column="empresa_id")
    nombre = models.TextField()
    acto_creacion = models.ForeignKey(ActoSoporte, models.DO_NOTHING, null=True, db_column="acto_creacion_id")

    class Meta(Base.Meta):
        db_table = "comite"


class Acta(Base):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4)
    empresa = models.ForeignKey(Empresa, models.DO_NOTHING, db_column="empresa_id")
    comite = models.ForeignKey(Comite, models.DO_NOTHING, db_column="comite_id")
    tipo = models.TextField()
    numero = models.TextField()
    fecha = models.DateField()
    archivo_uri = models.TextField(null=True)
    archivo_hash = models.TextField(null=True)

    class Meta(Base.Meta):
        db_table = "acta"


class Norma(Base):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4)
    grupo = models.ForeignKey(GrupoEmpresarial, models.DO_NOTHING, null=True, db_column="grupo_id")
    empresa = models.ForeignKey(Empresa, models.DO_NOTHING, null=True, db_column="empresa_id")
    tipo = models.TextField()
    numero = models.TextField()
    anio = models.IntegerField()
    articulos = models.TextField(null=True)
    titulo = models.TextField()
    url = models.TextField(null=True)
    vigente = models.BooleanField(default=True)

    class Meta(Base.Meta):
        db_table = "norma"


class TipoDocumental(Base):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4)
    grupo = models.ForeignKey(GrupoEmpresarial, models.DO_NOTHING, null=True, db_column="grupo_id")
    empresa = models.ForeignKey(Empresa, models.DO_NOTHING, null=True, db_column="empresa_id")
    nombre = models.TextField()
    descripcion = models.TextField(null=True)

    class Meta(Base.Meta):
        db_table = "tipo_documental"


class EncuestaOficina(Base):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4)
    empresa = models.ForeignKey(Empresa, models.DO_NOTHING, db_column="empresa_id")
    dependencia = models.ForeignKey(Dependencia, models.DO_NOTHING, db_column="dependencia_id")
    fecha = models.DateField()
    encuestador = models.ForeignKey(Usuario, models.DO_NOTHING, db_column="encuestador_id", related_name="+")
    fecha_ultima_asignacion_funciones = models.DateField(null=True)
    acto_funciones = models.ForeignKey(ActoSoporte, models.DO_NOTHING, null=True, db_column="acto_funciones_id")
    funciones = models.TextField(null=True)
    realiza_seleccion_descarte = models.BooleanField(null=True)
    sistema_organizacion = models.TextField(null=True)
    volumen_anual_metros = models.DecimalField(max_digits=10, decimal_places=2, null=True)
    volumen_anual_gb = models.DecimalField(max_digits=12, decimal_places=2, null=True)
    estado = models.TextField(default="BORRADOR")
    validada_por = models.ForeignKey(Usuario, models.DO_NOTHING, null=True, db_column="validada_por", related_name="+")

    class Meta(Base.Meta):
        db_table = "encuesta_oficina"


class EncuestaUnidad(Base):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4)
    empresa = models.ForeignKey(Empresa, models.DO_NOTHING, db_column="empresa_id")
    encuesta_oficina = models.ForeignKey(EncuestaOficina, models.DO_NOTHING, db_column="encuesta_oficina_id", related_name="unidades")
    nombre_unidad = models.TextField()
    funcion = models.TextField(null=True, blank=True)
    soporte = ArrayField(models.TextField(), default=list, blank=True)
    formato = models.TextField(null=True, blank=True)
    ordenacion = models.TextField(null=True, blank=True)
    estado_conservacion = models.TextField(null=True, blank=True)
    deterioro = models.TextField(null=True, blank=True)
    normas_reguladoras = models.TextField(null=True, blank=True)
    tramite_original_copias = models.TextField(null=True, blank=True)
    registrada_en_otra = models.BooleanField(null=True)
    registrada_en_cual = models.TextField(null=True, blank=True)
    oficinas_relacionadas = models.TextField(null=True, blank=True)
    periodicidad = models.TextField(null=True, blank=True)
    retencion_actual = models.TextField(null=True, blank=True)
    quien_establece_retencion = models.TextField(null=True, blank=True)
    consultan = ArrayField(models.TextField(), default=list, blank=True)
    motivo_consulta = models.TextField(null=True, blank=True)
    transferencias = models.TextField(null=True, blank=True)
    consulta_en_central = models.TextField(null=True, blank=True)
    problemas = models.TextField(null=True, blank=True)
    observaciones = models.TextField(null=True, blank=True)
    ccd_serie = models.ForeignKey("CcdSerie", models.DO_NOTHING, null=True, blank=True, db_column="ccd_serie_id")
    ccd_subserie = models.ForeignKey("CcdSubserie", models.DO_NOTHING, null=True, blank=True, db_column="ccd_subserie_id")

    class Meta(Base.Meta):
        db_table = "encuesta_unidad"


class EncuestaUnidadTipo(Base):
    pk = models.CompositePrimaryKey("encuesta_unidad_id", "orden")
    empresa = models.ForeignKey(Empresa, models.DO_NOTHING, db_column="empresa_id")
    encuesta_unidad = models.ForeignKey(EncuestaUnidad, models.DO_NOTHING, db_column="encuesta_unidad_id", related_name="tipos")
    orden = models.IntegerField()
    nombre_tipo = models.TextField()
    tipo_documental = models.ForeignKey(TipoDocumental, models.DO_NOTHING, null=True, blank=True, db_column="tipo_documental_id")

    class Meta(Base.Meta):
        db_table = "encuesta_unidad_tipo"


class CcdVersion(Base):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4)
    empresa = models.ForeignKey(Empresa, models.DO_NOTHING, db_column="empresa_id")
    periodo = models.ForeignKey(PeriodoOrganico, models.DO_NOTHING, db_column="periodo_id")
    version = models.IntegerField()
    estado = models.TextField(default="BORRADOR")
    acta = models.ForeignKey(Acta, models.DO_NOTHING, null=True, db_column="acta_id")
    vigente_desde = models.DateField(null=True)
    vigente_hasta = models.DateField(null=True)

    class Meta(Base.Meta):
        db_table = "ccd_version"


class CcdSerie(Base):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4)
    empresa = models.ForeignKey(Empresa, models.DO_NOTHING, db_column="empresa_id")
    ccd_version = models.ForeignKey(CcdVersion, models.DO_NOTHING, db_column="ccd_version_id", related_name="series")
    dependencia = models.ForeignKey(Dependencia, models.DO_NOTHING, db_column="dependencia_id")
    codigo = models.TextField()
    nombre = models.TextField()
    es_ddhh = models.BooleanField(default=False)

    class Meta(Base.Meta):
        db_table = "ccd_serie"


class CcdSubserie(Base):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4)
    empresa = models.ForeignKey(Empresa, models.DO_NOTHING, db_column="empresa_id")
    serie = models.ForeignKey(CcdSerie, models.DO_NOTHING, db_column="serie_id", related_name="subseries")
    codigo = models.TextField()
    nombre = models.TextField()

    class Meta(Base.Meta):
        db_table = "ccd_subserie"


class TrdVersion(Base):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4)
    empresa = models.ForeignKey(Empresa, models.DO_NOTHING, db_column="empresa_id")
    tipo = models.TextField()
    ccd_version = models.ForeignKey(CcdVersion, models.DO_NOTHING, db_column="ccd_version_id")
    version = models.IntegerField()
    estado = models.TextField(default="BORRADOR")
    memoria_descriptiva_uri = models.TextField(null=True)
    justificacion_cambios = models.TextField(null=True)
    acta = models.ForeignKey(Acta, models.DO_NOTHING, null=True, db_column="acta_id")
    fecha_aprobacion = models.DateField(null=True)
    fecha_convalidacion = models.DateField(null=True)
    vigente_desde = models.DateField(null=True)
    vigente_hasta = models.DateField(null=True)

    class Meta(Base.Meta):
        db_table = "trd_version"


class TrdRegla(Base):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4)
    empresa = models.ForeignKey(Empresa, models.DO_NOTHING, db_column="empresa_id")
    trd_version = models.ForeignKey(TrdVersion, models.DO_NOTHING, db_column="trd_version_id", related_name="reglas")
    serie = models.ForeignKey(CcdSerie, models.DO_NOTHING, db_column="serie_id")
    subserie = models.ForeignKey(CcdSubserie, models.DO_NOTHING, null=True, db_column="subserie_id")
    retencion_gestion_anios = models.SmallIntegerField(null=True)
    retencion_central_anios = models.SmallIntegerField()
    disposicion = models.CharField(max_length=2)
    reproduccion_tecnica = models.TextField(default="NINGUNA")
    serie_ddhh = models.BooleanField(default=False)
    evento_cierre = models.TextField()
    valor_informativo = models.TextField()
    sustento_valoracion = models.TextField()
    seleccion_criterio = models.TextField(null=True)
    seleccion_porcentaje = models.DecimalField(max_digits=5, decimal_places=2, null=True)
    eliminacion_dependencia = models.ForeignKey(
        Dependencia, models.DO_NOTHING, null=True, db_column="eliminacion_dependencia_id", related_name="+"
    )
    eliminacion_metodo = models.TextField(null=True)
    nota_reproduccion_en_e = models.TextField(null=True)

    class Meta(Base.Meta):
        db_table = "trd_regla"


class TrdReglaTipo(Base):
    pk = models.CompositePrimaryKey("trd_regla_id", "orden")
    empresa = models.ForeignKey(Empresa, models.DO_NOTHING, db_column="empresa_id")
    trd_regla = models.ForeignKey(TrdRegla, models.DO_NOTHING, db_column="trd_regla_id", related_name="tipos")
    orden = models.IntegerField()
    tipo_documental = models.ForeignKey(TipoDocumental, models.DO_NOTHING, db_column="tipo_documental_id")
    soporte = models.TextField()
    extension = models.TextField(null=True)

    class Meta(Base.Meta):
        db_table = "trd_regla_tipo"
