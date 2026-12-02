# Conversaciones del widget

Cubre la memoria entre preguntas, el contexto de la página, la identidad del visitante y la encuesta de satisfacción (RF-37 a RF-39 del [SRS](../SRS.md)).

## Memoria

1. El widget crea un `conversation_id` por chatbot y sitio, lo guarda en `sessionStorage` y lo envía en cada `POST /api/v1/chatbots/{chatbot_id}/queries`.
2. El backend comprueba que la conversación sea del mismo chatbot y origen y que no haya vencido. Si no lo cumple, crea otra sin dar detalles.
3. Al modelo solo se le envían los últimos turnos de texto, marcados como datos no confiables. Las imágenes no se guardan en la memoria.

| Variable                                | Valor por defecto | Qué controla                                      |
| --------------------------------------- | ----------------: | ------------------------------------------------- |
| `CONVERSATION_TTL_HOURS`                |                24 | Vigencia de la conversación en el servidor        |
| `CONVERSATION_MAX_TURNS`                |                12 | Turnos recordados que se envían al modelo         |
| `CONVERSATION_MAX_CHARS`                |             12000 | Caracteres máximos de historial                   |
| `CONVERSATION_CLEANUP_INTERVAL_MINUTES` |                60 | Cada cuánto se borran las conversaciones vencidas |

En el navegador, la conversación se reinicia tras 30 minutos sin uso (`data-idle-minutes`, de 1 a 1440) o con **Nueva conversación**.

Al vencer una conversación se borran sus mensajes, pero las consultas y métricas se conservan. Limpieza manual:

```bash
docker compose exec -T backend python -m app.cleanup_conversations
```

## Respuesta transmitida y fuentes

- **Streaming (RF-46):** el widget pide la respuesta con `Accept: text/event-stream` y la va mostrando mientras el modelo la genera. Si el flujo se corta, conserva el texto recibido y lo marca como «Respuesta incompleta».
- **Fuentes (RF-47):** cada fragmento de documento se entrega al modelo numerado (`[1] Documento: ventas.pdf, página 3`). El modelo cita esos números y el widget muestra debajo la lista «Fuentes». Si no hay evidencia, la respuesta lo dice y no muestra fuentes.
- Los números de cita se quitan antes de guardar la respuesta en la memoria, porque solo tienen sentido en la respuesta actual.

## Contexto de la página

El integrador indica qué zona del dashboard puede leer el widget con `data-context-selector`. En cada pregunta el widget toma el texto visible de esa zona, sin botones ni elementos marcados con `data-bidachat-ignore`, hasta 6000 caracteres.

## Identidad opcional del visitante

Por defecto el visitante es anónimo. Si el dashboard ya tiene usuarios autenticados, puede firmar una identidad seudónima:

1. Define `WIDGET_IDENTITY_MASTER_KEY` en el `.env` del backend y autoriza el sitio en **Configuración → Orígenes externos autorizados** (o en `WIDGET_ALLOWED_ORIGINS`).
2. Genera una clave para ese chatbot y sitio, y guárdala solo en el servidor del dashboard:

   ```bash
   umask 077
   docker compose exec -T backend python -m app.widget_identity_key \
     <chatbot_id> https://dashboard.ejemplo.com > /ruta/privada/bidachat-widget-signing-key
   ```

3. El servidor del dashboard expone un endpoint propio que devuelve `{"token": "..."}` para el usuario autenticado (hay un ejemplo en [examples/sign_widget_identity.py](examples/sign_widget_identity.py)). Los tokens duran 5 minutos.
4. Añade al script del widget `data-identity-endpoint="/api/bidachat-identity"`.
5. Si el usuario cierra sesión sin recargar la página, ejecuta `window.dispatchEvent(new Event("bidachat:identity-changed"))`.

Nunca uses el correo como identidad ni pongas la clave en el navegador.

## Encuesta de satisfacción

Es voluntaria y aparece al pulsar **Finalizar conversación** después de recibir al menos una respuesta.

| Ruta (bajo `/api/v1`)                     | Quién la usa | Para qué                                                                                                      |
| ----------------------------------------- | ------------ | ------------------------------------------------------------------------------------------------------------- |
| `POST /chatbots/{id}/survey-offers`       | Widget       | Registrar que se ofreció la encuesta                                                                          |
| `POST /chatbots/{id}/survey-responses`    | Widget       | Enviar la puntuación (1–5), la resolución y la claridad (opcionales) y un comentario de hasta 1000 caracteres |
| `GET /chatbots/{id}/satisfaction-metrics` | Panel        | Indicadores por día, semana o mes                                                                             |
| `GET /chatbots/{id}/survey-responses`     | Panel        | Comentarios paginados                                                                                         |

Las rutas del widget exigen un `Origin` autorizado y admiten 20 solicitudes por minuto. Una valoración ya enviada no se puede cambiar (devuelve 409).

**Cómo se calcula:**

- **Participación** = respuestas / encuestas ofrecidas.
- **CSAT** = puntuaciones de 4 o 5 / respuestas.
- **Claridad y resolución** solo se calculan con quienes respondieron esos campos.
- Sin datos suficientes, el panel muestra «Sin datos».

**Retención:** los comentarios se borran a los 90 días; las puntuaciones se conservan mientras exista el chatbot.
