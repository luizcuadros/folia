# Folia

Sistema de gestión documental (SGD) para empresas privadas en Colombia, alineado con los lineamientos del Archivo General de la Nación (AGN): PGD, CCD, TRD/TVD, FUID, expediente electrónico y preservación digital.

## Estado
**Módulo 1: levantamiento e instrumentos archivísticos** (backend y API).
- Estructura orgánica, comité de archivo, actas, normograma y tipos documentales.
- Encuesta de unidad documental.
- Cuadro de Clasificación Documental (CCD) y TRD/TVD con versiones; una versión aprobada no se edita.
- Validador de la TRD según la Guía de evaluación del AGN (2024), aprobación con acta y exportación a Excel con las columnas del formato oficial (Anexo 6, Acuerdo 001 de 2024).
- Aislamiento entre empresas de un mismo grupo con seguridad por fila (RLS) de PostgreSQL y auditoría encadenada.

## Ver la app sin instalar nada (GitHub Codespaces)
1. En la página del repositorio: **Code → Codespaces → Create codespace on main**.
2. Espera a que termine la preparación: instala dependencias, crea la base de datos y carga la empresa de demostración.
3. En la terminal:
   ```bash
   cd backend && python manage.py runserver 0.0.0.0:8000
   ```
4. Abre el puerto 8000 que ofrece Codespaces y entra en `/api/auth/login/`.

**Usuarios de demostración** (contraseña `Folia-Demo-2026`):
| Usuario | Ve |
|---|---|
| `lider@ceiba.demo` | Las dos subsidiarias del Grupo Ceiba |
| `comite@ceiba.demo` | Ceiba Alimentos |
| `archivo@ceibalogistica.demo` | Solo Ceiba Logística |

Rutas útiles: `/api/yo/`, `/api/dependencias/`, `/api/ccd/<id>/arbol/`, `/api/trd/<id>/validar/`, `/api/trd/<id>/aprobar/`, `/api/trd/<id>/exportar/`.

La TRD de demostración queda en borrador con dos errores a propósito (una serie sin tipos documentales y sin memoria descriptiva), para ver el validador en acción. **Los tiempos de retención son ficticios.**

## Estructura
- `db/esquema/`: esquema SQL, fuente de verdad del modelo archivístico (reglas del AGN como restricciones, triggers, validador, RLS y auditoría).
- `db/datos_prueba/`, `db/pruebas/`: pruebas del esquema en SQL.
- `backend/`: Django + Django REST Framework. Los modelos son no gestionados: Django lee y escribe, pero el esquema lo define el SQL.
- `.devcontainer/`: entorno de Codespaces (Python 3.12 + PostgreSQL 16).
- `.github/workflows/`: pruebas automáticas en cada cambio.

## Modelo de despliegue
Una instancia aislada (base de datos y almacenamiento propios) por cliente. Dentro de cada instancia, un grupo empresarial puede tener varias empresas; cada una es un fondo documental independiente.

## Seguridad en la API
Cada petición autenticada baja el privilegio al rol `sgd_app` y fija `app.usuario_id`; PostgreSQL decide qué empresas ve el usuario. La cabecera `X-Empresa-Id` es el selector de subsidiaria de la interfaz.
