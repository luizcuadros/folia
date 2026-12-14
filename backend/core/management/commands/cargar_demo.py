"""Carga el grupo ficticio "Grupo Ceiba" para demostración y pruebas.

    python manage.py cargar_demo

Todos los tiempos de retención son FICTICIOS: sirven para probar el flujo,
no como referencia legal. La TRD queda en borrador con dos errores a
propósito (una serie sin tipos documentales y sin memoria descriptiva)
para mostrar el validador.
"""
import os
from datetime import date

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import connection, transaction

from core import models as m

NOTA = " [Tiempos ficticios de demostración: validar con jurídica y contabilidad.]"

# (código, nombre, código padre, produce documentos)
DEPENDENCIAS_ALIMENTOS = [
    ("100", "Gerencia General", None, True),
    ("110", "Oficina Jurídica", "100", True),
    ("200", "Gerencia Financiera", "100", False),
    ("210", "Contabilidad", "200", True),
    ("220", "Tesorería", "200", True),
    ("300", "Talento Humano", "100", True),
    ("400", "Gerencia Comercial", "100", True),
    ("500", "Compras", "100", True),
    ("600", "Aseguramiento de Calidad", "100", True),
]

# Serie: (dependencia, código, nombre, subseries[(código, nombre)])
SERIES_ALIMENTOS = [
    ("100", "100.02", "ACTAS", [("100.02.01", "Actas de Asamblea de Accionistas"), ("100.02.02", "Actas de Junta Directiva")]),
    ("100", "100.10", "INFORMES", [("100.10.01", "Informes de Gestión")]),
    ("110", "110.05", "CONTRATOS", [("110.05.01", "Contratos de Compraventa"), ("110.05.02", "Contratos de Prestación de Servicios")]),
    ("110", "110.20", "PROCESOS JUDICIALES", []),
    ("210", "210.05", "COMPROBANTES CONTABLES", [("210.05.01", "Comprobantes de Egreso"), ("210.05.02", "Comprobantes de Ingreso")]),
    ("210", "210.10", "LIBROS CONTABLES", []),
    ("220", "220.05", "CONCILIACIONES BANCARIAS", []),
    ("300", "300.15", "HISTORIAS LABORALES", []),
    ("300", "300.20", "NÓMINA", []),
    ("400", "400.10", "FACTURAS DE VENTA", [("400.10.01", "Facturas Electrónicas de Venta")]),
    ("400", "400.25", "PETICIONES, QUEJAS, RECLAMOS Y SUGERENCIAS", []),
    ("500", "500.10", "ÓRDENES DE COMPRA", []),
    ("600", "600.15", "REGISTROS SANITARIOS", []),
]

# código → (gestión, central, disposición, reproducción, cierre, valor informativo, sustento, tipos, extra)
REGLAS = {
    "100.02.01": (2, 18, "CT", "DIGITALIZACION", "Fin del año calendario de las sesiones",
                  "Decisiones del máximo órgano social: estados financieros, utilidades, reformas y nombramientos",
                  "Valor legal y societario mientras dura la retención; valor histórico permanente porque evidencia el gobierno corporativo y la evolución de la empresa.",
                  ["Convocatoria", "Acta", "Lista de asistencia"], {}),
    "100.02.02": (2, 18, "CT", "DIGITALIZACION", "Fin del año calendario de las sesiones",
                  "Decisiones de la Junta Directiva sobre estrategia, presupuesto y control",
                  "Valor administrativo durante la gestión; valor histórico porque documenta las decisiones estratégicas y la dirección de la empresa.",
                  ["Convocatoria", "Acta", "Presentación"], {}),
    "100.10.01": (2, 8, "S", "NINGUNA", "Presentación del informe a la Asamblea",
                  "Resultados anuales de gestión de la empresa",
                  "Valor administrativo para seguimiento de metas; se conserva una muestra como testimonio de la evolución del negocio.",
                  ["Informe"], {"seleccion_criterio": "Cronológico: se conservan los informes de cierre de cada quinquenio", "seleccion_porcentaje": 20}),
    "110.05.01": (2, 8, "S", "DIGITALIZACION", "Fecha del acta de liquidación del contrato",
                  "Adquisición de bienes: partes, objeto, valor, garantías y ejecución",
                  "Valor contractual y contable durante la retención; se conserva una muestra como evidencia de la política de compras.",
                  ["Solicitud", "Cotización", "Contrato", "Póliza", "Acta de liquidación"],
                  {"seleccion_criterio": "Cuantía: se conservan los contratos de mayor valor de cada año", "seleccion_porcentaje": 10}),
    "110.05.02": (2, 8, "E", "NINGUNA", "Fecha del acta de liquidación del contrato",
                  "Servicios contratados con terceros: objeto, valor y cumplimiento",
                  "Agotada la prescripción de acciones contractuales no adquiere valor histórico; la información relevante queda en los informes de gestión.",
                  ["Contrato", "Póliza", "Informe de supervisión", "Acta de liquidación"],
                  {"eliminacion": ("110", "Destrucción por picado y borrado seguro certificado")}),
    "110.20": (2, 10, "S", "NINGUNA", "Ejecutoria de la sentencia o terminación del proceso",
               "Defensa judicial de la empresa: demandas, actuaciones y fallos",
               "Valor legal mientras haya acciones posibles; se conservan los procesos que fijaron precedentes para la empresa.",
               ["Demanda", "Poder", "Contestación", "Sentencia"],
               {"seleccion_criterio": "Temático: procesos con fallo que modificó políticas internas", "seleccion_porcentaje": 10}),
    "210.05.01": (2, 8, "E", "NINGUNA", "Cierre del periodo contable anual",
                  "Soportes de pagos realizados por la empresa",
                  "Valor contable y fiscal durante el término legal de conservación de papeles del comerciante; no adquiere valor histórico.",
                  ["Comprobante de egreso", "Factura de proveedor"],
                  {"eliminacion": ("210", "Destrucción por picado y borrado seguro certificado")}),
    "210.05.02": (2, 8, "E", "NINGUNA", "Cierre del periodo contable anual",
                  "Soportes de recaudos recibidos por la empresa",
                  "Valor contable y fiscal durante el término legal de conservación de papeles del comerciante; no adquiere valor histórico.",
                  ["Comprobante de ingreso", "Consignación"],
                  {"eliminacion": ("210", "Destrucción por picado y borrado seguro certificado")}),
    "210.10": (2, 8, "CT", "DIGITALIZACION", "Cierre del periodo contable anual",
               "Libros oficiales de contabilidad: diario, mayor e inventarios y balances",
               "Valor contable y legal; se conservan totalmente porque sintetizan la historia financiera de la empresa.",
               ["Libro diario", "Libro mayor", "Libro de inventarios y balances"], {}),
    "220.05": (2, 8, "E", "NINGUNA", "Fin del mes conciliado",
               "Conciliación entre extractos bancarios y libros",
               "Valor contable durante la retención; la información queda consolidada en los libros contables, que son de conservación total.",
               ["Extracto bancario", "Conciliación bancaria"],
               {"eliminacion": ("220", "Destrucción por picado y borrado seguro certificado")}),
    "300.15": (3, 77, "S", "DIGITALIZACION", "Retiro del trabajador",
               "Vinculación, desarrollo y retiro de cada trabajador",
               "Valor laboral y prestacional por la imprescriptibilidad de derechos pensionales; se conserva una muestra para la historia de la empresa.",
               ["Hoja de vida", "Contrato laboral", "Afiliaciones", "Liquidación"],
               {"seleccion_criterio": "Alfabético: se conservan los trabajadores cuyo apellido inicia por la letra A", "seleccion_porcentaje": 5}),
    "300.20": (2, 78, "S", "DIGITALIZACION", "Cierre del año de nómina",
               "Pagos salariales y prestacionales de los trabajadores",
               "Valor laboral para reconstruir tiempos y salarios con fines pensionales; muestra cronológica para la historia institucional.",
               ["Nómina", "Planilla de aportes"],
               {"seleccion_criterio": "Cronológico: se conserva la nómina de diciembre de cada año", "seleccion_porcentaje": 8}),
    "400.10.01": (2, 8, "E", "NINGUNA", "Cierre del periodo contable anual",
                  "Ventas facturadas electrónicamente ante la DIAN",
                  "Valor contable y fiscal durante el término legal; la información de ventas queda en los libros contables y en la DIAN.",
                  ["Factura electrónica de venta", "Representación gráfica"],
                  {"eliminacion": ("400", "Borrado seguro certificado")}),
    # Sin tipos documentales a propósito: el validador debe detectarlo (R7).
    "400.25": (2, 3, "E", "NINGUNA", "Respuesta de fondo al peticionario",
               "Solicitudes de clientes y su respuesta",
               "Valor administrativo para el servicio al cliente durante la retención; las estadísticas quedan en los informes de gestión.",
               [], {"eliminacion": ("400", "Borrado seguro certificado")}),
    "500.10": (2, 8, "E", "NINGUNA", "Recepción a satisfacción y pago",
               "Pedidos a proveedores: cantidades, precios y entregas",
               "Valor contable durante la retención; la información relevante queda en comprobantes y contratos.",
               ["Requisición", "Orden de compra", "Remisión"],
               {"eliminacion": ("500", "Destrucción por picado y borrado seguro certificado")}),
    "600.15": (2, 10, "CT", "DIGITALIZACION", "Vencimiento del registro sanitario",
               "Registros sanitarios de los productos ante el INVIMA",
               "Valor legal sanitario; valor histórico porque documenta el portafolio de productos de la empresa a lo largo del tiempo.",
               ["Solicitud de registro", "Resolución INVIMA", "Ficha técnica"], {}),
}

USUARIOS = [
    ("lider@ceiba.demo", "Líder de gestión documental del grupo", [("alimentos", "LIDER_GD"), ("logistica", "LIDER_GD")]),
    ("comite@ceiba.demo", "Secretario técnico del comité · Ceiba Alimentos", [("alimentos", "COMITE")]),
    ("archivo@ceibalogistica.demo", "Responsable de archivo · Ceiba Logística", [("logistica", "LIDER_GD")]),
]


class Command(BaseCommand):
    help = "Carga el grupo ficticio Grupo Ceiba (dos subsidiarias) para demostración."

    @transaction.atomic
    def handle(self, *args, **opts):
        if m.GrupoEmpresarial.objects.filter(nit="901000000").exists():
            self.stdout.write("Grupo Ceiba ya existe; no se carga de nuevo.")
            return
        clave = os.environ.get("FOLIA_DEMO_PASSWORD", "Folia-Demo-2026")
        grupo = m.GrupoEmpresarial.objects.create(nombre="Grupo Ceiba S.A.S.", nit="901000000")
        emp = {
            "alimentos": m.Empresa.objects.create(grupo=grupo, codigo_fondo="CO-901000001",
                                                  razon_social="Ceiba Alimentos S.A.S.", nit="901000001", sigla="CEIBA ALIM"),
            "logistica": m.Empresa.objects.create(grupo=grupo, codigo_fondo="CO-901000002",
                                                  razon_social="Ceiba Logística S.A.S.", nit="901000002", sigla="CEIBA LOG"),
        }

        # Usuarios (Django para el ingreso; sgd.usuario para el dominio)
        User = get_user_model()
        usuarios = {}
        for email, nombre, roles in USUARIOS:
            dj, _ = User.objects.get_or_create(username=email, defaults={"email": email, "first_name": nombre})
            dj.set_password(clave)
            dj.save()
            u = m.Usuario.objects.create(email=email, nombre=nombre)
            usuarios[email] = u
            with connection.cursor() as cur:
                for clave_emp, rol in roles:
                    cur.execute("INSERT INTO usuario_empresa_rol (usuario_id, empresa_id, rol) VALUES (%s, %s, %s)",
                                [u.id, emp[clave_emp].id, rol])

        # Catálogos del grupo
        normas = {
            "962": m.Norma.objects.create(grupo=grupo, tipo="Ley", numero="962", anio=2005, articulos="Art. 28",
                                          titulo="Conservación de libros y papeles del comerciante"),
            "594": m.Norma.objects.create(grupo=grupo, tipo="Ley", numero="594", anio=2000, titulo="Ley General de Archivos"),
            "1581": m.Norma.objects.create(grupo=grupo, tipo="Ley", numero="1581", anio=2012, titulo="Protección de datos personales"),
            "527": m.Norma.objects.create(grupo=grupo, tipo="Ley", numero="527", anio=1999, titulo="Mensajes de datos y firmas digitales"),
        }
        tipos = {}
        for nombres in [r[7] for r in REGLAS.values()]:
            for n in nombres:
                if n not in tipos:
                    tipos[n] = m.TipoDocumental.objects.create(grupo=grupo, nombre=n)

        a = self._estructura(emp["alimentos"], DEPENDENCIAS_ALIMENTOS, "Estructura vigente 2025")
        ccd = self._ccd(emp["alimentos"], a, SERIES_ALIMENTOS)
        trd = m.TrdVersion.objects.create(empresa=emp["alimentos"], tipo="TRD", ccd_version=ccd, version=1)
        self._reglas(emp["alimentos"], trd, a, tipos, normas)
        self._encuestas(emp["alimentos"], a, ccd, usuarios["lider@ceiba.demo"])

        # Logística: estructura pequeña y CCD en borrador
        self._estructura(emp["logistica"], [
            ("100", "Gerencia General", None, True),
            ("200", "Operaciones Logísticas", "100", True),
        ], "Estructura vigente 2025", aprobar=False)
        self.stdout.write(self.style.SUCCESS(
            f"Grupo Ceiba cargado. Usuarios: {', '.join(e for e, _, _ in USUARIOS)} · contraseña: {clave}"))

    def _estructura(self, empresa, deps, nombre_periodo, aprobar=True):
        acto = m.ActoSoporte.objects.create(empresa=empresa, tipo="ACTA_JUNTA", numero="15", fecha=date(2025, 1, 20),
                                            descripcion="Aprueba la estructura organizacional y el manual de funciones")
        periodo = m.PeriodoOrganico.objects.create(empresa=empresa, nombre=nombre_periodo,
                                                   fecha_inicio=date(2025, 1, 20), acto=acto)
        creadas = {}
        for cod, nom, padre, produce in deps:
            creadas[cod] = m.Dependencia.objects.create(
                empresa=empresa, periodo=periodo, padre=creadas.get(padre), codigo=cod, nombre=nom,
                nivel="SECCION" if padre in (None, "100") else "SUBSECCION", acto_creacion=acto,
                produce_documentos=produce,
                justificacion_no_produce=None if produce else "Sus documentos se producen y archivan en sus subsecciones.",
            )
        comite = m.Comite.objects.create(empresa=empresa, nombre="Comité de Archivo", acto_creacion=acto)
        actas = {
            "ccd": m.Acta.objects.create(empresa=empresa, comite=comite, tipo="APROBACION_CCD", numero="01-2026", fecha=date(2026, 12, 1)),
            "trd": m.Acta.objects.create(empresa=empresa, comite=comite, tipo="APROBACION_TRD", numero="02-2026", fecha=date(2026, 12, 10)),
        }
        ccd = m.CcdVersion.objects.create(empresa=empresa, periodo=periodo, version=1)
        return {"periodo": periodo, "deps": creadas, "actas": actas, "ccd_borrador": ccd, "aprobar": aprobar}

    def _ccd(self, empresa, est, series):
        ccd = est["ccd_borrador"]
        for dep, cod, nom, subs in series:
            se = m.CcdSerie.objects.create(empresa=empresa, ccd_version=ccd, dependencia=est["deps"][dep], codigo=cod, nombre=nom)
            for scod, snom in subs:
                m.CcdSubserie.objects.create(empresa=empresa, serie=se, codigo=scod, nombre=snom)
        m.CcdVersion.objects.filter(id=ccd.id).update(estado="VIGENTE", acta=est["actas"]["ccd"], vigente_desde=date(2026, 12, 1))
        ccd.refresh_from_db()
        return ccd

    def _encuestas(self, empresa, est, ccd, encuestador):
        """Dos encuestas validadas y una en curso (Talento Humano), como en el diseño."""
        series = {x.codigo: x for x in m.CcdSerie.objects.filter(ccd_version=ccd)}
        plan = [
            ("110", "VALIDADA_JEFE", [("Contratos", "110.05", ["Solicitud", "Contrato", "Póliza", "Acta de liquidación"])]),
            ("210", "VALIDADA_JEFE", [("Comprobantes contables", "210.05", ["Comprobante de egreso", "Factura de proveedor"]),
                                      ("Libros contables", "210.10", ["Libro diario", "Libro mayor"])]),
            ("300", "BORRADOR", [("Historias laborales", "300.15", ["Hoja de vida", "Contrato laboral", "Afiliaciones", "Liquidación"]),
                                 ("Nómina", "300.20", ["Nómina", "Planilla de aportes"])]),
        ]
        for dep, estado, unidades in plan:
            enc = m.EncuestaOficina.objects.create(
                empresa=empresa, dependencia=est["deps"][dep], fecha=date(2026, 12, 3), encuestador=encuestador,
                funciones="Funciones según el manual de funciones aprobado en el acta de junta 15.",
                realiza_seleccion_descarte=False, sistema_organizacion="Por asunto y orden cronológico",
                volumen_anual_metros=2, estado=estado, validada_por=encuestador if estado != "BORRADOR" else None)
            for nombre, serie, tdocs in unidades:
                u = m.EncuestaUnidad.objects.create(
                    empresa=empresa, encuesta_oficina=enc, nombre_unidad=nombre, soporte=["PAPEL", "ELECTRONICO"],
                    formato="EXPEDIENTE", ordenacion="CRONOLOGICA", periodicidad="MENSUAL", ccd_serie=series[serie],
                    retencion_actual="Mientras dura el trámite", consultan=["MISMA_OFICINA"])
                for i, t in enumerate(tdocs, start=1):
                    m.EncuestaUnidadTipo.objects.create(empresa=empresa, encuesta_unidad=u, orden=i, nombre_tipo=t)

    def _reglas(self, empresa, trd, est, tipos, normas):
        series = {x.codigo: x for x in m.CcdSerie.objects.filter(ccd_version=trd.ccd_version)}
        subseries = {x.codigo: x for x in m.CcdSubserie.objects.filter(serie__ccd_version=trd.ccd_version)}
        for cod, (g, c, disp, rep, cierre, valor, sustento, tdocs, extra) in REGLAS.items():
            sub = subseries.get(cod)
            serie = sub.serie if sub else series[cod]
            elim = extra.get("eliminacion")
            regla = m.TrdRegla.objects.create(
                empresa=empresa, trd_version=trd, serie=serie, subserie=sub,
                retencion_gestion_anios=g, retencion_central_anios=c, disposicion=disp, reproduccion_tecnica=rep,
                evento_cierre=cierre, valor_informativo=valor, sustento_valoracion=sustento + NOTA,
                seleccion_criterio=extra.get("seleccion_criterio"), seleccion_porcentaje=extra.get("seleccion_porcentaje"),
                eliminacion_dependencia=est["deps"][elim[0]] if elim else None,
                eliminacion_metodo=elim[1] if elim else None,
            )
            for i, nombre in enumerate(tdocs, start=1):
                m.TrdReglaTipo.objects.create(empresa=empresa, trd_regla=regla, orden=i, tipo_documental=tipos[nombre],
                                              soporte="ELECTRONICO", extension="PDF/A")
            if serie.dependencia.codigo in ("210", "220", "400", "500") or cod.startswith("110.05"):
                with connection.cursor() as cur:
                    cur.execute("INSERT INTO trd_regla_norma (trd_regla_id, norma_id, observacion) VALUES (%s, %s, %s)",
                                [regla.id, normas["962"].id, "Conservación de papeles del comerciante"])
