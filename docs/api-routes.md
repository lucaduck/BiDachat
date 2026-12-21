# Rutas de la API

La API de BIDACHAT usa el prefijo `/api/v1`. FastAPI genera la pantalla
interactiva `/api/v1/docs` a partir de los decoradores de cada ruta, los grupos
(`tags`) y los esquemas Pydantic. Por ese motivo aparecen descripciones de
campos, límites de tamaño, rutas y respuestas: son parte del contrato técnico
que consumen el panel administrativo y el widget.

Las rutas administrativas requieren `Authorization: Bearer <JWT>`. El JWT de
acceso se obtiene con login o renovación y se mantiene solo en memoria. El
refresh token viaja en una cookie `HttpOnly` de mismo origen. Las rutas de cuentas (`/users`)
solo admiten el perfil de administrador; un técnico recibe 403. Las rutas públicas de conversación
pertenecen al widget y limitan las solicitudes por cliente. La documentación interactiva
solo se habilita en desarrollo y pruebas; en producción se desactiva junto con
el documento OpenAPI.

| Método y ruta                                                           | Acceso                                               | Uso                                                                                                                                                                      |
| ----------------------------------------------------------------------- | ---------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `GET /api/v1/health`                                                    | Público                                              | Comprueba que el backend responde.                                                                                                                                       |
| `POST /api/v1/auth/login`                                               | Público                                              | Valida credenciales, devuelve un JWT corto y establece la cookie de renovación.                                                                                          |
| `POST /api/v1/auth/refresh`                                             | Cookie, mismo origen                                 | Rota el refresh token y devuelve otro JWT de acceso.                                                                                                                     |
| `POST /api/v1/auth/logout`                                              | Administrativo, mismo origen                         | Revoca la familia de sesión actual y elimina la cookie.                                                                                                                  |
| `GET /api/v1/users`                                                     | Solo administrador                                   | Lista cuentas, con su perfil, sin hashes ni tokens.                                                                                                                      |
| `POST /api/v1/users`                                                    | Solo administrador                                   | Crea una cuenta con nombre, perfil (`technician` por defecto), fecha de registro y fecha de finalización opcional.                                                       |
| `GET /api/v1/users/{user_id}`                                           | Solo administrador                                   | Consulta los datos públicos de una cuenta.                                                                                                                               |
| `PUT /api/v1/users/{user_id}`                                           | Solo administrador                                   | Actualiza nombre, correo, estado, perfil, fechas o contraseña; protege al último administrador activo y vigente.                                                         |
| `GET /api/v1/widget-origins`                                            | Administrativo                                       | Lista los orígenes del widget agregados desde el panel; los fijos están en `/settings`.                                                                                  |
| `POST /api/v1/widget-origins`                                           | Solo administrador                                   | Autoriza un origen exacto, con nota opcional; se aplica al instante (RF-50).                                                                                             |
| `DELETE /api/v1/widget-origins/{origin_id}`                             | Solo administrador                                   | Quita un origen agregado desde el panel; los fijos del servidor no se pueden quitar.                                                                                     |
| `GET /api/v1/settings`                                                  | Administrativo                                       | Consulta proveedores y límites configurados, sin revelar claves.                                                                                                         |
| `GET /api/v1/llm-models`                                                | Administrativo                                       | Lista los modelos que pueden asignarse a un chatbot.                                                                                                                     |
| `GET /api/v1/chatbots`                                                  | Administrativo                                       | Lista los chatbots.                                                                                                                                                      |
| `POST /api/v1/chatbots`                                                 | Administrativo                                       | Crea un chatbot, con instrucciones y apariencia del widget.                                                                                                              |
| `GET /api/v1/chatbots/{chatbot_id}`                                     | Administrativo                                       | Obtiene un chatbot.                                                                                                                                                      |
| `PUT /api/v1/chatbots/{chatbot_id}`                                     | Administrativo                                       | Actualiza su configuración.                                                                                                                                              |
| `DELETE /api/v1/chatbots/{chatbot_id}`                                  | Administrativo                                       | Elimina el chatbot y sus datos asociados.                                                                                                                                |
| `GET /api/v1/documents`                                                 | Administrativo                                       | Lista fuentes disponibles para volver a asociarlas.                                                                                                                      |
| `GET /api/v1/chatbots/{chatbot_id}/documents`                           | Administrativo                                       | Lista las fuentes asociadas al chatbot.                                                                                                                                  |
| `POST /api/v1/chatbots/{chatbot_id}/documents`                          | Administrativo                                       | Sube y procesa un documento o imagen como conocimiento.                                                                                                                  |
| `POST /api/v1/chatbots/{chatbot_id}/documents/associations`             | Administrativo                                       | Asocia fuentes existentes al chatbot.                                                                                                                                    |
| `DELETE /api/v1/chatbots/{chatbot_id}/documents/{document_id}`          | Administrativo                                       | Quita una fuente del contexto del chatbot.                                                                                                                               |
| `POST /api/v1/chatbots/{chatbot_id}/documents/{document_id}/processing` | Administrativo                                       | Reintenta procesar una fuente fallida o pendiente.                                                                                                                       |
| `GET /api/v1/chatbots/{chatbot_id}/metrics`                             | Administrativo                                       | Consulta consultas, tiempos y estados, con filtros y agrupación.                                                                                                         |
| `POST /api/v1/chatbots/{chatbot_id}/queries`                            | Público, con límite                                  | Recibe la pregunta y una imagen opcional del widget; recupera contexto y devuelve la respuesta con sus fuentes. Con `Accept: text/event-stream` la transmite por partes. |
| `GET /api/v1/chatbots/{chatbot_id}/widget-settings`                     | Público, con origen verificado y límite              | Devuelve el nombre, color, icono y saludo del widget para que el código integrado no cambie (RF-51).                                                                     |
| `POST /api/v1/chatbots/{chatbot_id}/survey-offers`                      | Público, con origen e identidad verificados y límite | Registra una oferta voluntaria tras una respuesta completada.                                                                                                            |
| `POST /api/v1/chatbots/{chatbot_id}/survey-responses`                   | Público, con origen e identidad verificados y límite | Registra una única valoración por conversación.                                                                                                                          |
| `GET /api/v1/chatbots/{chatbot_id}/satisfaction-metrics`                | Administrativo                                       | Agrega ofertas y valoraciones por fecha UTC de oferta.                                                                                                                   |
| `GET /api/v1/chatbots/{chatbot_id}/survey-responses`                    | Administrativo                                       | Lista comentarios con paginación, sin datos de conversación o identidad.                                                                                                 |

El widget envía cada consulta por HTTP `POST` a la API REST. No mantiene una
conexión WebSocket.

**Respuesta transmitida (RF-46).** Si la petición incluye
`Accept: text/event-stream`, la misma ruta responde con Server-Sent Events:

| Evento  | Datos                                 | Cuándo                                                                |
| ------- | ------------------------------------- | --------------------------------------------------------------------- |
| `start` | `query_id`, `conversation_id`         | La consulta fue aceptada                                              |
| `delta` | `text`                                | Cada fragmento de la respuesta, en orden                              |
| `done`  | El mismo objeto que la respuesta JSON | La respuesta terminó                                                  |
| `error` | `detail`                              | El proveedor falló a mitad de la respuesta; la consulta queda fallida |

Sin esa cabecera, la ruta devuelve el JSON completo, como antes.

**Fuentes (RF-47).** La respuesta cita los fragmentos usados con números como
`[1]`, y `sources` lista cada número con el documento y su página
(`{"reference": 1, "document": "ventas.pdf", "page": 3}`). Si las fuentes no
contienen la respuesta, `sources` queda vacío y el texto lo declara.
El cuerpo de la consulta acepta `page_context` opcional, texto plano de hasta
6000 caracteres extraído de la región visible que el sitio anfitrión declara.
Se procesa solo para la respuesta actual y no se guarda en las métricas.

## De dónde salen las descripciones

Las rutas se registran en [backend/app/api/router.py](../backend/app/api/router.py).
Los grupos visibles en Swagger se declaran en `auth.py`, `chatbots.py`,
`queries.py`, `satisfaction.py`, `settings.py` y `users.py`. Las reglas visibles para los datos de entrada,
como tamaños máximos, tipos de imagen y campos obligatorios, provienen de
`backend/app/schemas/`.

La justificación funcional se encuentra en [SRS.md](../SRS.md): autenticación
RF-01 a RF-03 y RF-40 a RF-45; gestión y configuración RF-04 a RF-12; documentos y RAG RF-13
a RF-17; conversación RF-18 a RF-23; métricas RF-24 a RF-27; y personalización
RF-28 a RF-29. El comportamiento técnico y los parámetros de métricas se
explican también en [backend/README.md](../backend/README.md).
