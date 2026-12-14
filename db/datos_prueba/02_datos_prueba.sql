-- =====================================================================
-- Datos de prueba: un grupo empresarial con dos subsidiarias.
-- Ejecutar como dueño del esquema después de 01_esquema_levantamiento.sql
-- =====================================================================
SET search_path = sgd, public;

INSERT INTO grupo_empresarial (id, nombre, nit) VALUES
  ('00000000-0000-0000-0000-0000000000a1', 'Grupo Ejemplo S.A.S.', '900000001');

INSERT INTO empresa (id, grupo_id, codigo_fondo, razon_social, nit, sigla) VALUES
  ('00000000-0000-0000-0000-0000000000e1', '00000000-0000-0000-0000-0000000000a1', 'CO-900000002', 'Distribuidora Ejemplo S.A.S.', '900000002', 'DIEJ'),
  ('00000000-0000-0000-0000-0000000000e2', '00000000-0000-0000-0000-0000000000a1', 'CO-900000003', 'Logística Ejemplo S.A.S.',     '900000003', 'LOEJ');

INSERT INTO usuario (id, email, nombre) VALUES
  ('00000000-0000-0000-0000-000000000091', 'lider.gd@grupo.co',   'Líder GD del grupo'),
  ('00000000-0000-0000-0000-000000000092', 'archivo@logistica.co','Archivista de Logística');
-- El líder del grupo ve ambas empresas; el archivista solo Logística
INSERT INTO usuario_empresa_rol (usuario_id, empresa_id, rol) VALUES
  ('00000000-0000-0000-0000-000000000091', '00000000-0000-0000-0000-0000000000e1', 'LIDER_GD'),
  ('00000000-0000-0000-0000-000000000091', '00000000-0000-0000-0000-0000000000e2', 'LIDER_GD'),
  ('00000000-0000-0000-0000-000000000092', '00000000-0000-0000-0000-0000000000e2', 'LIDER_GD');

-- Estructura de la Distribuidora
INSERT INTO acto_soporte (id, empresa_id, tipo, numero, fecha, descripcion) VALUES
  ('00000000-0000-0000-0000-00000000a001', '00000000-0000-0000-0000-0000000000e1', 'ACTA_JUNTA', '12', '2024-03-01', 'Aprueba estructura organizacional');
INSERT INTO periodo_organico (id, empresa_id, nombre, fecha_inicio, acto_id) VALUES
  ('00000000-0000-0000-0000-00000000b001', '00000000-0000-0000-0000-0000000000e1', 'Estructura 2024', '2024-03-01', '00000000-0000-0000-0000-00000000a001');
INSERT INTO dependencia (id, empresa_id, periodo_id, codigo, nombre, nivel, acto_creacion_id) VALUES
  ('00000000-0000-0000-0000-00000000d100', '00000000-0000-0000-0000-0000000000e1', '00000000-0000-0000-0000-00000000b001', '100', 'Gerencia General',    'SECCION', '00000000-0000-0000-0000-00000000a001'),
  ('00000000-0000-0000-0000-00000000d300', '00000000-0000-0000-0000-0000000000e1', '00000000-0000-0000-0000-00000000b001', '300', 'Gerencia Financiera', 'SECCION', '00000000-0000-0000-0000-00000000a001');

INSERT INTO comite (id, empresa_id, acto_creacion_id) VALUES
  ('00000000-0000-0000-0000-00000000c001', '00000000-0000-0000-0000-0000000000e1', '00000000-0000-0000-0000-00000000a001');
INSERT INTO acta (id, empresa_id, comite_id, tipo, numero, fecha) VALUES
  ('00000000-0000-0000-0000-00000000ac01', '00000000-0000-0000-0000-0000000000e1', '00000000-0000-0000-0000-00000000c001', 'APROBACION_CCD', '01-2026', '2026-12-01'),
  ('00000000-0000-0000-0000-00000000ac02', '00000000-0000-0000-0000-0000000000e1', '00000000-0000-0000-0000-00000000c001', 'APROBACION_TRD', '02-2026', '2026-12-10');

-- Catálogos del grupo
INSERT INTO norma (id, grupo_id, tipo, numero, anio, articulos, titulo) VALUES
  ('00000000-0000-0000-0000-00000000f001', '00000000-0000-0000-0000-0000000000a1', 'Ley', '962', 2005, 'Art. 28', 'Racionalización de la conservación de libros y papeles de comercio');
INSERT INTO tipo_documental (id, grupo_id, nombre) VALUES
  ('00000000-0000-0000-0000-000000007001', '00000000-0000-0000-0000-0000000000a1', 'Solicitud'),
  ('00000000-0000-0000-0000-000000007002', '00000000-0000-0000-0000-0000000000a1', 'Contrato'),
  ('00000000-0000-0000-0000-000000007003', '00000000-0000-0000-0000-0000000000a1', 'Acta de liquidación'),
  ('00000000-0000-0000-0000-000000007004', '00000000-0000-0000-0000-0000000000a1', 'Acta');

-- CCD (aprobado) y TRD en borrador
INSERT INTO ccd_version (id, empresa_id, periodo_id, version) VALUES
  ('00000000-0000-0000-0000-00000000cc01', '00000000-0000-0000-0000-0000000000e1', '00000000-0000-0000-0000-00000000b001', 1);
INSERT INTO ccd_serie (id, empresa_id, ccd_version_id, dependencia_id, codigo, nombre) VALUES
  ('00000000-0000-0000-0000-000000005101', '00000000-0000-0000-0000-0000000000e1', '00000000-0000-0000-0000-00000000cc01', '00000000-0000-0000-0000-00000000d100', '100.2',  'ACTAS'),
  ('00000000-0000-0000-0000-000000005301', '00000000-0000-0000-0000-0000000000e1', '00000000-0000-0000-0000-00000000cc01', '00000000-0000-0000-0000-00000000d300', '300.10', 'CONTRATOS');
INSERT INTO ccd_subserie (id, empresa_id, serie_id, codigo, nombre) VALUES
  ('00000000-0000-0000-0000-000000005511', '00000000-0000-0000-0000-0000000000e1', '00000000-0000-0000-0000-000000005101', '100.2.5',   'Actas de Junta Directiva'),
  ('00000000-0000-0000-0000-000000005531', '00000000-0000-0000-0000-0000000000e1', '00000000-0000-0000-0000-000000005301', '300.10.05', 'Contratos de Compraventa');
UPDATE ccd_version SET estado = 'VIGENTE', acta_id = '00000000-0000-0000-0000-00000000ac01', vigente_desde = '2026-12-01'
 WHERE id = '00000000-0000-0000-0000-00000000cc01';

INSERT INTO trd_version (id, empresa_id, tipo, ccd_version_id, version) VALUES
  ('00000000-0000-0000-0000-000000007201', '00000000-0000-0000-0000-0000000000e1', 'TRD', '00000000-0000-0000-0000-00000000cc01', 1);

INSERT INTO trd_regla (id, empresa_id, trd_version_id, serie_id, subserie_id, retencion_gestion_anios, retencion_central_anios,
                       disposicion, reproduccion_tecnica, evento_cierre, valor_informativo, sustento_valoracion,
                       seleccion_criterio, seleccion_porcentaje, eliminacion_dependencia_id, eliminacion_metodo) VALUES
  ('00000000-0000-0000-0000-000000020001', '00000000-0000-0000-0000-0000000000e1', '00000000-0000-0000-0000-000000007201',
   '00000000-0000-0000-0000-000000005301', '00000000-0000-0000-0000-000000005531', 2, 8, 'S', 'DIGITALIZACION',
   'Fecha del acta de liquidación del contrato',
   'Adquisiciones de bienes: partes, objeto, valor, garantías y ejecución',
   'Valor contractual y contable durante la retención (10 años, Ley 962/2005 art. 28). Se conserva una muestra como evidencia de la política de compras de la empresa.',
   'Cuantía: se conservan los contratos de mayor valor de cada año', 10, NULL, NULL),
  ('00000000-0000-0000-0000-000000020002', '00000000-0000-0000-0000-0000000000e1', '00000000-0000-0000-0000-000000007201',
   '00000000-0000-0000-0000-000000005101', '00000000-0000-0000-0000-000000005511', 3, 7, 'CT', 'DIGITALIZACION',
   'Fin del año calendario de las sesiones',
   'Decisiones de la Junta Directiva sobre la dirección de la empresa',
   'Se conserva totalmente por ser importante.',   -- sustento genérico: el validador debe rechazarlo
   NULL, NULL, NULL, NULL);

INSERT INTO trd_regla_tipo (empresa_id, trd_regla_id, orden, tipo_documental_id, soporte, extension) VALUES
  ('00000000-0000-0000-0000-0000000000e1', '00000000-0000-0000-0000-000000020001', 1, '00000000-0000-0000-0000-000000007001', 'ELECTRONICO', 'PDF/A'),
  ('00000000-0000-0000-0000-0000000000e1', '00000000-0000-0000-0000-000000020001', 2, '00000000-0000-0000-0000-000000007002', 'ELECTRONICO', 'PDF/A'),
  ('00000000-0000-0000-0000-0000000000e1', '00000000-0000-0000-0000-000000020001', 3, '00000000-0000-0000-0000-000000007003', 'PAPEL', NULL);
INSERT INTO trd_regla_norma VALUES ('00000000-0000-0000-0000-000000020001', '00000000-0000-0000-0000-00000000f001', 'Conservación 10 años');
