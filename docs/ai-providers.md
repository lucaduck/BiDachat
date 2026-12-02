# Proveedores de IA

BIDACHAT usa tres tipos de modelo, y cada uno se configura por separado:

| Modelo         | Para qué sirve                          | Dónde se elige                                     |
| -------------- | --------------------------------------- | -------------------------------------------------- |
| Conversacional | Responder preguntas                     | En cada chatbot (panel → Comportamiento)           |
| Visión         | Describir imágenes subidas como fuentes | `VISION_PROVIDER` y `VISION_MODEL` en `.env`       |
| Embeddings     | Convertir texto en vectores para el RAG | `EMBEDDING_PROVIDER` y `EMBEDDING_MODEL` en `.env` |

Solo el backend habla con los proveedores. El panel y el widget nunca ven claves ni modelos.

```text
Panel / widget → FastAPI ─┬─ Ollama (local, dentro de Docker)
                          └─ LiteLLM (gateway privado) → Gemini · Vertex AI · OpenAI · OpenRouter
```

> Cambiar el modelo conversacional o el de visión no obliga a reprocesar documentos. Cambiar el de embeddings sí.

## Opción 1: Ollama local

No necesita claves ni internet. Ollama corre como servicio de Docker (`http://ollama:11434`), sin puerto publicado.

| Perfil (`OLLAMA_ACCELERATION`) | Modelo conversacional  | Uso recomendado                         |
| ------------------------------ | ---------------------- | --------------------------------------- |
| `cpu`                          | `qwen3:1.7b`           | VPS sin GPU; solo texto                 |
| `gpu`                          | `qwen3-vl:2b-instruct` | Equipo con GPU NVIDIA; texto e imágenes |

Embeddings: `embeddinggemma:300m` (768 dimensiones).

```bash
docker compose up -d ollama
docker compose exec ollama ollama pull embeddinggemma:300m
docker compose exec ollama ollama pull qwen3:1.7b
docker compose up -d --build backend frontend
```

Descarga los modelos **antes** de iniciar el backend. Con GPU añade `-f docker-compose.gpu.yml`; en producción el script de despliegue lo hace solo.

```dotenv
EMBEDDING_PROVIDER=ollama
EMBEDDING_MODEL=embeddinggemma:300m
EMBEDDING_DIMENSIONS=768
OLLAMA_ACCELERATION=cpu
OLLAMA_MODEL=qwen3:1.7b
```

Si `VISION_MODEL` queda vacío se reutiliza `OLLAMA_MODEL`. Si ese modelo no entiende imágenes, la carga de imágenes falla con un error claro.

**Velocidad de recuperación (RNF-17).** `OLLAMA_EMBEDDING_KEEP_ALIVE=-1` (valor por defecto) mantiene cargado el modelo de embeddings, y el backend lo precarga al arrancar. Medido en CPU: el embedding de una pregunta tarda unos 0,1 a 0,4 s con el modelo cargado, frente a 3 a 19 s si se carga en cada consulta (`0`). Mantenerlo cargado ocupa la memoria del modelo de forma permanente; acepta también una duración, como `30m`. El modelo conversacional de Ollama sigue liberándose después de cada respuesta.

## Opción 2: APIs externas mediante LiteLLM

LiteLLM es un gateway privado dentro de Docker: no publica puertos, no guarda mensajes y solo acepta al backend (`LITELLM_MASTER_KEY`). No tiene reintentos ni respaldo automático.

```dotenv
EXTERNAL_AI_GATEWAY_PROVIDERS=gemini,openai,openrouter,vertex
GEMINI_MODEL=gemini-2.5-flash
OPENAI_MODEL=gpt-4.1-mini
OPENROUTER_MODEL=openai/gpt-4.1-mini
LITELLM_MASTER_KEY=<32 caracteres o más>
```

Incluye solo los proveedores que tengan clave (`GEMINI_API_KEY`, `OPENAI_API_KEY`, `OPENROUTER_API_KEY`). Para ofrecer varios modelos de un proveedor usa la variante en plural (`GEMINI_MODELS=a,b`).

```bash
docker compose --profile ai-gateway up -d --wait litellm
```

### Vertex AI

Requiere un proyecto de Google Cloud con facturación, la API `aiplatform.googleapis.com` y una cuenta de servicio con el rol `roles/aiplatform.user`. Guarda su JSON **fuera del repositorio**.

```bash
python3 docker/litellm/configure-local.py \
  --credentials /ruta/privada/cuenta-de-servicio.json \
  --model gemini-3.1-flash-lite --location global

docker compose -f docker-compose.yml -f docker-compose.vertex.yml \
  --profile ai-gateway up -d --wait litellm
docker compose exec -T litellm python /app/bidachat/verify.py            # autenticación, sin costo
docker compose exec -T litellm python /app/bidachat/verify.py --generate # una respuesta real (con costo)
```

| Variable                               | Uso                                                                |
| -------------------------------------- | ------------------------------------------------------------------ |
| `VERTEX_ENABLED`                       | `true` para habilitar Vertex                                       |
| `VERTEX_PROJECT`, `VERTEX_LOCATION`    | Proyecto y ubicación (por ejemplo, `global`)                       |
| `VERTEX_MODEL`, `VERTEX_MODELS`        | Modelo por defecto y lista seleccionable (debe incluir el primero) |
| `VERTEX_CREDENTIALS_FILE`              | Ruta absoluta del JSON en el host                                  |
| `LITELLM_CPUS`, `LITELLM_MEMORY_LIMIT` | Límites obligatorios del contenedor                                |

Para describir imágenes con Vertex: `VISION_PROVIDER=vertex` y `VISION_MODEL` igual a `VERTEX_MODEL`.

**Para desactivarlo:** reasigna los chatbots a otro proveedor, pon `VERTEX_ENABLED=false`, quita `vertex` de `EXTERNAL_AI_GATEWAY_PROVIDERS` y recrea el backend. Las consultas antiguas conservan el modelo con el que se respondieron.

## Cambiar el modelo de embeddings

No mezcles vectores de modelos distintos, aunque tengan las mismas dimensiones. Tras cambiar `EMBEDDING_*`, reprocesa sin consultas en curso:

```bash
docker compose exec backend python -m app.reindex_documents
```

## Diagnóstico rápido

| Síntoma                          | Revisar                                                                        |
| -------------------------------- | ------------------------------------------------------------------------------ |
| El modelo no aparece en el panel | Que esté descargado (Ollama) o declarado en `*_MODEL(S)` y el backend recreado |
| Error 401 en LiteLLM             | `LITELLM_MASTER_KEY` distinta entre backend y gateway                          |
| Error 403 o 429 en Vertex        | Permisos o API sin habilitar; cuota agotada                                    |
| Las imágenes fallan al cargarse  | `VISION_MODEL` sin capacidad visual                                            |

```bash
docker compose ps
docker compose exec ollama ollama list
docker compose logs --tail=50 backend litellm
```
