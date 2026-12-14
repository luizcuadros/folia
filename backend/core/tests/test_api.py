"""Pruebas de punta a punta de la API sobre PostgreSQL (RLS, validador, aprobación, exportación)."""
from io import BytesIO

from django.core.management import call_command
from django.db import connection
from django.test import TransactionTestCase
from openpyxl import load_workbook
from rest_framework.test import APIClient

from core import models as m


class FlujoLevantamientoTest(TransactionTestCase):
    def setUp(self):
        # Django solo limpia sus tablas; las del esquema sgd se vacían aquí (menos el catálogo de roles).
        with connection.cursor() as cur:
            cur.execute("""SELECT string_agg(format('sgd.%I', tablename), ', ') FROM pg_tables
                           WHERE schemaname = 'sgd' AND tablename <> 'rol'""")
            cur.execute(f"TRUNCATE {cur.fetchone()[0]} CASCADE")
        call_command("cargar_demo", verbosity=0)
        self.alim = m.Empresa.objects.get(nit="901000001")
        self.log = m.Empresa.objects.get(nit="901000002")
        self.trd = m.TrdVersion.objects.get(empresa=self.alim)

    def cliente(self, email):
        c = APIClient()
        self.assertTrue(c.login(username=email, password="Folia-Demo-2026"))
        return c

    def test_yo_y_selector_de_subsidiaria(self):
        r = self.cliente("lider@ceiba.demo").get("/api/yo/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(r.json()["empresas"]), 2)
        r = self.cliente("archivo@ceibalogistica.demo").get("/api/yo/")
        self.assertEqual([e["razon_social"] for e in r.json()["empresas"]], ["Ceiba Logística S.A.S."])

    def test_aislamiento_entre_subsidiarias(self):
        c = self.cliente("archivo@ceibalogistica.demo")
        deps = c.get("/api/dependencias/").json()
        self.assertTrue(deps)
        self.assertTrue(all(d["empresa"] == str(self.log.id) for d in deps))
        # No ve la TRD de Alimentos ni puede escribir en Alimentos
        self.assertEqual(c.get(f"/api/trd/{self.trd.id}/").status_code, 404)
        periodo = m.PeriodoOrganico.objects.get(empresa=self.alim)
        r = c.post("/api/dependencias/", {"empresa": str(self.alim.id), "periodo": str(periodo.id),
                                          "codigo": "900", "nombre": "Intrusa", "nivel": "SECCION"}, format="json")
        self.assertIn(r.status_code, (400, 403))

    def test_validar_corregir_aprobar_y_exportar(self):
        c = self.cliente("lider@ceiba.demo")
        h = {"HTTP_X_EMPRESA_ID": str(self.alim.id)}
        v = c.get(f"/api/trd/{self.trd.id}/validar/", **h).json()
        reglas = {x["regla"] for x in v["hallazgos"] if x["severidad"] == "ERROR"}
        self.assertFalse(v["aprobable"])
        self.assertEqual(reglas, {"R7_SIN_TIPOS_DOCUMENTALES", "R10_SIN_MEMORIA"})

        acta = m.Acta.objects.get(empresa=self.alim, tipo="APROBACION_TRD")
        r = c.post(f"/api/trd/{self.trd.id}/aprobar/", {"acta": str(acta.id), "vigente_desde": "2027-01-01"}, format="json", **h)
        self.assertEqual(r.status_code, 400)
        self.assertIn("errores de validación", r.json()["error"])

        # Corregir: tipos documentales a PQRS y memoria descriptiva
        pqrs = m.TrdRegla.objects.get(trd_version=self.trd, serie__codigo="400.25")
        tipo = m.TipoDocumental.objects.get(nombre="Solicitud")
        r = c.patch(f"/api/trd-reglas/{pqrs.id}/", {"tipos": [
            {"orden": 1, "tipo_documental": str(tipo.id), "soporte": "ELECTRONICO", "extension": "PDF/A"}]}, format="json", **h)
        self.assertEqual(r.status_code, 200, r.content)
        r = c.patch(f"/api/trd/{self.trd.id}/", {"memoria_descriptiva_uri": "s3://folia/alimentos/memoria_trd_v1.pdf"}, format="json", **h)
        self.assertEqual(r.status_code, 200)
        self.assertTrue(c.get(f"/api/trd/{self.trd.id}/validar/", **h).json()["aprobable"])

        r = c.post(f"/api/trd/{self.trd.id}/aprobar/", {"acta": str(acta.id), "vigente_desde": "2027-01-01"}, format="json", **h)
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(r.json()["estado"], "VIGENTE")

        # Una TRD vigente no se puede modificar
        r = c.patch(f"/api/trd-reglas/{pqrs.id}/", {"retencion_central_anios": 1}, format="json", **h)
        self.assertEqual(r.status_code, 400)
        self.assertIn("Cree una nueva versión", r.json()["error"])

        # Exportación al formato oficial
        r = c.get(f"/api/trd/{self.trd.id}/exportar/", **h)
        self.assertEqual(r.status_code, 200, r.content)
        libro = load_workbook(BytesIO(r.content))
        self.assertIn("210", libro.sheetnames)
        hoja = libro["210"]
        self.assertEqual(hoja["B2"].value, "Ceiba Alimentos S.A.S.")
        self.assertEqual(hoja["A5"].value, "Código")

    def test_regla_invalida_por_check_del_agn(self):
        c = self.cliente("lider@ceiba.demo")
        regla = m.TrdRegla.objects.filter(trd_version=self.trd, disposicion="S").first()
        r = c.patch(f"/api/trd-reglas/{regla.id}/", {"seleccion_criterio": None}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_arbol_ccd(self):
        c = self.cliente("lider@ceiba.demo")
        r = c.get(f"/api/ccd/{self.trd.ccd_version_id}/arbol/").json()
        codigos = [d["codigo"] for d in r["dependencias"]]
        self.assertEqual(codigos, ["100", "110", "210", "220", "300", "400", "500", "600"])

    def test_sin_sesion_no_entra(self):
        self.assertEqual(APIClient().get("/api/dependencias/").status_code, 403)


class FrontendApiTest(FlujoLevantamientoTest):
    """Endpoints que usa la aplicación React."""

    def test_sesion_json_con_csrf(self):
        from django.test import Client
        c = Client(enforce_csrf_checks=True)
        r = c.get("/api/sesion/")
        self.assertFalse(r.json()["autenticado"])
        token = r.json()["csrf"]
        r = c.post("/api/sesion/", {"email": "lider@ceiba.demo", "password": "mala"}, content_type="application/json",
                   HTTP_X_CSRFTOKEN=token)
        self.assertEqual(r.status_code, 400)
        r = c.post("/api/sesion/", {"email": "lider@ceiba.demo", "password": "Folia-Demo-2026"},
                   content_type="application/json", HTTP_X_CSRFTOKEN=token)
        self.assertTrue(r.json()["autenticado"])
        self.assertEqual(r.json()["usuario"]["nombre"], "Líder de gestión documental del grupo")

    def test_resumen_y_bitacora_por_empresa(self):
        lider = self.cliente("lider@ceiba.demo").get("/api/resumen/").json()
        alim = next(e for e in lider["empresas"] if e["razon_social"].startswith("Ceiba Alimentos"))
        self.assertEqual((alim["series"], alim["trd"]["errores"], alim["encuestas_cerradas"]), (13, 2, 2))
        self.assertEqual(alim["fase"], 3)
        self.assertTrue(lider["bitacora_integra"])
        # La responsable de Logística modifica algo suyo y no ve eventos de Alimentos
        c = self.cliente("archivo@ceibalogistica.demo")
        dep = c.get("/api/dependencias/").json()[0]
        c.patch(f"/api/dependencias/{dep['id']}/", {"nombre": "Gerencia"}, format="json")
        r = c.get("/api/resumen/").json()
        self.assertEqual(len(r["empresas"]), 1)
        self.assertTrue(r["actividad"])
        self.assertTrue(all("Alimentos" not in a["texto"] for a in r["actividad"]))

    def test_encuesta_con_unidades_y_tipos(self):
        c = self.cliente("lider@ceiba.demo")
        h = {"HTTP_X_EMPRESA_ID": str(self.alim.id)}
        dep = m.Dependencia.objects.get(empresa=self.alim, codigo="500")
        r = c.post("/api/encuestas/", {"empresa": str(self.alim.id), "dependencia": str(dep.id), "fecha": "2026-12-14"},
                   format="json", **h)
        self.assertEqual(r.status_code, 201, r.content)
        enc = r.json()["id"]
        self.assertEqual(c.post(f"/api/encuestas/{enc}/cerrar/", **h).status_code, 400)
        r = c.post("/api/encuesta-unidades/", {
            "empresa": str(self.alim.id), "encuesta_oficina": enc, "nombre_unidad": "Órdenes de compra",
            "soporte": ["ELECTRONICO"], "formato": "EXPEDIENTE",
            "tipos": [{"orden": 1, "nombre_tipo": "Requisición"}, {"orden": 2, "nombre_tipo": "Orden de compra"}]},
            format="json", **h)
        self.assertEqual(r.status_code, 201, r.content)
        unidades = c.get(f"/api/encuesta-unidades/?encuesta={enc}", **h).json()
        self.assertEqual([t["nombre_tipo"] for t in unidades[0]["tipos"]], ["Requisición", "Orden de compra"])
        r = c.post(f"/api/encuestas/{enc}/cerrar/", **h)
        self.assertEqual(r.json()["estado"], "VALIDADA_JEFE")

    def test_reglas_con_nombres_y_filtro_por_version(self):
        c = self.cliente("lider@ceiba.demo")
        reglas = c.get(f"/api/trd-reglas/?trd_version={self.trd.id}").json()
        self.assertEqual(len(reglas), 16)
        pqrs = next(x for x in reglas if x["serie_codigo"] == "400.25")
        self.assertEqual((pqrs["dependencia_codigo"], pqrs["tipos"]), ("400", []))

    def test_spa_sin_compilar_o_compilada(self):
        r = self.client.get("/trd")
        self.assertIn(r.status_code, (200, 503))

    def test_no_reutiliza_resultados_entre_usuarios(self):
        """Regresión: el queryset de clase no debe entregar a un usuario lo que consultó otro."""
        self.assertEqual(len(self.cliente("lider@ceiba.demo").get("/api/dependencias/").json()), 11)
        deps = self.cliente("archivo@ceibalogistica.demo").get("/api/dependencias/").json()
        self.assertEqual({d["empresa"] for d in deps}, {str(self.log.id)})
