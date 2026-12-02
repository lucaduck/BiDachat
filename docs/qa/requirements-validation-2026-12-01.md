# Validación de requisitos — 1 de diciembre de 2026

Estado de cada requisito del [SRS](../../SRS.md) según la evidencia disponible el 1 de diciembre de 2026. Sirve para revisarlos uno a uno.

## Entorno y método

- **Código:** rama `develop`, commit `6c2b57e`.
- **Entorno:** Docker local, reconstruido desde ese commit. Todos los servicios estaban sanos.
- **Datos:** reales. Había 10 chatbots, 218 fragmentos con embedding y dos cuentas administrativas, más una temporal que se creó y borró durante la prueba.
- **Modelos:** Vertex AI `gemini-3.1-flash-lite`, y `embeddinggemma:300m` en Ollama.

| Evidencia       | Qué es                                                                                                                                                                          |
| --------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Vivo**        | Prueba de punta a punta hecha hoy a través de Nginx (`http://127.0.0.1:3000`), con datos y modelo reales: 26 comprobaciones, todas aprobadas en el chatbot «Dashboard Lucaduck» |
| **Integración** | Pruebas de pytest contra PostgreSQL + pgvector reales (`-m integration`)                                                                                                        |
| **Unitarias**   | Pruebas de pytest con proveedores simulados: 162 aprobadas hoy. Los 2 fallos son del entorno Windows (script de backup en bash y una regresión de CSV), no del código           |
| **Navegador**   | Playwright: 54 de 54 recorridos aprobados el 01/12, con la API simulada                                                                                                         |
| **Manual**      | Revisión en el navegador o en el código, sin prueba automática                                                                                                                  |

### Qué significa el porcentaje

El porcentaje mide **cuánta evidencia hay**, no la calidad del requisito. Nada se garantiza para el VPS de producción: todo se comprobó en local.

| %         | Criterio                                                                                                            |
| --------- | ------------------------------------------------------------------------------------------------------------------- |
| **100**   | Funciona hoy en vivo, con datos reales, y además tiene pruebas automáticas                                          |
| **90–95** | Pruebas automáticas aprobadas (integración o navegador), pero no se ejercitó en vivo hoy; o vivo con un hueco menor |
| **70–85** | Implementado y probado, con una limitación conocida o evidencia incompleta                                          |
| **≤ 50**  | Falta la medición formal que exige el SRS                                                                           |

### Perfiles

- **Administrador:** Investigador / Administrador, que usa el panel (UC-01 a UC-05, UC-08 y UC-09).
- **Usuario final:** usuario final del chatbot, que usa el widget en el dashboard (UC-06 y UC-07).
- **Sistema:** comportamiento interno sin actor directo.

## Requisitos funcionales

| ID    | Requisito (resumen)                                    | Perfil        | %   | Evidencia                                                                                                                                                                        |
| ----- | ------------------------------------------------------ | ------------- | --- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| RF-01 | Iniciar sesión                                         | Administrador | 100 | Vivo: credenciales correctas 200, incorrectas 401. Integración y navegador                                                                                                       |
| RF-02 | Restringir funciones administrativas                   | Administrador | 100 | Vivo: ruta administrativa sin token 401. Integración                                                                                                                             |
| RF-03 | Cerrar sesión                                          | Administrador | 100 | Vivo: logout 204 y el mismo token pasa a 401                                                                                                                                     |
| RF-04 | Crear chatbot                                          | Administrador | 90  | Integración (CRUD) y navegador. Hoy no se creó ninguno en vivo, para no alterar los datos                                                                                        |
| RF-05 | Consultar chatbots                                     | Administrador | 100 | Vivo: lista 10 chatbots                                                                                                                                                          |
| RF-06 | Editar chatbot                                         | Administrador | 90  | Integración y navegador                                                                                                                                                          |
| RF-07 | Eliminar chatbot                                       | Administrador | 90  | Integración, incluido el caso de documentos compartidos (`d70a45d`)                                                                                                              |
| RF-08 | Elegir proveedor y modelo por chatbot                  | Administrador | 95  | Vivo: catálogo con Ollama, OpenAI, OpenRouter y Vertex. Navegador: el filtro por proveedor funciona                                                                              |
| RF-09 | Asociar y quitar fuentes sin borrar compartidas        | Administrador | 90  | Integración y navegador («shared source can be removed…»)                                                                                                                        |
| RF-10 | Generar el código de integración                       | Administrador | 95  | Vivo: el script del widget se sirve. Navegador: copiar el código y la alternativa manual                                                                                         |
| RF-11 | Instrucciones de comportamiento                        | Administrador | 100 | Vivo: el chatbot obedece su instrucción de pedir el nombre del usuario                                                                                                           |
| RF-12 | Recibir imágenes y capturas (incluido pegar)           | Usuario final | 95  | Vivo: con una imagen roja responde «Rojo» (tras corregir `6c2b57e`). Navegador: pegar, quitar y permiso denegado                                                                 |
| RF-13 | Cargar documentos e imágenes como fuentes              | Administrador | 85  | Fuentes reales en estado `ready`. Unitarias de ingesta. Hoy no se subió ningún archivo nuevo                                                                                     |
| RF-14 | Procesar documentos para recuperación semántica        | Sistema       | 100 | Vivo: 116 de 116 fragmentos del chatbot tienen embedding                                                                                                                         |
| RF-15 | Almacenar vectores                                     | Sistema       | 100 | Vivo: vectores de 768 dimensiones en pgvector                                                                                                                                    |
| RF-16 | Recuperar información relevante                        | Sistema       | 100 | Vivo: la respuesta cita 5 fragmentos recuperados en 249 ms                                                                                                                       |
| RF-17 | Aislar las fuentes de cada chatbot                     | Sistema       | 95  | Integración (aislamiento RAG). Vivo: un chatbot sin documentos de simulación no recibe esos fragmentos                                                                           |
| RF-18 | Consultar en lenguaje natural                          | Usuario final | 100 | Vivo                                                                                                                                                                             |
| RF-19 | Incorporar información visual                          | Usuario final | 95  | Vivo con imagen. Navegador: la captura de pantalla con permiso denegado                                                                                                          |
| RF-20 | Combinar pregunta, documentos e imagen                 | Sistema       | 90  | Vivo. Corregido hoy: antes el modelo podía ignorar la imagen                                                                                                                     |
| RF-21 | Enviar el contexto al modelo configurado               | Sistema       | 100 | Vivo con Vertex. Unitarias por proveedor                                                                                                                                         |
| RF-22 | Devolver la respuesta en la interfaz                   | Usuario final | 100 | Vivo                                                                                                                                                                             |
| RF-23 | Usar el chatbot desde el dashboard                     | Usuario final | 95  | Vivo: `/widget-example.html`. Navegador: página anfitriona externa                                                                                                               |
| RF-24 | Registrar las consultas                                | Sistema       | 100 | Vivo: cada consulta queda guardada                                                                                                                                               |
| RF-25 | Registrar el tiempo de respuesta                       | Sistema       | 100 | Vivo: total, primer token y recuperación                                                                                                                                         |
| RF-26 | Asociar las métricas al chatbot                        | Sistema       | 100 | Vivo: las métricas del chatbot suben +4 tras 4 consultas                                                                                                                         |
| RF-27 | Ver métricas con gráficos y filtros                    | Administrador | 95  | Vivo: la API devuelve la serie por día. Navegador: gráficos, filtros y tabla                                                                                                     |
| RF-28 | Configurar color, icono y bienvenida del widget        | Administrador | 90  | Navegador («create, personalize, save and reopen») e integración                                                                                                                 |
| RF-29 | Vista previa del widget                                | Administrador | 90  | Navegador                                                                                                                                                                        |
| RF-30 | Respuestas con formato seguro                          | Usuario final | 90  | Navegador («readable lists without exposing markup»)                                                                                                                             |
| RF-31 | Enviar el contexto visible de la página                | Usuario final | 90  | Navegador («external host sends only current selected visible page context»). Unitarias                                                                                          |
| RF-32 | Memoria de la conversación                             | Usuario final | 100 | Vivo: «¿Cómo me llamo?» → «Ana.» Integración                                                                                                                                     |
| RF-33 | Contexto de la página de prueba                        | Administrador | 90  | Navegador                                                                                                                                                                        |
| RF-34 | Nueva conversación y reinicio por inactividad          | Usuario final | 90  | Navegador (`widget-memory`)                                                                                                                                                      |
| RF-35 | Identidad anónima firmada                              | Usuario final | 90  | Unitarias y navegador. Sin un sitio anfitrión real que firme                                                                                                                     |
| RF-36 | Limpieza periódica de conversaciones                   | Sistema       | 85  | Unitarias. Se ejecuta al arrancar y cada 60 min; hoy no se observó en vivo                                                                                                       |
| RF-37 | Encuesta de satisfacción                               | Usuario final | 90  | Navegador (omitir, enviar y reintento tras un error de red) e integración                                                                                                        |
| RF-38 | Ver métricas de satisfacción                           | Administrador | 95  | Vivo: el endpoint responde 200. Integración                                                                                                                                      |
| RF-39 | Retención de valoraciones y comentarios                | Sistema       | 85  | Integración y unitarias. El plazo de 90 días no se observó en vivo                                                                                                               |
| RF-40 | Varias cuentas administrativas                         | Administrador | 95  | Vivo: lista 2 cuentas. Navegador: crear una cuenta                                                                                                                               |
| RF-41 | Gestionar cuentas sin exponer hashes                   | Administrador | 95  | Vivo: la respuesta no contiene contraseñas. Integración                                                                                                                          |
| RF-42 | No desactivar la última cuenta activa                  | Administrador | 90  | Integración                                                                                                                                                                      |
| RF-43 | JWT corto y refresh token en cookie protegida          | Administrador | 100 | Vivo: cookie `HttpOnly` y `SameSite=Strict`                                                                                                                                      |
| RF-44 | Renovar sesión y detectar la reutilización             | Administrador | 100 | Vivo: renovar 200; reutilizar el token anterior 401 y la sesión queda revocada                                                                                                   |
| RF-45 | Revocar sesiones al cerrar, desactivar o cambiar clave | Administrador | 95  | Vivo: logout. Integración: desactivación y cambio de contraseña                                                                                                                  |
| RF-46 | Respuesta transmitida (streaming)                      | Usuario final | 95  | Vivo: eventos SSE `start` → `delta` ×10 → `done`. La vista en el widget solo se probó a mano el 30/11                                                                            |
| RF-47 | Indicar las fuentes o declarar que no hay evidencia    | Usuario final | 80  | Vivo: cita los documentos, y sin evidencia lo declara sin inventar fuentes. **Limitación:** ningún fragmento PDF guarda su página (0 de 218), así que nunca se muestra la página |

## Requisitos no funcionales

| ID     | Requisito (resumen)                        | Perfil        | %   | Evidencia                                                                                                                                  |
| ------ | ------------------------------------------ | ------------- | --- | ------------------------------------------------------------------------------------------------------------------------------------------ |
| RNF-01 | Solo REST, sin WebSocket ni acceso a la BD | Sistema       | 100 | Vivo y revisión de código: el widget usa `POST` y SSE                                                                                      |
| RNF-02 | Widget independiente del dashboard         | Usuario final | 95  | JavaScript sin dependencias y Shadow DOM. Navegador: página anfitriona externa                                                             |
| RNF-03 | Despliegue reproducible con Docker         | Sistema       | 95  | Reconstruido hoy y todo sano. El VPS no se comprobó                                                                                        |
| RNF-04 | Componentes desacoplados (SOA)             | Sistema       | 90  | Revisión de arquitectura (rutas → servicios → `llm/`). Es cualitativo                                                                      |
| RNF-05 | Cambiar el modelo sin tocar el dashboard   | Administrador | 95  | El código del widget solo lleva el `chatbot_id`; el modelo se configura en el backend                                                      |
| RNF-06 | Medir el tiempo de respuesta               | Sistema       | 100 | Vivo                                                                                                                                       |
| RNF-07 | Registrar los tiempos para analizarlos     | Sistema       | 100 | Vivo: `response_time_ms`, `first_token_ms` y `retrieval_ms`                                                                                |
| RNF-08 | Consultas sin conocimientos técnicos       | Usuario final | 100 | Vivo                                                                                                                                       |
| RNF-09 | Indicar visualmente que se está procesando | Ambos         | 90  | Navegador: skeletons e indicador del widget                                                                                                |
| RNF-10 | Igual que RNF-05                           | Administrador | 95  | Igual que RNF-05                                                                                                                           |
| RNF-11 | IA evaluable con los criterios de la tesis | Sistema       | 50  | Los criterios están definidos (SRS 6.1 y 6.2), pero la evaluación no se ha ejecutado                                                       |
| RNF-12 | Adaptable, legible y navegable por teclado | Ambos         | 95  | Navegador: axe WCAG 2.1 AA en claro y oscuro, móvil, teclado y zoom al 200 %                                                               |
| RNF-13 | Rutas no encontradas con salida clara      | Administrador | 95  | Navegador                                                                                                                                  |
| RNF-14 | Un solo origen mediante Nginx              | Sistema       | 100 | Vivo: panel, API, widget y página de prueba en `127.0.0.1:3000`                                                                            |
| RNF-15 | Infraestructura controlada por BI-DATA     | Sistema       | 90  | Backend, BD, documentos y Ollama en Docker propio. Vertex es una API externa aprobada para la IA                                           |
| RNF-16 | Primer token: p95 ≤ 2000 ms                | Usuario final | 40  | Muestras: 813, 869, 1238 y 1246 ms, pero también 3933 ms en la primera consulta tras reconstruir. **Falta medir el p95 con 100 consultas** |
| RNF-17 | Recuperación Top-K: p95 ≤ 1000 ms          | Sistema       | 70  | Todas las muestras están entre 167 y 472 ms, pero la muestra es pequeña                                                                    |
| RNF-18 | Éxito de extremo a extremo ≥ 95 %          | Usuario final | 50  | Hoy todas las consultas en vivo terminaron en `completed`, pero sin el conjunto formal                                                     |
| RNF-19 | Precisión contextual ≥ 80 %                | Usuario final | 0   | Sin medir: requiere las 40 preguntas con su respuesta esperada                                                                             |
| RNF-20 | Alucinaciones ≤ 5 %                        | Usuario final | 0   | Sin medir                                                                                                                                  |
| RNF-21 | Transparencia ≥ 90 %                       | Usuario final | 20  | Hay casos correctos (cita fuentes o declara que no hay evidencia), pero sin medición formal                                                |

## Requisitos de seguridad (resumen)

| ID           | %   | Evidencia                                                                                                            |
| ------------ | --- | -------------------------------------------------------------------------------------------------------------------- |
| RS-01, RS-02 | 85  | Vivo: login y rutas protegidas. **Abiertos:** contraseñas de un carácter (A-04) y bloqueo de login para todos (A-05) |
| RS-03        | 0   | HTTPS solo existe en el VPS, y aquí no se comprobó                                                                   |
| RS-04        | 100 | Vivo: ninguno de los 6 secretos del `.env` aparece en la API de configuración                                        |
| RS-05, RS-06 | 90  | Validación Pydantic y de archivos; pypdf actualizado (A-02). DOCX sin límite de descompresión (A-07)                 |
| RS-07        | 95  | Igual que RF-17                                                                                                      |
| RS-08        | 85  | Integración: límite por cliente. A-01 corregido en Nginx; falta `mod_remoteip` en el VPS                             |
| RS-09        | 95  | Errores genéricos (unitarias)                                                                                        |
| RS-10        | 100 | Vivo: un origen no autorizado recibe 403                                                                             |
| RS-11–RS-14  | 95  | Vivo: JWT, cookie y rotación. Abiertos A-08, A-10 y A-11 (endurecimiento)                                            |

## Qué falta para subir los porcentajes

1. **Evaluación de 50 preguntas × 2 rondas** (SRS 6.2): cierra RNF-11 y RNF-16 a RNF-21.
2. **Página de los PDF:** guardar `page_number` al fragmentar y reprocesar los documentos, para que RF-47 muestre la página.
3. **Prueba de navegador del streaming y las fuentes** en el widget (RF-46 y RF-47).
4. **Hallazgos A-03 a A-05** de la [auditoría del 22/11](security-audit-2026-11-22.md) y una comprobación en el VPS (RS-03, RS-08).
