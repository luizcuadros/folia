# Folia

Sistema de gestión documental (SGD) para empresas privadas en Colombia, alineado con los lineamientos del Archivo General de la Nación (AGN): PGD, CCD, TRD/TVD, FUID, expediente electrónico y preservación digital.

## Estado
Módulo 1 (levantamiento e instrumentos archivísticos): esquema de base de datos probado en PostgreSQL 16.

## Estructura
- `db/esquema/` — esquema SQL (organización, encuesta de unidad documental, CCD, TRD/TVD versionadas, TCA, validador AGN 2024, auditoría encadenada, RLS por empresa).
- `db/datos_prueba/` — datos de prueba.
- `db/pruebas/` — pruebas del esquema.

## Modelo de despliegue
Una instancia aislada por cliente. Dentro de cada instancia, un grupo empresarial puede tener varias empresas (fondos documentales independientes).
