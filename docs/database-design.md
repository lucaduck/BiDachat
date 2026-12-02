# Base de datos

BIDACHAT usa una sola base **PostgreSQL 16 + pgvector**. Solo el backend (FastAPI) accede a ella. El esquema completo está en una única migración: [`001_bidachat_schema.sql`](../database/migrations/001_bidachat_schema.sql). La guía [`database/README.md`](../database/README.md) explica cómo aplicarla.

![Modelo entidad-relación](diagrams/database-erd.png)

Fuente editable del diagrama: [`diagrams/database-erd.mmd`](diagrams/database-erd.mmd).

## Tablas

Son 13 tablas de dominio, más `schema_migrations`, que registra la versión aplicada.

| Grupo         | Tabla                   | Qué guarda                                                                                             |
| ------------- | ----------------------- | ------------------------------------------------------------------------------------------------------ |
| Acceso        | `users`                 | Cuentas del panel: nombre, email único, contraseña cifrada, perfil y fechas de registro y finalización |
|               | `auth_sessions`         | Refresh tokens JWT (solo su hash), con rotación por familia y revocación                               |
|               | `login_attempts`        | Intentos fallidos de acceso, para bloquear ataques de fuerza bruta                                     |
| Configuración | `llm_models`            | Catálogo de pares proveedor/modelo que se pueden elegir                                                |
|               | `chatbots`              | Nombre, instrucciones, modelo configurado y apariencia del widget (`widget_settings`)                  |
| Conocimiento  | `documents`             | Fuentes subidas: archivo privado, estado de procesamiento y perfil de embeddings                       |
|               | `chatbot_documents`     | Qué chatbots pueden usar cada documento (relación N:M)                                                 |
|               | `document_chunks`       | Fragmentos de texto con su vector de 768 dimensiones                                                   |
| Uso           | `queries`               | Cada pregunta: estado, modelo que respondió y tiempos (total, primer token, recuperación)              |
|               | `conversations`         | Memoria temporal del widget por chatbot, origen e identidad                                            |
|               | `conversation_messages` | Turnos recordados (pregunta y respuesta)                                                               |
|               | `conversation_feedback` | Encuesta de satisfacción de cada conversación                                                          |
|               | `widget_origins`        | Orígenes externos autorizados para el widget, gestionados desde el panel                               |

## Reglas principales

**Aislamiento por chatbot.** La búsqueda vectorial solo considera los documentos vinculados al chatbot en `chatbot_documents`:

```sql
SELECT c.content, c.embedding <=> :query_embedding AS distance
FROM document_chunks c
JOIN documents d ON d.id = c.document_id
JOIN chatbot_documents cd ON cd.document_id = d.id
WHERE cd.chatbot_id = :chatbot_id
  AND d.status = 'ready'
  AND d.embedding_model = :embedding_model
ORDER BY distance
LIMIT :top_k;   -- 5 por defecto, 2 con Ollama
```

**Estados controlados.** Restricciones `CHECK` impiden combinaciones imposibles:

- `documents`: `pending → processing → ready` o `failed` (con `error_code`).
- `queries`: `processing → completed` (con respuesta y duración) o `failed`.

**Documentos compartidos.** `documents.chatbot_id` indica en qué chatbot se subió el documento. Al eliminar ese chatbot, si otro sigue usando el documento, este pasa al chatbot asociado más antiguo. Solo se borran los documentos que nadie más usa.

**Historial de modelos.** Un par proveedor/modelo no se puede editar (lo impide un trigger). Cada consulta guarda en `executed_llm_model_id` el modelo que realmente respondió, aunque después cambie la configuración del chatbot.

**Métricas sin contadores.** Las métricas se calculan a partir de `queries` (totales, completadas, fallidas, tiempo medio). No hay una tabla `metrics` que mantener sincronizada.

**Borrado en cascada.** Eliminar un chatbot borra sus consultas, conversaciones, encuestas y asociaciones. Los archivos privados se eliminan después de confirmar la transacción.

## Normalización

El esquema cumple la **3FN y la FNBC** en sus tablas principales:

- Los valores son atómicos.
- Cada tabla tiene clave primaria `uuid`, y la única clave compuesta, la de `chatbot_documents`, no tiene atributos propios.
- Proveedores y modelos están separados en `llm_models`.
- `document_chunks` no repite el chatbot.

Hay seis redundancias deliberadas:

| Redundancia                                                           | Por qué se mantiene                                                                                    |
| --------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------ |
| `queries.response_time_ms` (derivable de las fechas)                  | Se mide dentro del proceso y simplifica las métricas                                                   |
| `conversation_messages` copia la pregunta y la respuesta de `queries` | La memoria expira; las consultas se conservan para métricas                                            |
| `chatbots.widget_settings` en JSON                                    | Se lee y escribe completo; Pydantic lo valida                                                          |
| `queries.chatbot_id` (coincide con el de su conversación)             | La conversación es opcional y, al expirar, `conversation_id` queda en `NULL`; la métrica no se pierde  |
| `conversation_feedback.chatbot_id` (ídem)                             | La valoración sobrevive a la conversación, así que necesita su propio chatbot                          |
| `documents.chatbot_id` junto a `chatbot_documents`                    | No es derivable: identifica al dueño del archivo, mientras que la relación N:M dice quién puede usarlo |

`conversation_feedback.conversation_id` no tiene clave foránea a propósito: así la valoración sobrevive cuando la memoria de la conversación expira.

La base no impone la coincidencia de los `chatbot_id` repetidos; lo hacen los servicios, que siempre los toman de la misma conversación o del mismo chatbot. En diciembre de 2026 se comprobó con los datos reales que no había ninguna fila incoherente: ni consultas, encuestas o mensajes con otro chatbot que su conversación, ni documentos cuyo dueño no los tuviera asociados.

`created_at` solo se escribe al crear la fila; las modificaciones actualizan `updated_at` desde el servicio. Las sesiones se buscan por `(user_id, family_id)`, cuyo índice también sirve para buscar solo por `user_id`.

## Ciclo de un documento y de una consulta

1. **Carga:** se valida el tipo y el tamaño (documentos de hasta 20 MiB; imágenes de hasta 4 MiB), se guarda el archivo y se crea la fila `pending`.
2. **Procesamiento:** pasa a `processing`. Los fragmentos se insertan todos juntos en una transacción corta, y el documento pasa a `ready` o `failed`. Ver [procesamiento RAG](diagrams/rag-document-processing.png).
3. **Consulta:** se registra `processing` con el modelo configurado. Al terminar se guardan la respuesta, el estado y tres tiempos, todos medidos en el backend:
   - `response_time_ms`: desde que llega la petición hasta que la respuesta está completa.
   - `first_token_ms` (RNF-16): desde que llega la petición hasta el primer fragmento transmitido.
   - `retrieval_ms` (RNF-17): embedding de la pregunta más la búsqueda de los K fragmentos.

## Comprobación

`database/tests/verify_initial_schema.sql` verifica tablas, claves foráneas, estados, unicidades, dimensión de los vectores y cascadas. Las pruebas de integración del backend se ejecutan contra PostgreSQL real con pgvector, no contra SQLite.
