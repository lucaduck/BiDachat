# Estructura del repositorio

Es un solo repositorio, con una carpeta por componente.

| Carpeta                           | Contenido                                                                                                                   |
| --------------------------------- | --------------------------------------------------------------------------------------------------------------------------- |
| `frontend/`                       | Panel en Next.js: `app/` (rutas), `components/`, `services/` (cliente de la API), `types/`, `public/` y `e2e/` (Playwright) |
| `backend/app/api/`                | Rutas REST de FastAPI                                                                                                       |
| `backend/app/services/`           | Lógica de negocio: chatbots, documentos, RAG, conversación, autenticación, cuentas y métricas                               |
| `backend/app/llm/`                | Adaptadores de proveedores de IA                                                                                            |
| `backend/app/models/`, `schemas/` | Modelos SQLAlchemy y validación Pydantic                                                                                    |
| `backend/app/core/`, `database/`  | Configuración, seguridad, límites de peticiones y conexión a PostgreSQL                                                     |
| `backend/tests/`                  | Pruebas del backend                                                                                                         |
| `widget/`                         | Widget JavaScript para insertar en dashboards (`src/`, `example/`)                                                          |
| `database/`                       | Migración única `migrations/001_bidachat_schema.sql` y su verificación en `tests/`                                          |
| `docker/`                         | Dockerfiles, Nginx, scripts de PostgreSQL, LiteLLM, despliegue y respaldos                                                  |
| `docs/`                           | Documentación ([índice](README.md)), diagramas, logos y evidencias de QA                                                    |
| `manual_tecnico/`                 | Manual técnico en Word para la tesis                                                                                        |
| `openspec/changes/`               | Propuestas y tareas de cambios (historial; no implica que esté implementado)                                                |
| `.github/workflows/`              | CI y publicación a producción                                                                                               |

## Archivos de la raíz

| Archivo                          | Para qué                                                  |
| -------------------------------- | --------------------------------------------------------- |
| `README.md`                      | Presentación y arranque local                             |
| `SRS.md`                         | Requisitos: lo que el sistema **debe** hacer              |
| `AGENTS.md`                      | Reglas de implementación                                  |
| `PRODUCT.md`, `DESIGN.md`        | Contexto del producto y sistema visual                    |
| `CONTRIBUTING.md`, `SECURITY.md` | Cómo contribuir y cómo reportar vulnerabilidades          |
| `.env.example`                   | Variables de configuración; el `.env` real no se versiona |

## Lo que no se versiona

`.env`, `storage/` (archivos subidos), `node_modules/`, `.next/`, `widget/dist/` y las salidas de Playwright en `docs/qa/frontend/` (reportes y capturas regeneradas en cada ejecución).
