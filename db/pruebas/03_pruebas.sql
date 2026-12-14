SET search_path = sgd, public;
\echo '== 1. Validador sobre la TRD borrador =='
SELECT severidad, regla, referencia FROM fn_validar_trd('00000000-0000-0000-0000-000000007201') ORDER BY 1,2;

\echo '== 2. Aprobar con errores debe fallar =='
DO $$ BEGIN
  PERFORM fn_aprobar_trd('00000000-0000-0000-0000-000000007201','00000000-0000-0000-0000-00000000ac02','2027-01-01');
  RAISE NOTICE 'FALLO: aprobó con errores';
EXCEPTION WHEN others THEN RAISE NOTICE 'OK bloqueado: %', SQLERRM; END $$;

\echo '== 3. Regla con S sin criterio debe fallar (CHECK) =='
DO $$ BEGIN
  UPDATE trd_regla SET seleccion_criterio = NULL WHERE id = '00000000-0000-0000-0000-000000020001';
  RAISE NOTICE 'FALLO';
EXCEPTION WHEN check_violation THEN RAISE NOTICE 'OK: %', SQLERRM; END $$;

\echo '== 4. Corregir errores y aprobar =='
UPDATE trd_regla SET sustento_valoracion =
  'Valor administrativo y legal mientras dura la gestión; valor histórico permanente porque documenta las decisiones estratégicas de la empresa, su evolución y su gobierno corporativo.'
 WHERE id = '00000000-0000-0000-0000-000000020002';
INSERT INTO trd_regla_tipo VALUES ('00000000-0000-0000-0000-0000000000e1','00000000-0000-0000-0000-000000020002',1,'00000000-0000-0000-0000-000000007004','ELECTRONICO','PDF/A');
UPDATE trd_version SET memoria_descriptiva_uri = 's3://sgd/e1/memoria_trd_v1.pdf' WHERE id = '00000000-0000-0000-0000-000000007201';
SELECT severidad, regla, referencia FROM fn_validar_trd('00000000-0000-0000-0000-000000007201') ORDER BY 1,2;
SELECT fn_aprobar_trd('00000000-0000-0000-0000-000000007201','00000000-0000-0000-0000-00000000ac02','2027-01-01');
SELECT version, estado, fecha_aprobacion, vigente_desde FROM trd_version;

\echo '== 5. TRD vigente es inmutable =='
DO $$ BEGIN
  UPDATE trd_regla SET retencion_central_anios = 1 WHERE id = '00000000-0000-0000-0000-000000020001';
  RAISE NOTICE 'FALLO';
EXCEPTION WHEN others THEN RAISE NOTICE 'OK: %', SQLERRM; END $$;

\echo '== 6. Exportación formato oficial =='
SELECT codigo, serie, subserie, archivo_gestion AS ag, archivo_central AS ac, ct, s, e, reproduccion AS rep
FROM v_trd_formato_oficial ORDER BY codigo;

\echo '== 7. RLS: archivista de Logística no ve la Distribuidora; líder del grupo sí =='
SET ROLE sgd_app;
BEGIN; SET LOCAL app.usuario_id = '00000000-0000-0000-0000-000000000092';
SELECT 'archivista' AS usuario, count(*) AS dependencias_visibles FROM dependencia; 
SELECT count(*) AS empresas_visibles FROM empresa;
COMMIT;
BEGIN; SET LOCAL app.usuario_id = '00000000-0000-0000-0000-000000000091';
SELECT 'lider_grupo' AS usuario, count(*) AS dependencias_visibles FROM dependencia;
SELECT count(*) AS empresas_visibles FROM empresa;
COMMIT;
BEGIN; SET LOCAL app.usuario_id = '00000000-0000-0000-0000-000000000092';
DO $$ BEGIN
  INSERT INTO sgd.dependencia (empresa_id, periodo_id, codigo, nombre, nivel)
  VALUES ('00000000-0000-0000-0000-0000000000e1','00000000-0000-0000-0000-00000000b001','900','Intrusa','SECCION');
  RAISE NOTICE 'FALLO: escribió en otra empresa';
EXCEPTION WHEN others THEN RAISE NOTICE 'OK bloqueado: %', SQLERRM; END $$;
COMMIT;
RESET ROLE;

\echo '== 8. Auditoría encadenada e inmutable =='
SELECT count(*) AS eventos, bool_and(ok) AS cadena_integra FROM fn_verificar_auditoria();
DO $$ BEGIN
  DELETE FROM evento_auditoria WHERE id = 1; RAISE NOTICE 'FALLO';
EXCEPTION WHEN others THEN RAISE NOTICE 'OK: %', SQLERRM; END $$;
