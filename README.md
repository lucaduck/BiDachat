# BIDACHAT

BIDACHAT permite a investigadores de BI-DATA crear, configurar e integrar asistentes conversacionales en dashboards. El panel administra chatbots, fuentes de conocimiento y métricas. Un widget JavaScript envía preguntas y capturas a una API REST; el backend recupera contexto y consulta el modelo configurado.

La aplicación usa Next.js, FastAPI, PostgreSQL con pgvector y Ollama en Docker. Puede utilizar API externas de IA configuradas; backend, base de datos y archivos documentales permanecen en infraestructura controlada. La [arquitectura](docs/architecture.md) explica los límites entre componentes.

## Arranque local

Se necesitan Docker Engine con Compose y capacidad para ejecutar los modelos configurados. Desde la raíz del repositorio:

```bash
cp .env.example .env
```

Edita `.env`: establece `POSTGRES_PASSWORD`, `ADMIN_EMAIL`, `ADMIN_PASSWORD` y
un `JWT_SECRET_KEY` aleatorio de al menos 32 bytes; revisa los límites de CPU y
memoria para tu equipo y los modelos de Ollama. `ADMIN_EMAIL` y
`ADMIN_PASSWORD` solo crean la primera cuenta cuando `users` está vacía. Los
valores iniciales del ejemplo corresponden al entorno de desarrollo de
referencia, donde Docker ve 7,7 GiB de RAM. `.env` contiene secretos y está
excluido de Git.

```bash
docker compose config --quiet
docker compose up -d database ollama
docker compose exec ollama ollama pull embeddinggemma:300m
docker compose exec ollama ollama pull qwen3-vl:2b-instruct
docker compose up -d --build
docker compose ps
```

Abre `http://127.0.0.1:3000` y entra con `ADMIN_EMAIL` y `ADMIN_PASSWORD`. Si después cambias la contraseña desde Configuración, vale la nueva: editar `.env` no modifica una cuenta ya creada.

### Puertos

Todos los puertos publicados escuchan solo en `127.0.0.1`.

| Servicio   | URL o puerto en el equipo                  | Variable        | Producción             |
| ---------- | ------------------------------------------ | --------------- | ---------------------- |
| Panel      | `http://127.0.0.1:3000` (Nginx)            | `FRONTEND_PORT` | Único puerto publicado |
| API        | `http://127.0.0.1:3000/api/v1` (vía Nginx) | —               | Igual, vía Nginx       |
| Swagger    | `http://127.0.0.1:3000/api/v1/docs`        | —               | Desactivado            |
| FastAPI    | `http://127.0.0.1:8000` (diagnóstico)      | `BACKEND_PORT`  | No publicado           |
| PostgreSQL | `127.0.0.1:5433` (contenedor: 5432)        | `POSTGRES_PORT` | No publicado           |
| Ollama     | Solo red Docker: `ollama:11434`            | —               | Solo red Docker        |
| LiteLLM    | Solo red Docker: `litellm:4000`            | —               | Solo red Docker        |

`/api/v1/health` comprueba que la API responde, no la base de datos.

El panel utiliza JWT de acceso corto solo en memoria y un refresh token
rotatorio en cookie `HttpOnly`. Hay dos perfiles: **técnico**, que usa todo el
panel, y **administrador**, que además gestiona las cuentas en el módulo
**Cuentas**. Cada cuenta tiene nombre, fecha de registro y una fecha de
finalización opcional que bloquea el acceso al vencer. Consulta la
[guía de autenticación](docs/authentication.md) antes de desplegar o rotar secretos.

El modelo inicial `qwen3-vl:2b-instruct` responde consultas de texto. Las **imágenes como fuentes de conocimiento** requieren configurar `VISION_PROVIDER` y un modelo visual compatible en `VISION_MODEL` (Ollama, Gemini, OpenAI, OpenRouter o Vertex); la imagen adjunta en una conversación también requiere que el modelo de respuesta seleccionado admita visión. Consulta [Ollama local](docs/ai-providers.md) antes de probar esos casos.

El widget conserva memoria textual anónima por chatbot y origen durante la sesión del navegador. El backend limita la ventana mediante `CONVERSATION_TTL_HOURS`, `CONVERSATION_MAX_TURNS` y `CONVERSATION_MAX_CHARS`; no guarda las imágenes como memoria. La limpieza de conversaciones vencidas se ejecuta al iniciar el backend y cada `CONVERSATION_CLEANUP_INTERVAL_MINUTES` (60 minutos por defecto). Conserva las consultas y métricas. La misma tarea elimina comentarios de satisfacción después de 90 días, manteniendo ofertas y puntuaciones. También puede ejecutarse manualmente:

```bash
docker compose exec -T backend python -m app.cleanup_conversations
```

La [guía de memoria conversacional](docs/conversations.md) explica los límites, el reinicio de conversación y la identidad firmada opcional. Una sesión anónima identifica una conversación del navegador; no acredita la identidad de una persona.

Vertex admite un catálogo explícito mediante `VERTEX_MODELS` y usa `VERTEX_MODEL` como selección predeterminada. Cada modelo debe comprobarse en el proyecto de Google antes de exponerlo en el editor; consulta la [guía de Vertex AI](docs/ai-providers.md#vertex-ai).

Los proveedores externos de generación pueden pasar por el gateway LiteLLM
privado mediante `EXTERNAL_AI_GATEWAY_PROVIDERS`. Ollama y embeddings siguen
directos; consulta la [guía del gateway](docs/ai-providers.md) antes de
activar proveedores o trasladar credenciales.

Para comprobar el widget en la instalación local, crea un chatbot y abre `/widget-example.html?chatbot_id=UUID`. Para probarlo en otro sitio, sigue la [guía del widget](widget/README.md) y autoriza el origen exacto del sitio (esquema, dominio y puerto) en **Configuración → Orígenes externos autorizados**, sin reiniciar nada. `WIDGET_ALLOWED_ORIGINS` guarda los orígenes fijos del servidor, incluido el del panel para la vista previa. La API rechaza consultas sin `Origin`, con un origen no autorizado o con la lista vacía. Esta comprobación no sustituye la autenticación. `widget/example/` contiene la página de prueba; el build copia una versión a `frontend/public/` para la integración local.

Tras una respuesta, «Finalizar conversación» ofrece una encuesta voluntaria. El panel Métricas muestra participación y satisfacción filtradas por chatbot y periodo; los comentarios solo son visibles con sesión administrativa. La [guía de satisfacción](docs/conversations.md#encuesta-de-satisfacción) explica el contrato, denominadores, retención y pruebas.

## Mapa del repositorio

| Ruta                                         | Responsabilidad                                                |
| -------------------------------------------- | -------------------------------------------------------------- |
| [`frontend/`](frontend/)                     | Panel Next.js, componentes, cliente API y pruebas de interfaz. |
| [`backend/`](backend/)                       | FastAPI, lógica, RAG, proveedores y pruebas.                   |
| [`widget/`](widget/)                         | Script embebible y página de ejemplo.                          |
| [`database/`](database/)                     | Migración SQL única y comprobaciones de esquema.               |
| [`docker/`](docker/) y `docker-compose*.yml` | Imágenes, Nginx y despliegue.                                  |
| [`docs/`](docs/README.md)                    | Guías, referencias, arquitectura y evidencia de pruebas.       |
| [`openspec/`](openspec/)                     | Propuestas y tareas de cambios.                                |

El [mapa detallado](docs/project-structure.md) explica qué contiene cada carpeta.

## Documentación y colaboración

- [Índice de documentación](docs/README.md): guías por tarea, referencias, explicaciones y evidencia.
- [SRS](SRS.md): requisitos y criterios de aceptación.
- [Reglas de implementación](AGENTS.md) y [guía de contribución](CONTRIBUTING.md).
- [Rutas de la API](docs/api-routes.md) y [diseño de datos](docs/database-design.md).
- [Despliegue con GitHub Actions](docs/deployment/github-actions.md) y [proxy inverso](docs/deployment/reverse-proxy.md).
- [Proveedores de IA](docs/ai-providers.md) y [conversaciones del widget](docs/conversations.md).

El código y la [migración única](database/migrations/001_bidachat_schema.sql) muestran la implementación; `SRS.md` mantiene los requisitos. Las [evidencias de prueba](docs/qa/README.md) registran resultados de versiones y entornos concretos. No se presentan como garantía de un despliegue posterior.
