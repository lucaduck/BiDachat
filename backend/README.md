# Backend

API REST con FastAPI, SQLAlchemy asíncrono y PostgreSQL + pgvector. Las rutas (`api/`) validan la entrada y delegan en los servicios (`services/`); los proveedores de IA quedan aislados en `llm/`. La [migración única](../database/migrations/001_bidachat_schema.sql) define el esquema; los modelos no crean ni alteran tablas al arrancar.

## Ejecutar con Docker

Desde la raíz del repositorio, con `.env` configurado:

```powershell
docker compose up -d --build backend
Invoke-RestMethod http://127.0.0.1:8000/api/v1/health
```

Debe responder `{"status":"ok"}`, lo que prueba que la API responde, pero no la base de datos. El puerto 8000 (`BACKEND_PORT`) es solo para diagnóstico local; el navegador usa Nginx en `http://127.0.0.1:3000/api/v1`. Swagger está en `/api/v1/docs` en desarrollo y se desactiva en producción, donde el backend no publica ningún puerto.

Al arrancar, `app.bootstrap` registra los modelos configurados y crea la primera cuenta con `ADMIN_EMAIL` y `ADMIN_PASSWORD` si `users` está vacía. Después se precarga el modelo de embeddings de Ollama (RNF-17).

## Rutas

El catálogo completo está en [Rutas de la API](../docs/api-routes.md), y la sesión JWT en la [guía de autenticación](../docs/authentication.md). Lo esencial:

- **Administrativas:** exigen `Authorization: Bearer <JWT>`. El JWT dura `JWT_ACCESS_TTL_MINUTES` y se renueva con la cookie `HttpOnly` de `/auth/refresh`. Las de `/users` exigen además el perfil de administrador (`require_administrator`); un técnico recibe 403.
- **Consulta pública** `POST /api/v1/chatbots/{chatbot_id}/queries`:
  - Recibe `question`, opcionalmente `image_base64` + `image_mime_type`, `page_context`, `conversation_id` e `identity_token`.
  - Exige un `Origin` autorizado (los fijos de `WIDGET_ALLOWED_ORIGINS` más los gestionados en `/widget-origins`) y admite 10 solicitudes por minuto por cliente.
  - Devuelve JSON o, con `Accept: text/event-stream`, eventos SSE (RF-46). En ambos casos incluye las `sources` citadas (RF-47).
- **Métricas** `GET /api/v1/chatbots/{chatbot_id}/metrics` acepta estos filtros:

  - `started_at` y `ended_at` juntos: fechas ISO con zona; inicio incluido y final excluido.
  - `query_status`: `completed`, `failed` o `processing`.
  - `interval`: `day`, `week` o `month`.
  - `include_series=true`: añade la serie por periodo, con un máximo de 1000 periodos.

  Los periodos sin datos llevan `null` en el tiempo medio, nunca `0`.

## Configuración

`app/core/config.py` lee el `.env` raíz con Pydantic Settings, y las variables del proceso tienen prioridad. Las de cada área están comentadas en [.env.example](../.env.example):

| Área            | Variables principales                                                                                |
| --------------- | ---------------------------------------------------------------------------------------------------- |
| Entorno y datos | `APP_ENV` (`development`, `test`, `production`), `DATABASE_URL`                                      |
| Autenticación   | `JWT_SECRET_KEY` (32+ bytes), `JWT_ACCESS_TTL_MINUTES`, `JWT_REFRESH_TTL_MINUTES`                    |
| Embeddings      | `EMBEDDING_PROVIDER`, `EMBEDDING_MODEL`, `EMBEDDING_DIMENSIONS` (768), `OLLAMA_EMBEDDING_KEEP_ALIVE` |
| Modelos         | `OLLAMA_MODEL`, `VISION_PROVIDER`, `VISION_MODEL`, `EXTERNAL_AI_GATEWAY_PROVIDERS`, `VERTEX_*`       |
| Documentos      | `DOCUMENT_STORAGE_PATH`, `DOCUMENT_MAX_SIZE_BYTES` (20 MiB)                                          |
| Widget          | `WIDGET_ALLOWED_ORIGINS`, `WIDGET_IDENTITY_MASTER_KEY`, `CONVERSATION_*`                             |

La configuración de cada proveedor de IA está en [Proveedores de IA](../docs/ai-providers.md). Los secretos solo viven en el backend; los errores al cliente son genéricos y las trazas quedan en el registro interno (RS-04, RS-09).

## Servicios

| Servicio                                                      | Responsabilidad                                                                             |
| ------------------------------------------------------------- | ------------------------------------------------------------------------------------------- |
| `authentication_service.py`                                   | Login, JWT, rotación y revocación de refresh tokens; contraseñas con scrypt                 |
| `document_service.py`                                         | Valida y guarda los originales en un volumen privado                                        |
| `document_processing_service.py`                              | Extrae texto (PDF, DOCX, TXT, CSV), describe imágenes con `VISION_MODEL` y fragmenta        |
| `rag_knowledge_service.py`                                    | Publica fragmentos y recupera por distancia coseno, filtrando por chatbot (RS-07)           |
| `conversation_service.py`                                     | Orquesta la consulta: memoria, recuperación, prompt con citas `[n]`, streaming y tiempos    |
| `query_service.py`                                            | Registra cada consulta con su modelo, estado y tiempos (total, primer token y recuperación) |
| `conversation_memory_service.py`                              | Memoria acotada por conversación; guarda las respuestas sin las citas                       |
| `metrics_service.py`                                          | Agrega las consultas por chatbot y periodo                                                  |
| `satisfaction_service.py` y `satisfaction_metrics_service.py` | Encuesta voluntaria y sus agregados                                                         |
| `chatbot_deletion_service.py`                                 | Borra un chatbot; sus documentos compartidos pasan al chatbot asociado más antiguo          |

Cada servicio confirma su transacción solo al terminar la operación completa. Si hay una excepción dentro de la sesión, se hace `rollback()`.

## Desarrollo local

Se necesitan Python 3.12+ y [uv](https://docs.astral.sh/uv/). Desde la raíz:

```powershell
uv sync --project backend --locked
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

`uv.lock` fija las versiones y `requirements.txt` las exporta con hashes para Docker. Después de cambiar dependencias, ejecuta desde la raíz:

```powershell
uv export --project backend --no-dev --no-emit-project --locked --output-file backend/requirements.txt
```

## Pruebas

Desde `backend/`:

```powershell
.\.venv\Scripts\python.exe -m pytest -m "not external"
.\.venv\Scripts\ruff.exe check app tests
.\.venv\Scripts\ruff.exe format --check app tests
```

| Marca         | Necesita                                 | Cuándo se ejecuta                        |
| ------------- | ---------------------------------------- | ---------------------------------------- |
| (ninguna)     | Nada: proveedores y transporte simulados | Siempre                                  |
| `integration` | PostgreSQL en `DATABASE_URL`             | Si la variable existe; si no, se omiten  |
| `external`    | Ollama o un proveedor real; puede costar | Solo a mano (`-m external`), nunca en CI |

Las pruebas de integración crean sus propios datos y los borran al terminar. La CI ejecuta `-m "not external"` sobre PostgreSQL + pgvector en Linux. En Windows, unas pocas pruebas fallan por el entorno (bucle de eventos y scripts de respaldo en bash), no por el código. Para un resultado fiable, ejecútalas en Linux o en la CI.
