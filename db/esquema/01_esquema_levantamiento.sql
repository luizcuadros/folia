-- =====================================================================
-- SGD · Módulo 1: Levantamiento e instrumentos archivísticos
-- PostgreSQL 16
--
-- Modelo de despliegue:
--   * Una INSTANCIA (base de datos + almacenamiento propios) por cada venta.
--   * Dentro de la instancia: un cliente que puede ser una sola empresa
--     o un grupo empresarial con varias empresas (subsidiarias).
--   * Cada empresa es un FONDO documental independiente (principio de
--     procedencia): su propio CCD, su propia TRD y sus propios expedientes.
--   * El grupo solo comparte catálogos (tipos documentales, banco
--     terminológico de series y normograma) y usuarios.
--
-- Contenido: organización, comité y actas, normograma, encuesta de
-- unidad documental, CCD, TRD/TVD versionadas, TCA, validador de TRD
-- según la Guía de evaluación del AGN (2024), aprobación con acta,
-- auditoría encadenada y aislamiento por empresa con RLS.
-- =====================================================================

CREATE SCHEMA IF NOT EXISTS sgd;
SET search_path = sgd, public;

-- ---------------------------------------------------------------------
-- 0. Contexto de sesión
-- La aplicación ejecuta en cada transacción:
--   SET LOCAL app.usuario_id = '<uuid>';
-- ---------------------------------------------------------------------
CREATE OR REPLACE FUNCTION fn_usuario_actual() RETURNS uuid
LANGUAGE sql STABLE AS $$
  SELECT NULLIF(current_setting('app.usuario_id', true), '')::uuid
$$;

-- ---------------------------------------------------------------------
-- 1. Cliente: grupo empresarial (opcional) y empresas (= fondos)
-- ---------------------------------------------------------------------
CREATE TABLE grupo_empresarial (
  id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  nombre        text NOT NULL,
  nit           text UNIQUE,
  creado_en     timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE empresa (
  id                          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  grupo_id                    uuid REFERENCES grupo_empresarial(id),
  codigo_fondo                text NOT NULL UNIQUE,        -- p. ej. CO-900123456
  razon_social                text NOT NULL,
  nit                         text NOT NULL UNIQUE,
  sigla                       text,
  cumple_funciones_publicas   boolean NOT NULL DEFAULT false, -- si true: ruta pública (convalidación + RUSD)
  activa                      boolean NOT NULL DEFAULT true,
  creado_en                   timestamptz NOT NULL DEFAULT now()
);

-- Usuarios: únicos en la instancia; acceso por empresa vía roles.
CREATE TABLE usuario (
  id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  email         text NOT NULL UNIQUE,
  nombre        text NOT NULL,
  documento     text,
  activo        boolean NOT NULL DEFAULT true,
  creado_en     timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE rol (
  codigo        text PRIMARY KEY,
  descripcion   text NOT NULL
);
INSERT INTO rol VALUES
  ('ADMIN_SISTEMA',   'Parametrización técnica; sin acceso a contenido reservado por defecto'),
  ('LIDER_GD',        'Líder de gestión documental: CCD, TRD, TCA, transferencias y disposición'),
  ('COMITE',          'Miembro del comité de archivo: aprueba instrumentos y actas'),
  ('ENCUESTADOR',     'Aplica encuestas de unidad documental'),
  ('JEFE_DEPENDENCIA','Valida la encuesta y la TRD de su dependencia'),
  ('CONSULTA',        'Solo lectura'),
  ('AUDITOR',         'Lectura de auditoría e indicadores');

-- dependencia_id: opcional; limita el rol a una dependencia.
-- La FK compuesta hacia dependencia se agrega después de crear esa tabla.
CREATE TABLE usuario_empresa_rol (
  usuario_id     uuid NOT NULL REFERENCES usuario(id),
  empresa_id     uuid NOT NULL REFERENCES empresa(id),
  rol            text NOT NULL REFERENCES rol(codigo),
  dependencia_id uuid,
  PRIMARY KEY (usuario_id, empresa_id, rol)
);

-- Empresas visibles para el usuario de la sesión (base de RLS)
CREATE OR REPLACE FUNCTION fn_empresas_usuario() RETURNS SETOF uuid
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = sgd AS $$
  SELECT DISTINCT empresa_id FROM usuario_empresa_rol WHERE usuario_id = fn_usuario_actual()
$$;

-- ---------------------------------------------------------------------
-- 2. Soportes legales, estructura orgánica y funciones
-- ---------------------------------------------------------------------
CREATE TABLE acto_soporte (          -- escritura de constitución, acta de junta, manual de funciones…
  id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  empresa_id    uuid NOT NULL REFERENCES empresa(id),
  tipo          text NOT NULL CHECK (tipo IN ('CONSTITUCION','REFORMA_ESTATUTARIA','ACTA_JUNTA',
                                              'RESOLUCION_INTERNA','MANUAL_FUNCIONES','PROCEDIMIENTO',
                                              'ORGANIGRAMA','OTRO')),
  numero        text,
  fecha         date NOT NULL,
  descripcion   text NOT NULL,
  archivo_uri   text,
  archivo_hash  text,               -- SHA-256 hex
  UNIQUE (id, empresa_id)
);

CREATE TABLE periodo_organico (      -- para historia institucional y TVD
  id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  empresa_id    uuid NOT NULL REFERENCES empresa(id),
  nombre        text NOT NULL,
  fecha_inicio  date NOT NULL,
  fecha_fin     date,
  acto_id       uuid,
  UNIQUE (id, empresa_id),
  FOREIGN KEY (acto_id, empresa_id) REFERENCES acto_soporte(id, empresa_id),
  CHECK (fecha_fin IS NULL OR fecha_fin >= fecha_inicio)
);

CREATE TABLE dependencia (
  id                      uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  empresa_id              uuid NOT NULL REFERENCES empresa(id),
  periodo_id              uuid NOT NULL,
  padre_id                uuid,
  codigo                  text NOT NULL,             -- refleja la jerarquía, p. ej. 300, 310
  nombre                  text NOT NULL,
  nivel                   text NOT NULL CHECK (nivel IN ('SECCION','SUBSECCION')),
  acto_creacion_id        uuid,
  produce_documentos      boolean NOT NULL DEFAULT true,
  justificacion_no_produce text,
  activa                  boolean NOT NULL DEFAULT true,
  UNIQUE (id, empresa_id),
  UNIQUE (empresa_id, periodo_id, codigo),
  FOREIGN KEY (periodo_id, empresa_id)       REFERENCES periodo_organico(id, empresa_id),
  FOREIGN KEY (padre_id, empresa_id)         REFERENCES dependencia(id, empresa_id),
  FOREIGN KEY (acto_creacion_id, empresa_id) REFERENCES acto_soporte(id, empresa_id),
  -- Guía AGN 2024: si una dependencia no produce documentos, se justifica
  CHECK (produce_documentos OR justificacion_no_produce IS NOT NULL)
);

ALTER TABLE usuario_empresa_rol
  ADD CONSTRAINT uer_dependencia_fk FOREIGN KEY (dependencia_id, empresa_id)
  REFERENCES dependencia(id, empresa_id);

CREATE TABLE funcion_dependencia (
  id             uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  empresa_id     uuid NOT NULL,
  dependencia_id uuid NOT NULL,
  descripcion    text NOT NULL,
  acto_id        uuid,
  FOREIGN KEY (dependencia_id, empresa_id) REFERENCES dependencia(id, empresa_id),
  FOREIGN KEY (acto_id, empresa_id)        REFERENCES acto_soporte(id, empresa_id)
);

-- ---------------------------------------------------------------------
-- 3. Comité de archivo y actas
-- ---------------------------------------------------------------------
CREATE TABLE comite (
  id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  empresa_id    uuid NOT NULL REFERENCES empresa(id),
  nombre        text NOT NULL DEFAULT 'Comité de Archivo',
  acto_creacion_id uuid,
  UNIQUE (id, empresa_id),
  FOREIGN KEY (acto_creacion_id, empresa_id) REFERENCES acto_soporte(id, empresa_id)
);

CREATE TABLE comite_miembro (
  comite_id     uuid NOT NULL REFERENCES comite(id),
  usuario_id    uuid NOT NULL REFERENCES usuario(id),
  calidad       text NOT NULL,            -- presidente, secretario técnico, jurídica, TI…
  desde         date NOT NULL,
  hasta         date,
  PRIMARY KEY (comite_id, usuario_id, desde)
);

CREATE TABLE acta (
  id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  empresa_id    uuid NOT NULL,
  comite_id     uuid NOT NULL,
  tipo          text NOT NULL CHECK (tipo IN ('APROBACION_CCD','APROBACION_TRD','APROBACION_TVD',
                                              'APROBACION_TCA','APROBACION_PGD','APROBACION_PINAR',
                                              'ELIMINACION','OTRA')),
  numero        text NOT NULL,
  fecha         date NOT NULL,
  archivo_uri   text,
  archivo_hash  text,
  UNIQUE (id, empresa_id),
  UNIQUE (comite_id, numero),
  FOREIGN KEY (comite_id, empresa_id) REFERENCES comite(id, empresa_id)
);

-- ---------------------------------------------------------------------
-- 4. Catálogos compartibles en el grupo
--    (grupo_id → catálogo del grupo; empresa_id → catálogo propio)
-- ---------------------------------------------------------------------
CREATE TABLE norma (                    -- normograma
  id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  grupo_id      uuid REFERENCES grupo_empresarial(id),
  empresa_id    uuid REFERENCES empresa(id),
  tipo          text NOT NULL,          -- Ley, Decreto, Acuerdo AGN, Resolución, NTC…
  numero        text NOT NULL,
  anio          int  NOT NULL,
  articulos     text,
  titulo        text NOT NULL,
  url           text,
  vigente       boolean NOT NULL DEFAULT true,
  CHECK (num_nonnulls(grupo_id, empresa_id) = 1)
);

CREATE TABLE tipo_documental (
  id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  grupo_id      uuid REFERENCES grupo_empresarial(id),
  empresa_id    uuid REFERENCES empresa(id),
  nombre        text NOT NULL,
  descripcion   text,
  CHECK (num_nonnulls(grupo_id, empresa_id) = 1)
);
CREATE UNIQUE INDEX ux_tipo_doc_nombre
  ON tipo_documental (COALESCE(grupo_id, empresa_id), lower(nombre));

CREATE TABLE banco_serie (              -- banco terminológico de series/subseries
  id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  grupo_id      uuid REFERENCES grupo_empresarial(id),
  empresa_id    uuid REFERENCES empresa(id),
  nombre        text NOT NULL,
  es_subserie   boolean NOT NULL DEFAULT false,
  definicion    text,
  referencia_agn text,                  -- término equivalente del Banco Terminológico del AGN
  CHECK (num_nonnulls(grupo_id, empresa_id) = 1)
);

-- ---------------------------------------------------------------------
-- 5. Encuesta Estudio Unidad Documental (Minimanual AGN, anexo 9)
-- ---------------------------------------------------------------------
CREATE TABLE encuesta_oficina (          -- Parte I
  id                    uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  empresa_id            uuid NOT NULL,
  dependencia_id        uuid NOT NULL,
  fecha                 date NOT NULL DEFAULT current_date,
  encuestador_id        uuid NOT NULL REFERENCES usuario(id),
  fecha_ultima_asignacion_funciones date,
  acto_funciones_id     uuid,
  funciones             text,
  realiza_seleccion_descarte boolean,
  sistema_organizacion  text,
  volumen_anual_metros  numeric(10,2),
  volumen_anual_gb      numeric(12,2),
  estado                text NOT NULL DEFAULT 'BORRADOR'
                        CHECK (estado IN ('BORRADOR','VALIDADA_JEFE','CERRADA')),
  validada_por          uuid REFERENCES usuario(id),
  UNIQUE (id, empresa_id),
  FOREIGN KEY (dependencia_id, empresa_id)    REFERENCES dependencia(id, empresa_id),
  FOREIGN KEY (acto_funciones_id, empresa_id) REFERENCES acto_soporte(id, empresa_id)
);

CREATE TABLE encuesta_unidad (           -- Parte II: una fila por unidad documental
  id                    uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  empresa_id            uuid NOT NULL,
  encuesta_oficina_id   uuid NOT NULL,
  nombre_unidad         text NOT NULL,
  funcion               text,
  soporte               text[] NOT NULL DEFAULT '{}',   -- PAPEL, ELECTRONICO, MICROFILME, OTRO
  formato               text CHECK (formato IN ('EXPEDIENTE','LIBRO','DOCUMENTO_SIMPLE')),
  ordenacion            text CHECK (ordenacion IN ('CRONOLOGICA','NUMERICA','ONOMASTICA','ALFATEMATICA','OTRA')),
  estado_conservacion   text CHECK (estado_conservacion IN ('BUENO','REGULAR','MALO')),
  deterioro             text,
  normas_reguladoras    text,
  tramite_original_copias text,
  registrada_en_otra    boolean,
  registrada_en_cual    text,
  oficinas_relacionadas text,
  periodicidad          text CHECK (periodicidad IN ('DIARIA','SEMANAL','MENSUAL','ANUAL','OTRA')),
  retencion_actual      text,
  quien_establece_retencion text,
  consultan             text[] NOT NULL DEFAULT '{}',   -- MISMA_OFICINA, OTRAS_OFICINAS, OTRAS_ENTIDADES, PERSONAS
  motivo_consulta       text,
  transferencias        text,
  consulta_en_central   text,
  problemas             text,
  observaciones         text,
  -- Resultado del análisis: a qué serie/subserie del CCD se mapeó
  ccd_serie_id          uuid,
  ccd_subserie_id       uuid,
  UNIQUE (id, empresa_id),
  FOREIGN KEY (encuesta_oficina_id, empresa_id) REFERENCES encuesta_oficina(id, empresa_id)
);

CREATE TABLE encuesta_unidad_tipo (      -- ítem 8: tipos que conforman la unidad, en orden del trámite
  empresa_id         uuid NOT NULL,
  encuesta_unidad_id uuid NOT NULL,
  orden              int  NOT NULL,
  nombre_tipo        text NOT NULL,
  tipo_documental_id uuid REFERENCES tipo_documental(id),
  PRIMARY KEY (encuesta_unidad_id, orden),
  FOREIGN KEY (encuesta_unidad_id, empresa_id) REFERENCES encuesta_unidad(id, empresa_id)
);

-- ---------------------------------------------------------------------
-- 6. Cuadro de Clasificación Documental (versionado)
-- ---------------------------------------------------------------------
CREATE TABLE ccd_version (
  id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  empresa_id      uuid NOT NULL,
  periodo_id      uuid NOT NULL,
  version         int  NOT NULL,
  estado          text NOT NULL DEFAULT 'BORRADOR'
                  CHECK (estado IN ('BORRADOR','APROBADA','VIGENTE','HISTORICA')),
  acta_id         uuid,
  vigente_desde   date,
  vigente_hasta   date,
  UNIQUE (id, empresa_id),
  UNIQUE (empresa_id, periodo_id, version),
  FOREIGN KEY (periodo_id, empresa_id) REFERENCES periodo_organico(id, empresa_id),
  FOREIGN KEY (acta_id, empresa_id)    REFERENCES acta(id, empresa_id),
  CHECK (estado = 'BORRADOR' OR acta_id IS NOT NULL)
);
CREATE UNIQUE INDEX ux_ccd_una_vigente
  ON ccd_version (empresa_id, periodo_id) WHERE estado = 'VIGENTE';

CREATE TABLE ccd_serie (
  id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  empresa_id      uuid NOT NULL,
  ccd_version_id  uuid NOT NULL,
  dependencia_id  uuid NOT NULL,
  codigo          text NOT NULL,       -- p. ej. 300.10
  nombre          text NOT NULL,
  banco_serie_id  uuid REFERENCES banco_serie(id),
  es_ddhh         boolean NOT NULL DEFAULT false,
  UNIQUE (id, empresa_id),
  UNIQUE (ccd_version_id, dependencia_id, codigo),
  FOREIGN KEY (ccd_version_id, empresa_id) REFERENCES ccd_version(id, empresa_id),
  FOREIGN KEY (dependencia_id, empresa_id) REFERENCES dependencia(id, empresa_id),
  CHECK (codigo ~ '^[0-9]+(\.[0-9]+)*$')   -- código numérico jerárquico
);

CREATE TABLE ccd_subserie (
  id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  empresa_id      uuid NOT NULL,
  serie_id        uuid NOT NULL,
  codigo          text NOT NULL,       -- p. ej. 300.10.05
  nombre          text NOT NULL,
  banco_serie_id  uuid REFERENCES banco_serie(id),
  UNIQUE (id, empresa_id),
  UNIQUE (serie_id, codigo),
  FOREIGN KEY (serie_id, empresa_id) REFERENCES ccd_serie(id, empresa_id),
  CHECK (codigo ~ '^[0-9]+(\.[0-9]+)*$')
);

ALTER TABLE encuesta_unidad
  ADD FOREIGN KEY (ccd_serie_id, empresa_id)    REFERENCES ccd_serie(id, empresa_id),
  ADD FOREIGN KEY (ccd_subserie_id, empresa_id) REFERENCES ccd_subserie(id, empresa_id);

-- ---------------------------------------------------------------------
-- 7. TRD / TVD (formato Anexo 6 y 7, Acuerdo AGN 001 de 2024)
-- ---------------------------------------------------------------------
CREATE TABLE trd_version (
  id                    uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  empresa_id            uuid NOT NULL,
  tipo                  text NOT NULL CHECK (tipo IN ('TRD','TVD')),
  ccd_version_id        uuid NOT NULL,
  version               int  NOT NULL,
  estado                text NOT NULL DEFAULT 'BORRADOR'
                        CHECK (estado IN ('BORRADOR','EN_REVISION','APROBADA','VIGENTE','HISTORICA')),
  memoria_descriptiva_uri text,
  justificacion_cambios text,          -- obligatoria desde la versión 2
  acta_id               uuid,
  fecha_aprobacion      date,
  fecha_convalidacion   date,          -- solo si la empresa cumple funciones públicas
  vigente_desde         date,
  vigente_hasta         date,
  UNIQUE (id, empresa_id),
  UNIQUE (empresa_id, tipo, ccd_version_id, version),
  FOREIGN KEY (ccd_version_id, empresa_id) REFERENCES ccd_version(id, empresa_id),
  FOREIGN KEY (acta_id, empresa_id)        REFERENCES acta(id, empresa_id),
  CHECK (estado IN ('BORRADOR','EN_REVISION') OR (acta_id IS NOT NULL AND fecha_aprobacion IS NOT NULL)),
  CHECK (version = 1 OR justificacion_cambios IS NOT NULL)
);
CREATE UNIQUE INDEX ux_trd_una_vigente
  ON trd_version (empresa_id, tipo, ccd_version_id) WHERE estado = 'VIGENTE';

CREATE TABLE trd_regla (
  id                     uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  empresa_id             uuid NOT NULL,
  trd_version_id         uuid NOT NULL,
  serie_id               uuid NOT NULL,
  subserie_id            uuid,
  retencion_gestion_anios smallint CHECK (retencion_gestion_anios >= 0),  -- NULL solo en TVD
  retencion_central_anios smallint NOT NULL CHECK (retencion_central_anios >= 0),
  disposicion            char(2) NOT NULL CHECK (disposicion IN ('CT','S','E')),
  reproduccion_tecnica   text NOT NULL DEFAULT 'NINGUNA'
                         CHECK (reproduccion_tecnica IN ('NINGUNA','MICROFILMACION','DIGITALIZACION')),
  serie_ddhh             boolean NOT NULL DEFAULT false,
  evento_cierre          text NOT NULL,       -- hecho o documento que cierra el expediente
  valor_informativo      text NOT NULL,
  sustento_valoracion    text NOT NULL,
  seleccion_criterio     text,
  seleccion_porcentaje   numeric(5,2) CHECK (seleccion_porcentaje > 0 AND seleccion_porcentaje <= 100),
  eliminacion_dependencia_id uuid,
  eliminacion_metodo     text,
  nota_reproduccion_en_e text,                -- si se reproduce una serie con E, explicar
  UNIQUE (id, empresa_id),
  FOREIGN KEY (trd_version_id, empresa_id) REFERENCES trd_version(id, empresa_id),
  FOREIGN KEY (serie_id, empresa_id)       REFERENCES ccd_serie(id, empresa_id),
  FOREIGN KEY (subserie_id, empresa_id)    REFERENCES ccd_subserie(id, empresa_id),
  FOREIGN KEY (eliminacion_dependencia_id, empresa_id) REFERENCES dependencia(id, empresa_id),
  -- Reglas de la Guía de evaluación AGN 2024
  CHECK (disposicion <> 'S' OR (seleccion_criterio IS NOT NULL AND seleccion_porcentaje IS NOT NULL)),
  CHECK (disposicion <> 'E' OR (eliminacion_dependencia_id IS NOT NULL AND eliminacion_metodo IS NOT NULL)),
  CHECK (NOT serie_ddhh OR disposicion = 'CT'),
  CHECK (reproduccion_tecnica = 'NINGUNA' OR disposicion IN ('CT','S') OR nota_reproduccion_en_e IS NOT NULL)
);
CREATE UNIQUE INDEX ux_trd_regla_serie
  ON trd_regla (trd_version_id, serie_id, COALESCE(subserie_id, '00000000-0000-0000-0000-000000000000'::uuid));

CREATE TABLE trd_regla_tipo (            -- tipos documentales, en orden del trámite
  empresa_id         uuid NOT NULL,
  trd_regla_id       uuid NOT NULL,
  orden              int  NOT NULL,
  tipo_documental_id uuid NOT NULL REFERENCES tipo_documental(id),
  soporte            text NOT NULL CHECK (soporte IN ('PAPEL','ELECTRONICO')),
  extension          text,                                  -- PDF/A, TIFF, XML…
  PRIMARY KEY (trd_regla_id, orden),
  FOREIGN KEY (trd_regla_id, empresa_id) REFERENCES trd_regla(id, empresa_id),
  CHECK (soporte = 'PAPEL' OR extension IS NOT NULL)
);

CREATE TABLE trd_regla_norma (           -- fundamento legal de los tiempos
  trd_regla_id  uuid NOT NULL REFERENCES trd_regla(id),
  norma_id      uuid NOT NULL REFERENCES norma(id),
  observacion   text,
  PRIMARY KEY (trd_regla_id, norma_id)
);

-- ---------------------------------------------------------------------
-- 8. Tablas de Control de Acceso
-- ---------------------------------------------------------------------
CREATE TABLE tca_regla (
  id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  empresa_id    uuid NOT NULL,
  serie_id      uuid NOT NULL,
  subserie_id   uuid,
  nivel_acceso  text NOT NULL CHECK (nivel_acceso IN ('PUBLICO','INTERNO','CLASIFICADO','RESERVADO','DATOS_SENSIBLES')),
  fundamento    text NOT NULL,
  UNIQUE (id, empresa_id),
  FOREIGN KEY (serie_id, empresa_id)    REFERENCES ccd_serie(id, empresa_id),
  FOREIGN KEY (subserie_id, empresa_id) REFERENCES ccd_subserie(id, empresa_id)
);

CREATE TABLE tca_permiso (
  tca_regla_id  uuid NOT NULL REFERENCES tca_regla(id),
  rol           text NOT NULL REFERENCES rol(codigo),
  permiso       text NOT NULL CHECK (permiso IN ('CONSULTAR','DESCARGAR','EDITAR_METADATOS','TRANSFERIR','ELIMINAR')),
  PRIMARY KEY (tca_regla_id, rol, permiso)
);

-- ---------------------------------------------------------------------
-- 9. Inmutabilidad de instrumentos aprobados
--    Una TRD/CCD aprobada no se edita: se crea una versión nueva.
-- ---------------------------------------------------------------------
CREATE OR REPLACE FUNCTION fn_bloquear_si_aprobada() RETURNS trigger
LANGUAGE plpgsql AS $$
DECLARE v_estado text;
BEGIN
  IF TG_TABLE_NAME IN ('trd_regla') THEN
    SELECT estado INTO v_estado FROM trd_version WHERE id = COALESCE(NEW.trd_version_id, OLD.trd_version_id);
  ELSIF TG_TABLE_NAME = 'trd_regla_tipo' THEN
    SELECT v.estado INTO v_estado FROM trd_regla r JOIN trd_version v ON v.id = r.trd_version_id
     WHERE r.id = COALESCE(NEW.trd_regla_id, OLD.trd_regla_id);
  ELSIF TG_TABLE_NAME = 'ccd_serie' THEN
    SELECT estado INTO v_estado FROM ccd_version WHERE id = COALESCE(NEW.ccd_version_id, OLD.ccd_version_id);
  ELSIF TG_TABLE_NAME = 'ccd_subserie' THEN
    SELECT v.estado INTO v_estado FROM ccd_serie s JOIN ccd_version v ON v.id = s.ccd_version_id
     WHERE s.id = COALESCE(NEW.serie_id, OLD.serie_id);
  END IF;
  IF v_estado NOT IN ('BORRADOR','EN_REVISION') THEN
    RAISE EXCEPTION 'Instrumento en estado %: no se puede modificar. Cree una nueva versión.', v_estado;
  END IF;
  RETURN COALESCE(NEW, OLD);
END $$;

CREATE TRIGGER tg_inmutable_trd_regla      BEFORE INSERT OR UPDATE OR DELETE ON trd_regla      FOR EACH ROW EXECUTE FUNCTION fn_bloquear_si_aprobada();
CREATE TRIGGER tg_inmutable_trd_regla_tipo BEFORE INSERT OR UPDATE OR DELETE ON trd_regla_tipo FOR EACH ROW EXECUTE FUNCTION fn_bloquear_si_aprobada();
CREATE TRIGGER tg_inmutable_ccd_serie      BEFORE INSERT OR UPDATE OR DELETE ON ccd_serie      FOR EACH ROW EXECUTE FUNCTION fn_bloquear_si_aprobada();
CREATE TRIGGER tg_inmutable_ccd_subserie   BEFORE INSERT OR UPDATE OR DELETE ON ccd_subserie   FOR EACH ROW EXECUTE FUNCTION fn_bloquear_si_aprobada();

-- La retención en gestión es obligatoria en TRD y no aplica en TVD
CREATE OR REPLACE FUNCTION fn_retencion_segun_tipo() RETURNS trigger
LANGUAGE plpgsql AS $$
DECLARE v_tipo text;
BEGIN
  SELECT tipo INTO v_tipo FROM trd_version WHERE id = NEW.trd_version_id;
  IF v_tipo = 'TRD' AND NEW.retencion_gestion_anios IS NULL THEN
    RAISE EXCEPTION 'TRD: la retención en archivo de gestión es obligatoria (serie %)', NEW.serie_id;
  ELSIF v_tipo = 'TVD' AND NEW.retencion_gestion_anios IS NOT NULL THEN
    RAISE EXCEPTION 'TVD: solo lleva retención en archivo central';
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER tg_retencion_segun_tipo BEFORE INSERT OR UPDATE ON trd_regla
  FOR EACH ROW EXECUTE FUNCTION fn_retencion_segun_tipo();

-- ---------------------------------------------------------------------
-- 10. Validador de TRD (Guía metodológica de evaluación, AGN 2024)
--     Devuelve hallazgos; ERROR bloquea la aprobación, ADVERTENCIA no.
-- ---------------------------------------------------------------------
CREATE OR REPLACE FUNCTION fn_validar_trd(p_trd_version_id uuid)
RETURNS TABLE (severidad text, regla text, referencia text, mensaje text)
LANGUAGE plpgsql STABLE AS $$
DECLARE v trd_version%ROWTYPE;
BEGIN
  SELECT * INTO v FROM trd_version WHERE id = p_trd_version_id;
  IF NOT FOUND THEN RAISE EXCEPTION 'TRD % no existe', p_trd_version_id; END IF;

  -- R1. Cada dependencia productora del periodo tiene reglas en la TRD
  RETURN QUERY
  SELECT 'ERROR', 'R1_DEPENDENCIA_SIN_TRD', d.codigo || ' ' || d.nombre,
         'La dependencia produce documentos y no tiene series en la TRD (o marque que no produce y justifique).'
  FROM dependencia d
  JOIN ccd_version c ON c.id = v.ccd_version_id AND c.periodo_id = d.periodo_id
  WHERE d.empresa_id = v.empresa_id AND d.produce_documentos AND d.activa
    AND NOT EXISTS (SELECT 1 FROM trd_regla r JOIN ccd_serie s ON s.id = r.serie_id
                    WHERE r.trd_version_id = v.id AND s.dependencia_id = d.id);

  -- R2. Toda serie sin subseries tiene regla propia; toda subserie tiene regla.
  --     Una serie con subseries se regula por sus subseries (no lleva regla propia).
  RETURN QUERY
  SELECT 'ERROR', 'R2_SERIE_CCD_SIN_REGLA', s.codigo || ' ' || s.nombre,
         'Serie del CCD (sin subseries) sin regla de retención.'
  FROM ccd_serie s
  WHERE s.ccd_version_id = v.ccd_version_id
    AND NOT EXISTS (SELECT 1 FROM ccd_subserie ss WHERE ss.serie_id = s.id)
    AND NOT EXISTS (SELECT 1 FROM trd_regla r WHERE r.trd_version_id = v.id AND r.serie_id = s.id AND r.subserie_id IS NULL);

  RETURN QUERY
  SELECT 'ERROR', 'R2_REGLA_DUPLICADA_NIVEL', s.codigo || ' ' || s.nombre,
         'La serie tiene subseries: defina la retención en cada subserie, no en la serie.'
  FROM trd_regla r JOIN ccd_serie s ON s.id = r.serie_id
  WHERE r.trd_version_id = v.id AND r.subserie_id IS NULL
    AND EXISTS (SELECT 1 FROM ccd_subserie ss WHERE ss.serie_id = s.id);

  RETURN QUERY
  SELECT 'ERROR', 'R2_SUBSERIE_CCD_SIN_REGLA', ss.codigo || ' ' || ss.nombre,
         'Subserie del CCD sin regla de retención.'
  FROM ccd_subserie ss JOIN ccd_serie s ON s.id = ss.serie_id
  WHERE s.ccd_version_id = v.ccd_version_id
    AND NOT EXISTS (SELECT 1 FROM trd_regla r WHERE r.trd_version_id = v.id AND r.subserie_id = ss.id);

  -- R3. Códigos de series en orden alfabético dentro de cada dependencia
  RETURN QUERY
  WITH ord AS (
    SELECT s.codigo, s.nombre,
           row_number() OVER (PARTITION BY s.dependencia_id ORDER BY string_to_array(s.codigo, '.')::int[]) AS por_codigo,
           row_number() OVER (PARTITION BY s.dependencia_id ORDER BY upper(s.nombre))                    AS por_nombre
    FROM ccd_serie s WHERE s.ccd_version_id = v.ccd_version_id)
  SELECT 'ADVERTENCIA', 'R3_ORDEN_ALFABETICO', codigo || ' ' || nombre,
         'La codificación de series no sigue el orden alfabético de sus nombres.'
  FROM ord WHERE por_codigo <> por_nombre;

  -- R4. El código de la subserie empieza por el código de su serie
  RETURN QUERY
  SELECT 'ERROR', 'R4_CODIGO_JERARQUICO', ss.codigo,
         'El código de la subserie no deriva del código de la serie ' || s.codigo || '.'
  FROM ccd_subserie ss JOIN ccd_serie s ON s.id = ss.serie_id
  WHERE s.ccd_version_id = v.ccd_version_id AND ss.codigo NOT LIKE s.codigo || '.%';

  -- R5. Denominación: sin siglas (palabras de 2 a 6 letras en mayúscula entre minúsculas)
  RETURN QUERY
  SELECT 'ADVERTENCIA', 'R5_SIGLAS_EN_NOMBRE', ss.codigo || ' ' || ss.nombre,
         'Posible sigla en la denominación; la guía AGN pide no usar siglas.'
  FROM ccd_subserie ss JOIN ccd_serie s ON s.id = ss.serie_id
  WHERE s.ccd_version_id = v.ccd_version_id AND ss.nombre ~ '(^|\s)[A-ZÁÉÍÓÚÑ]{2,6}(\s|$)';

  -- R6. Sustentos genéricos prohibidos por la guía
  RETURN QUERY
  SELECT 'ERROR', 'R6_SUSTENTO_GENERICO', s.codigo,
         'Sustento de valoración genérico. Desarrolle el análisis de valores primarios y secundarios.'
  FROM trd_regla r JOIN ccd_serie s ON s.id = r.serie_id
  WHERE r.trd_version_id = v.id
    AND (lower(r.sustento_valoracion) ~ 'por ser importante'
      OR lower(r.sustento_valoracion) ~ 'no es importante'
      OR lower(r.sustento_valoracion) ~ 'agotados (sus |los )?valores primarios'
      OR length(trim(r.sustento_valoracion)) < 60);

  -- R7. Cada regla tiene tipos documentales
  RETURN QUERY
  SELECT 'ERROR', 'R7_SIN_TIPOS_DOCUMENTALES', s.codigo,
         'La serie/subserie no tiene tipos documentales registrados.'
  FROM trd_regla r JOIN ccd_serie s ON s.id = r.serie_id
  WHERE r.trd_version_id = v.id
    AND NOT EXISTS (SELECT 1 FROM trd_regla_tipo t WHERE t.trd_regla_id = r.id);

  -- R8. Fundamento legal de los tiempos (advertencia: sin norma, documente el estudio)
  RETURN QUERY
  SELECT 'ADVERTENCIA', 'R8_SIN_FUNDAMENTO_LEGAL', s.codigo,
         'Sin norma asociada. Si no existe, documente en la memoria descriptiva el estudio que sustenta el tiempo.'
  FROM trd_regla r JOIN ccd_serie s ON s.id = r.serie_id
  WHERE r.trd_version_id = v.id
    AND NOT EXISTS (SELECT 1 FROM trd_regla_norma n WHERE n.trd_regla_id = r.id);

  -- R9. Series de DD.HH. marcadas en el CCD deben estar como DD.HH. en la TRD
  RETURN QUERY
  SELECT 'ERROR', 'R9_DDHH_INCONSISTENTE', s.codigo,
         'La serie está marcada como DD.HH./DIH en el CCD pero no en la TRD.'
  FROM trd_regla r JOIN ccd_serie s ON s.id = r.serie_id
  WHERE r.trd_version_id = v.id AND s.es_ddhh AND NOT r.serie_ddhh;

  -- R10. Memoria descriptiva adjunta
  IF v.memoria_descriptiva_uri IS NULL THEN
    RETURN QUERY SELECT 'ERROR', 'R10_SIN_MEMORIA', v.version::text,
      'Falta la memoria descriptiva (contexto, metodología, criterios, reproducción, DD.HH., cambios).';
  END IF;
END $$;

-- ---------------------------------------------------------------------
-- 11. Aprobación: valida, exige acta y deja una sola versión vigente
-- ---------------------------------------------------------------------
CREATE OR REPLACE FUNCTION fn_aprobar_trd(p_trd_version_id uuid, p_acta_id uuid, p_vigente_desde date)
RETURNS void LANGUAGE plpgsql AS $$
DECLARE v trd_version%ROWTYPE; n_err int; v_tipo_acta text;
BEGIN
  SELECT * INTO v FROM trd_version WHERE id = p_trd_version_id FOR UPDATE;
  IF v.estado NOT IN ('BORRADOR','EN_REVISION') THEN
    RAISE EXCEPTION 'La versión ya está en estado %', v.estado;
  END IF;
  SELECT tipo INTO v_tipo_acta FROM acta WHERE id = p_acta_id AND empresa_id = v.empresa_id;
  IF v_tipo_acta IS DISTINCT FROM ('APROBACION_' || v.tipo) THEN
    RAISE EXCEPTION 'El acta debe ser de tipo APROBACION_% y de la misma empresa', v.tipo;
  END IF;
  SELECT count(*) INTO n_err FROM fn_validar_trd(p_trd_version_id) WHERE severidad = 'ERROR';
  IF n_err > 0 THEN
    RAISE EXCEPTION 'La TRD tiene % errores de validación. Ejecute fn_validar_trd para verlos.', n_err;
  END IF;

  UPDATE trd_version SET estado = 'HISTORICA', vigente_hasta = p_vigente_desde - 1
   WHERE empresa_id = v.empresa_id AND tipo = v.tipo AND ccd_version_id = v.ccd_version_id
     AND estado = 'VIGENTE';

  UPDATE trd_version SET estado = 'VIGENTE', acta_id = p_acta_id,
         fecha_aprobacion = (SELECT fecha FROM acta WHERE id = p_acta_id),
         vigente_desde = p_vigente_desde
   WHERE id = p_trd_version_id;
END $$;

-- ---------------------------------------------------------------------
-- 12. Auditoría: append-only, con hash encadenado
-- ---------------------------------------------------------------------
CREATE TABLE evento_auditoria (
  id            bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  fecha_hora    timestamptz NOT NULL DEFAULT clock_timestamp(),
  usuario_id    uuid,
  empresa_id    uuid,
  tabla         text NOT NULL,
  operacion     text NOT NULL,
  registro_id   text,
  antes         jsonb,
  despues       jsonb,
  hash_previo   text,
  hash          text NOT NULL
);

CREATE OR REPLACE FUNCTION fn_auditar() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = sgd AS $$
DECLARE v_prev text; v_antes jsonb; v_despues jsonb; v_emp uuid; v_hash text;
BEGIN
  PERFORM pg_advisory_xact_lock(hashtext('sgd.evento_auditoria'));   -- serializa la cadena
  SELECT hash INTO v_prev FROM evento_auditoria ORDER BY id DESC LIMIT 1;
  v_antes   := CASE WHEN TG_OP <> 'INSERT' THEN to_jsonb(OLD) END;
  v_despues := CASE WHEN TG_OP <> 'DELETE' THEN to_jsonb(NEW) END;
  v_emp     := COALESCE(v_despues->>'empresa_id', v_antes->>'empresa_id')::uuid;
  v_hash := encode(sha256(convert_to(
              COALESCE(v_prev,'') || TG_TABLE_NAME || TG_OP ||
              COALESCE(v_antes::text,'') || COALESCE(v_despues::text,'') ||
              COALESCE(fn_usuario_actual()::text,''), 'UTF8')), 'hex');
  INSERT INTO evento_auditoria(usuario_id, empresa_id, tabla, operacion, registro_id, antes, despues, hash_previo, hash)
  VALUES (fn_usuario_actual(), v_emp, TG_TABLE_NAME, TG_OP,
          COALESCE(v_despues->>'id', v_antes->>'id'), v_antes, v_despues, v_prev, v_hash);
  RETURN COALESCE(NEW, OLD);
END $$;

CREATE OR REPLACE FUNCTION fn_auditoria_inmutable() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN RAISE EXCEPTION 'evento_auditoria es de solo inserción'; END $$;
CREATE TRIGGER tg_auditoria_inmutable BEFORE UPDATE OR DELETE ON evento_auditoria
  FOR EACH ROW EXECUTE FUNCTION fn_auditoria_inmutable();

-- Verifica que nadie haya alterado la cadena
CREATE OR REPLACE FUNCTION fn_verificar_auditoria()
RETURNS TABLE (id bigint, ok boolean) LANGUAGE sql STABLE AS $$
  SELECT e.id, e.hash_previo IS NOT DISTINCT FROM lag(e.hash) OVER (ORDER BY e.id)
  FROM evento_auditoria e ORDER BY e.id
$$;

DO $$
DECLARE t text;
BEGIN
  FOREACH t IN ARRAY ARRAY['empresa','usuario','usuario_empresa_rol','dependencia','acto_soporte','comite','acta',
                           'encuesta_oficina','encuesta_unidad','ccd_version','ccd_serie','ccd_subserie',
                           'trd_version','trd_regla','trd_regla_tipo','trd_regla_norma','tca_regla','tca_permiso']
  LOOP
    EXECUTE format('CREATE TRIGGER tg_audit_%1$s AFTER INSERT OR UPDATE OR DELETE ON %1$I
                    FOR EACH ROW EXECUTE FUNCTION fn_auditar()', t);
  END LOOP;
END $$;

-- ---------------------------------------------------------------------
-- 13. Aislamiento entre empresas del mismo grupo (Row Level Security)
--     La app se conecta con el rol sgd_app (no dueño de las tablas).
-- ---------------------------------------------------------------------
DO $$
DECLARE t text;
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'sgd_app') THEN
    CREATE ROLE sgd_app LOGIN;
  END IF;
  EXECUTE 'GRANT USAGE ON SCHEMA sgd TO sgd_app';
  EXECUTE 'GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA sgd TO sgd_app';
  EXECUTE 'REVOKE UPDATE, DELETE ON sgd.evento_auditoria FROM sgd_app';
  EXECUTE 'GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA sgd TO sgd_app';

  FOREACH t IN ARRAY ARRAY['acto_soporte','periodo_organico','dependencia','funcion_dependencia','comite','acta',
                           'encuesta_oficina','encuesta_unidad','encuesta_unidad_tipo','ccd_version','ccd_serie',
                           'ccd_subserie','trd_version','trd_regla','trd_regla_tipo','tca_regla']
  LOOP
    EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY', t);
    EXECUTE format('CREATE POLICY p_empresa ON %I TO sgd_app
                    USING (empresa_id IN (SELECT fn_empresas_usuario()))
                    WITH CHECK (empresa_id IN (SELECT fn_empresas_usuario()))', t);
  END LOOP;

  ALTER TABLE empresa ENABLE ROW LEVEL SECURITY;
  CREATE POLICY p_empresa ON empresa TO sgd_app USING (id IN (SELECT fn_empresas_usuario()));
  -- Nota: trd_regla_norma y tca_permiso heredan el acceso por su FK; filtrar en la API.
END $$;

-- ---------------------------------------------------------------------
-- 14. Vista de exportación al formato oficial de la TRD (Anexo 6)
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW v_trd_formato_oficial WITH (security_invoker = true) AS
SELECT v.id AS trd_version_id, e.razon_social AS entidad_productora,
       d.codigo AS codigo_dependencia, d.nombre AS oficina_productora,
       COALESCE(ss.codigo, s.codigo) AS codigo,
       s.nombre AS serie, ss.nombre AS subserie,
       string_agg(td.nombre || ' [' || t.soporte || COALESCE(' ' || t.extension,'') || ']', ' | ' ORDER BY t.orden) AS tipos_documentales,
       r.retencion_gestion_anios AS archivo_gestion, r.retencion_central_anios AS archivo_central,
       CASE WHEN r.disposicion = 'CT' THEN 'X' END AS ct,
       CASE WHEN r.disposicion = 'S'  THEN 'X' END AS s,
       CASE WHEN r.disposicion = 'E'  THEN 'X' END AS e,
       CASE r.reproduccion_tecnica WHEN 'MICROFILMACION' THEN 'M' WHEN 'DIGITALIZACION' THEN 'D' END AS reproduccion,
       CASE WHEN r.serie_ddhh THEN 'X' END AS serie_ddhh_dih,
       concat_ws(' ', 'Valor informativo: ' || r.valor_informativo,
                      'Cierre del expediente: ' || r.evento_cierre,
                      'Valoración: ' || r.sustento_valoracion,
                      'Selección: ' || r.seleccion_criterio || ' (' || r.seleccion_porcentaje || '%)',
                      'Eliminación: ' || r.eliminacion_metodo) AS procedimiento,
       v.fecha_aprobacion, v.fecha_convalidacion
FROM trd_version v
JOIN empresa e       ON e.id = v.empresa_id
JOIN trd_regla r     ON r.trd_version_id = v.id
JOIN ccd_serie s     ON s.id = r.serie_id
JOIN dependencia d   ON d.id = s.dependencia_id
LEFT JOIN ccd_subserie ss ON ss.id = r.subserie_id
LEFT JOIN trd_regla_tipo t ON t.trd_regla_id = r.id
LEFT JOIN tipo_documental td ON td.id = t.tipo_documental_id
GROUP BY v.id, e.razon_social, d.codigo, d.nombre, s.codigo, ss.codigo, s.nombre, ss.nombre, r.id;

GRANT SELECT ON v_trd_formato_oficial TO sgd_app;
-- Objetos creados en el futuro dentro del esquema también quedan disponibles para la app
ALTER DEFAULT PRIVILEGES IN SCHEMA sgd GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO sgd_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA sgd GRANT EXECUTE ON FUNCTIONS TO sgd_app;

-- ---------------------------------------------------------------------
-- 15. Bitácora visible solo para las empresas del usuario
--     (la inserción la hace fn_auditar como dueño, por eso no la afecta)
-- ---------------------------------------------------------------------
ALTER TABLE evento_auditoria ENABLE ROW LEVEL SECURITY;
CREATE POLICY p_empresa ON evento_auditoria FOR SELECT TO sgd_app
  USING (empresa_id IN (SELECT fn_empresas_usuario()));

-- La verificación de la cadena recorre todos los eventos, aunque quien la
-- pida solo pueda leer los de sus empresas. Solo devuelve id y resultado.
CREATE OR REPLACE FUNCTION fn_verificar_auditoria()
RETURNS TABLE (id bigint, ok boolean) LANGUAGE sql STABLE SECURITY DEFINER SET search_path = sgd AS $$
  SELECT e.id, e.hash_previo IS NOT DISTINCT FROM lag(e.hash) OVER (ORDER BY e.id)
  FROM evento_auditoria e ORDER BY e.id
$$;
