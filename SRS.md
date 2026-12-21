# SRS.md — Software Requirements Specification

## BIDACHAT

**Documento:** Especificación de Requisitos de Software  
**Sistema:** BIDACHAT  
**Versión del documento:** 0.2
**Alcance:** Versión completa de la tesis
**Estado:** Aprobado por el usuario para la implementación de la versión completa el 2026-09-30

---

## 1. Propósito

Este documento define los requisitos de software de BIDACHAT de forma clara y verificable.

BIDACHAT es una aplicación web para la gestión y configuración de chatbots orientados a la interpretación de dashboards analíticos del grupo BI-DATA. Los chatbots utilizarán modelos de lenguaje y un mecanismo RAG multimodal para responder consultas en lenguaje natural utilizando información documental y, cuando corresponda, información visual proporcionada por el usuario.

Este SRS será la referencia para:

- desarrollo de la versión completa;
- diseño de casos de uso;
- definición de criterios de aceptación;
- planificación de pruebas;
- trazabilidad entre requisitos e implementación.

Los requisitos adicionales de la versión completa se incorporarán a este documento antes de su implementación para conservar la trazabilidad.

---

## 2. Alcance del sistema

### 2.1 Incluido en la versión completa

BIDACHAT deberá incluir:

- aplicación web de administración;
- autenticación y control de acceso;
- creación, consulta, edición y eliminación de chatbots;
- configuración del modelo de lenguaje de cada chatbot;
- configuración del comportamiento general del chatbot;
- asociación de fuentes de conocimiento;
- carga y procesamiento de documentos;
- generación y almacenamiento de representaciones vectoriales;
- recuperación semántica mediante RAG;
- procesamiento de consultas en lenguaje natural;
- procesamiento de imágenes o capturas proporcionadas por el usuario;
- generación de respuestas mediante el modelo de lenguaje configurado;
- integración del chatbot en dashboards;
- registro de consultas y tiempos de respuesta;
- consulta de métricas básicas.



---

## 3. Usuarios del sistema

### 3.1 Investigador técnico

Usuario autorizado del grupo BI-DATA que accede a la aplicación web de administración.

Podrá:

- iniciar y cerrar sesión;
- crear, consultar, editar y eliminar chatbots;
- configurar chatbots;
- asociar fuentes de conocimiento;
- cargar documentos;
- obtener el mecanismo de integración de un chatbot;
- consultar métricas de uso.

No podrá consultar ni gestionar las cuentas de acceso al panel.

### 3.2 Investigador administrador

Tiene todos los permisos del técnico y, además, gestiona las cuentas de acceso: crea cuentas con perfil técnico o administrador, las activa o desactiva, cambia su perfil y reemplaza su contraseña. Aprobado el 2026-12-01.

### 3.3 Usuario final del chatbot

Persona que utiliza un chatbot integrado en un dashboard.

Podrá:

- realizar preguntas en lenguaje natural;
- proporcionar una imagen o captura de pantalla cuando sea necesario;
- recibir respuestas relacionadas con indicadores, gráficos, tendencias y resultados del dashboard.

El usuario final no tendrá acceso a las funciones administrativas de BIDACHAT.

---

## 4. Convenciones de requisitos

Se utilizarán los siguientes identificadores:

| Prefijo | Significado |
|---|---|
| `RF` | Requisito funcional |
| `RNF` | Requisito no funcional |
| `RS` | Requisito de seguridad |
| `UC` | Caso de uso |
| `CA` | Criterio de aceptación |

### 4.1 Nota de normalización de identificadores

La fuente actual de Notion contiene una duplicación de los identificadores `RF-11` y `RF-12`.

Para evitar ambigüedad dentro de este SRS se adopta una numeración única. No se elimina ni se añade funcionalidad por esta corrección; únicamente se normalizan los identificadores.

La numeración utilizada en este documento es la siguiente:

- `RF-11`: configurar comportamiento, rol, tono y reglas del chatbot;
- `RF-12`: recibir y procesar imágenes o capturas;
- los requisitos documentales continúan desde `RF-13`;
- los requisitos posteriores se desplazan manteniendo su orden;
- las métricas finalizan en `RF-27`.

Esta normalización deberá reflejarse posteriormente en la fuente de Notion si se aprueba este SRS.

---

# 5. Requisitos funcionales

## 5.1 Autenticación y control de acceso

| ID | Requisito |
|---|---|
| **RF-01** | El sistema deberá permitir que un investigador autorizado inicie sesión en la aplicación web. |
| **RF-02** | El sistema deberá restringir las funciones administrativas a usuarios autorizados. |
| **RF-03** | El sistema deberá permitir al usuario autenticado cerrar su sesión. |
| **RF-40** | El sistema deberá admitir múltiples cuentas activas con correos normalizados únicos y uno de dos perfiles: administrador o técnico. Ambos perfiles tendrán los mismos permisos sobre chatbots, documentos, integración, métricas y configuración. Modificado el 2026-12-01. |
| **RF-41** | Solo una cuenta de administrador activa deberá poder listar, consultar, crear (con perfil técnico o administrador), activar, desactivar, cambiar el perfil y reemplazar la contraseña de otras cuentas, sin recibir hashes ni tokens. Modificado el 2026-12-01. |
| **RF-42** | El sistema deberá impedir que una actualización desactive, cambie a técnico o deje vencida a la última cuenta de administrador activa y vigente. Modificado el 2026-12-01. |
| **RF-43** | El inicio de sesión deberá emitir un JWT de acceso de corta duración y un refresh token rotatorio almacenado en una cookie protegida. |
| **RF-44** | El sistema deberá permitir renovar una sesión válida, detectar la reutilización de refresh tokens y revocar la familia comprometida. |
| **RF-45** | Cerrar sesión, desactivar una cuenta, reemplazar su contraseña o cambiar su perfil deberá revocar inmediatamente las sesiones correspondientes. |
| **RF-48** | Cada cuenta deberá registrar el nombre de la persona, una fecha de registro (por defecto, el día de creación, editable) y una fecha de finalización opcional, posterior o igual a la de registro. Aprobado el 2026-12-01. |
| **RF-49** | Una cuenta cuya fecha de finalización ya pasó no podrá iniciar sesión, renovar su sesión ni usar sesiones abiertas; conservará sus datos y un administrador podrá ampliar o quitar esa fecha. Aprobado el 2026-12-01. |
| **RF-50** | Un administrador deberá poder consultar, agregar y quitar desde el panel los orígenes externos autorizados para usar el widget, con efecto inmediato y sin reiniciar ni reconstruir la aplicación. Los orígenes fijados en la configuración del servidor se mostrarán aparte y no se podrán quitar desde el panel. Aprobado el 2026-12-02. |

## 5.2 Gestión y configuración de chatbots

| ID | Requisito |
|---|---|
| **RF-04** | El sistema deberá permitir al investigador crear un chatbot. |
| **RF-05** | El sistema deberá permitir consultar los chatbots registrados. |
| **RF-06** | El sistema deberá permitir editar la configuración de un chatbot. |
| **RF-07** | El sistema deberá permitir eliminar un chatbot. |
| **RF-08** | El sistema deberá permitir seleccionar, para cada chatbot, el proveedor y modelo de lenguaje que utilizará, incluyendo proveedor externo u Ollama local entre las combinaciones admitidas. Cuando Vertex AI esté habilitado, el catálogo podrá contener varios identificadores de modelo comprobados y uno de ellos será el valor predeterminado. |
| **RF-09** | El sistema deberá permitir asociar y quitar fuentes de conocimiento de cada chatbot sin eliminar los archivos compartidos. Una fuente quitada dejará de recuperarse en las consultas de ese chatbot. |
| **RF-10** | El sistema deberá generar el mecanismo de integración necesario para incorporar un chatbot en un dashboard. |
| **RF-11** | El sistema deberá permitir definir instrucciones de comportamiento, rol, tono y reglas de respuesta del chatbot. |
| **RF-12** | El chatbot deberá poder recibir y procesar imágenes o capturas de pantalla proporcionadas por el usuario final, incluida una imagen pegada en el campo de pregunta desde el portapapeles, para responder consultas relacionadas con lo que observa en pantalla. |

## 5.3 Procesamiento documental y RAG

Ampliación aprobada de RF-08, RF-12 y RF-21: se admite Vertex AI mediante
LiteLLM alojado en la red privada Docker. El administrador selecciona un modelo
explícito habilitado; las consultas conservan el modelo ejecutado aunque cambie
la configuración posterior. Un modelo retirado no puede seleccionarse ni se
sustituye silenciosamente. Vertex también puede configurarse explícitamente como
perfil visual global de RF-13. Su activación no modifica el perfil de embeddings.

**Centralización de proveedores externos — 21 de octubre de 2026:** Los
proveedores externos habilitados para generación conversacional o visual podrán
utilizar un gateway LiteLLM privado, con un catálogo explícito de proveedor y
modelo. El cambio de transporte no modifica las fuentes RAG, embeddings,
memoria, métricas ni el aislamiento entre chatbots. Ollama y los embeddings
permanecen fuera del gateway. Un error del gateway no podrá redirigir una
consulta a otro proveedor o modelo sin que el administrador lo haya
configurado.
El gateway usa credenciales privadas, no publica puertos y puede deshabilitarse.
RNF-15 permite la autenticación Google necesaria para esta integración de IA;
los datos persistentes y el backend permanecen en infraestructura propia.

| ID | Requisito |
|---|---|
| **RF-13** | El sistema deberá permitir cargar documentos e imágenes PNG, JPEG o WebP como fuentes de conocimiento asociadas a un chatbot. El contenido visual se describirá antes de generar representaciones semánticas. |
| **RF-14** | El sistema deberá procesar los documentos cargados para generar las representaciones necesarias para su recuperación semántica. |
| **RF-15** | El sistema deberá almacenar las representaciones vectoriales generadas a partir de los documentos. |
| **RF-16** | El sistema deberá recuperar información relevante de las fuentes de conocimiento asociadas al chatbot a partir de la consulta del usuario. |
| **RF-17** | El sistema deberá mantener separadas las fuentes de conocimiento correspondientes a cada chatbot durante la recuperación de información. |

## 5.4 Consulta conversacional y procesamiento multimodal

| ID | Requisito |
|---|---|
| **RF-18** | El chatbot deberá permitir al usuario realizar consultas en lenguaje natural. |
| **RF-19** | El sistema deberá permitir incorporar información visual relacionada con el dashboard cuando la consulta lo requiera. |
| **RF-20** | El sistema deberá combinar la consulta del usuario, el contexto documental recuperado y la información visual disponible antes de generar la respuesta. |
| **RF-21** | El sistema deberá enviar el contexto obtenido al modelo de lenguaje configurado para el chatbot. |
| **RF-22** | El sistema deberá devolver al usuario la respuesta generada mediante la interfaz conversacional. |
| **RF-23** | El chatbot deberá poder ser utilizado desde el mecanismo de integración definido para el dashboard correspondiente. |
| **RF-32** | El sistema deberá mantener, durante una sesión anónima acotada, los turnos recientes de cada conversación para que el chatbot pueda responder preguntas de seguimiento sin pedir nuevamente información ya proporcionada. La memoria deberá aislarse por chatbot y origen, expirar y excluir imágenes. |
| **RF-46** | El sistema deberá transmitir la respuesta del modelo al widget de forma progresiva (streaming), de modo que el usuario vea el inicio de la respuesta mientras el resto se genera. Aprobado el 2026-11-30. |
| **RF-47** | Cada respuesta deberá indicar al usuario qué documentos del chatbot se usaron como fuente o, si no hay evidencia suficiente, declararlo explícitamente. Aprobado el 2026-11-30. |

## 5.5 Métricas de uso

| ID | Requisito |
|---|---|
| **RF-24** | El sistema deberá registrar las consultas realizadas a cada chatbot. |
| **RF-25** | El sistema deberá registrar el tiempo de respuesta de las consultas. |
| **RF-26** | El sistema deberá asociar las métricas registradas con el chatbot correspondiente. |
| **RF-27** | El investigador deberá poder consultar las métricas de uso desde la aplicación web mediante gráficos de consultas, tiempos de respuesta y estados, filtrando por chatbot, periodo o fechas personalizadas y estado, con agrupación diaria, semanal o mensual. |
| **RF-37** | Tras una respuesta completada, el usuario podrá finalizar la conversación y responder u omitir una encuesta voluntaria con satisfacción de 1 a 5, resolución y claridad opcionales y comentario opcional. Solo se registrará una respuesta por conversación. |
| **RF-38** | El investigador autenticado podrá consultar ofertas, respuestas, participación, satisfacción, claridad y resolución por chatbot y periodo, con sus denominadores, gráficos y tabla accesible. Los comentarios serán de acceso administrativo paginado. |
| **RF-39** | Las ofertas y puntuaciones sobrevivirán a la limpieza de memoria conversacional; el texto de comentarios se eliminará a los 90 días de su envío y todas las evaluaciones se eliminarán al borrar el chatbot. |

## 5.6 Personalización y vista previa del widget

| ID | Requisito |
|---|---|
| **RF-28** | El investigador deberá poder configurar y conservar el color principal, el icono y el mensaje de bienvenida del widget de cada chatbot. |
| **RF-29** | El investigador deberá poder revisar una vista previa del widget antes de copiar el mecanismo de integración. |
| **RF-30** | El widget deberá presentar las respuestas del asistente con párrafos, listas y énfasis legibles, sin mostrar los marcadores de formato como texto literal ni ejecutar contenido HTML recibido del modelo. |
| **RF-31** | El widget integrado podrá enviar con cada consulta el texto visible de una región de la página anfitriona indicada en el código de integración, para que el chatbot responda con el contexto actual del dashboard sin rastrear otras páginas. |
| **RF-33** | La página de prueba del chatbot deberá enviar en cada consulta únicamente el contexto visible del tablero de demostración, usando el mismo mecanismo del widget integrado y excluyendo navegación, introducción y conversación. |
| **RF-34** | El widget deberá permitir iniciar una nueva conversación y reiniciarla después de un periodo configurable de inactividad, conservando el aislamiento entre chatbot y origen. |
| **RF-35** | El widget podrá recibir una identidad anónima firmada por el servidor del sitio anfitrión. Cuando se utilice, el backend deberá verificar su vigencia y vincular la memoria únicamente a esa identidad, chatbot y origen; una credencial inválida no podrá recuperar memoria ni usar un modo anónimo de respaldo. |
| **RF-51** | El código de integración del widget deberá incluir solo el identificador del chatbot y la región de contexto; al cargar, el widget obtendrá de la API el nombre, el color, el icono y el mensaje de bienvenida vigentes, de modo que los cambios de apariencia hechos en el panel se apliquen sin volver a pegar el código en el dashboard. Aprobado el 2026-12-08. |
| **RF-36** | El sistema deberá ejecutar periódicamente la eliminación de conversaciones vencidas y sus mensajes, sin eliminar consultas ni métricas históricas. |

---

# 6. Requisitos no funcionales

| ID | Categoría | Requisito |
|---|---|---|
| **RNF-01** | Interoperabilidad | La comunicación del frontend y de los clientes externos con el backend deberá realizarse mediante la API REST sobre HTTP, sin WebSocket ni acceso directo a la base de datos, al motor RAG o al proveedor del LLM. |
| **RNF-02** | Interoperabilidad | El mecanismo de integración del chatbot deberá ser independiente de la tecnología utilizada por la aplicación web que contiene el dashboard. |
| **RNF-03** | Portabilidad | Los componentes necesarios para ejecutar la aplicación deberán poder desplegarse de forma reproducible mediante contenedores Docker. |
| **RNF-04** | Mantenibilidad | Los componentes principales deberán mantenerse desacoplados de acuerdo con la arquitectura SOA, evitando dependencias innecesarias entre frontend, backend, RAG, almacenamiento y LLM. |
| **RNF-05** | Mantenibilidad | La modificación del modelo de lenguaje configurado para un chatbot no deberá requerir cambios en el código del dashboard donde se encuentre integrado. |
| **RNF-06** | Rendimiento | El sistema deberá permitir medir el tiempo transcurrido desde la recepción de una consulta hasta la entrega de la respuesta. |
| **RNF-07** | Rendimiento | Los tiempos de respuesta deberán registrarse para permitir su posterior análisis durante las pruebas y evaluación del sistema. |
| **RNF-08** | Usabilidad | La interfaz conversacional deberá permitir que el usuario formule consultas en lenguaje natural sin requerir conocimientos de programación. |
| **RNF-09** | Usabilidad | La interfaz deberá proporcionar retroalimentación visual mientras una consulta se encuentre en procesamiento. |
| **RNF-10** | Adaptabilidad | La aplicación deberá permitir cambiar la configuración del modelo de lenguaje utilizado por un chatbot sin modificar el dashboard donde se encuentra integrado. |
| **RNF-11** | Adaptabilidad | El componente de inteligencia artificial deberá permitir ser evaluado mediante los criterios de adaptabilidad establecidos para el trabajo de titulación. |
| **RNF-12** | Usabilidad | El panel y el flujo de configuración deberán adaptarse a escritorio y móvil, mantener contraste legible y permitir navegación por teclado. |
| **RNF-13** | Usabilidad | Las rutas no encontradas deberán ofrecer una salida clara hacia el panel. |
| **RNF-14** | Despliegue | La aplicación contenedorizada deberá publicar panel, widget y API bajo un único origen mediante Nginx como proxy inverso; frontend y backend permanecerán en la red interna en producción. |
| **RNF-15** | Despliegue | El backend, PostgreSQL/pgvector, el almacenamiento documental y los servicios locales de RAG e inferencia deberán ejecutarse en infraestructura controlada por BI-DATA; no se utilizarán servicios externos de base de datos ni de backend. Las únicas integraciones externas de ejecución permitidas serán las API de proveedores de IA configurados. |

> **Nota:** `RNF-05` y `RNF-10` expresan condiciones muy similares desde categorías distintas. Se mantienen porque así constan actualmente en la fuente de requisitos. Su posible consolidación deberá aprobarse antes de eliminar cualquiera de los dos.

## 6.1 Umbrales de aceptación del componente de IA

Aprobados por el usuario el 2026-11-30. Se miden con el procedimiento de la sección 6.2.

| ID | Indicador | Umbral | Qué se mide |
|---|---|---|---|
| **RNF-16** | Tiempo hasta el primer token (TTFT) | **p95 ≤ 2000 ms** | Desde que el backend recibe la consulta hasta que envía el primer fragmento de la respuesta (requiere RF-46) |
| **RNF-17** | Latencia de recuperación Top-K | **p95 ≤ 1000 ms** | Generación del embedding de la pregunta más la búsqueda vectorial de los K = 5 fragmentos |
| **RNF-18** | Éxito de extremo a extremo (E2E) | **≥ 95 %** | Consultas que terminan en estado `completed` y cuya respuesta se muestra completa en el widget |
| **RNF-19** | Precisión contextual | **≥ 80 %** | Preguntas con respuesta en las fuentes que se responden correctamente con el dato esperado |
| **RNF-20** | Alucinaciones | **≤ 5 %** | Respuestas que afirman algún dato que no está en las fuentes, en el contexto de página ni en la imagen |
| **RNF-21** | Transparencia | **≥ 90 %** | Respuestas que citan la fuente correcta (con evidencia) o declaran que no hay evidencia (sin ella), según RF-47 |

## 6.2 Procedimiento de evaluación

**Configuración de referencia:** proveedor Vertex AI con `gemini-3.1-flash-lite`, perfil de embeddings vigente, K = 5, despliegue Docker sin otras cargas. Otras configuraciones (por ejemplo, Ollama local) se informan aparte y no se juzgan con estos umbrales.

**Conjunto de evaluación:** 50 preguntas versionadas en el repositorio sobre al menos tres chatbots con fuentes de BI-DATA:

- 40 preguntas **con respuesta** en las fuentes, cada una con su respuesta esperada y el documento que la contiene;
- 10 preguntas **fuera de alcance**, cuya respuesta correcta es declarar que no hay evidencia.

**Ejecución:** las 50 preguntas se ejecutan dos veces (100 consultas). Se descarta una consulta inicial de calentamiento.

**Cálculo de cada indicador:**

| Indicador | Fórmula | Muestra |
|---|---|---|
| RNF-16 y RNF-17 | Percentil 95 de los tiempos registrados por el backend | 100 consultas |
| RNF-18 | Consultas completadas y mostradas / consultas enviadas | 100 consultas |
| RNF-19 | Respuestas correctas / preguntas con respuesta | 80 respuestas (40 × 2) |
| RNF-20 | Respuestas con al menos un dato no sustentado / respuestas totales | 100 respuestas |
| RNF-21 | (Fuente correcta citada + falta de evidencia declarada) / respuestas totales | 100 respuestas |

**Revisión de calidad:** RNF-19, RNF-20 y RNF-21 se califican con una rúbrica escrita (correcta, parcial o incorrecta; dato sustentado o no; fuente correcta o no). Una respuesta parcial no cuenta como correcta.

**Evidencia:** cada ejecución se guarda en `docs/qa/` con fecha, versión del código, modelo, conjunto usado, resultados por pregunta y los seis indicadores. Un umbral se considera cumplido solo con esa evidencia.

---

# 7. Requisitos de seguridad

| ID | Requisito |
|---|---|
| **RS-01** | La aplicación deberá requerir autenticación para acceder a las funciones del panel administrativo. |
| **RS-02** | La API deberá verificar la autorización del usuario antes de permitir operaciones administrativas sobre chatbots, documentos, configuraciones y métricas. |
| **RS-03** | Toda comunicación entre clientes, widget y backend deberá realizarse mediante HTTPS/TLS en los entornos de despliegue. |
| **RS-04** | Las credenciales privadas, claves de API, secretos de autenticación y datos de conexión deberán permanecer en el backend mediante variables de entorno o mecanismos equivalentes y no deberán incluirse en código fuente, repositorio, frontend ni widget público. |
| **RS-05** | La API deberá validar los datos recibidos antes de procesarlos o almacenarlos y rechazar entradas que no cumplan el formato esperado. |
| **RS-06** | La carga de documentos deberá validar los tipos de archivo y límites permitidos antes de incorporarlos al procesamiento RAG. |
| **RS-07** | El sistema deberá mantener aislamiento entre chatbots, de modo que una consulta solo pueda recuperar documentos, configuraciones y contexto asociados al chatbot correspondiente. |
| **RS-08** | Los endpoints públicos utilizados por los chatbots deberán incorporar mecanismos para limitar el uso abusivo o excesivo de solicitudes. |
| **RS-09** | Los errores enviados al cliente no deberán revelar claves, credenciales, cadenas de conexión, trazas internas ni información sensible de la infraestructura. |
| **RS-10** | Antes de procesar una consulta pública, la API deberá exigir un único origen incluido explícitamente en la lista de orígenes autorizados: los fijados en `WIDGET_ALLOWED_ORIGINS`, incluido el del panel para la vista previa, más los agregados desde el panel (RF-50). Un origen agregado debe ser un esquema y dominio exactos, sin comodines ni rutas, y usar HTTPS en producción salvo `localhost`. Orígenes ausentes, `null`, múltiples o no autorizados serán rechazados antes del acceso a datos y al proveedor. Esta restricción complementa CORS y no constituye autenticación del visitante. |
| **RS-11** | Los JWT administrativos deberán validar firma, emisor, audiencia, tipo y expiración, además del estado vigente de la cuenta y su familia de sesión en PostgreSQL. |
| **RS-12** | El JWT de acceso deberá mantenerse únicamente en memoria del frontend; ningún token de acceso o renovación podrá guardarse en `localStorage` ni `sessionStorage`. |
| **RS-13** | Los refresh tokens deberán ser opacos, de alta entropía, almacenarse únicamente mediante su hash y viajar en una cookie `HttpOnly`, `SameSite=Strict` y `Secure` en producción. |
| **RS-14** | La renovación y el cierre de sesión deberán aceptar únicamente solicitudes del mismo origen y devolver errores genéricos ante credenciales o tokens inválidos. |
| **RS-15** | La API deberá comprobar en PostgreSQL, en cada solicitud, que la cuenta tiene perfil de administrador antes de cualquier operación sobre cuentas, y responder 403 a una cuenta técnica aunque el panel oculte esas opciones. Aprobado el 2026-12-01. |

---

# 8. Casos de uso y criterios de aceptación

Los siguientes casos de uso agrupan los requisitos funcionales en flujos comprensibles. No se crea un caso de uso por cada requisito para evitar fragmentar innecesariamente el comportamiento del sistema.

## UC-01 — Autenticar investigador

**Actor principal:** Investigador técnico o administrador

**Objetivo:** Permitir el acceso seguro al panel administrativo y el cierre de sesión.

**Precondiciones:**

- el investigador debe estar autorizado para utilizar BIDACHAT.

**Flujo principal:**

1. El investigador abre la pantalla de inicio de sesión.
2. Ingresa sus credenciales.
3. El sistema valida la información.
4. El sistema permite el acceso al panel administrativo.
5. El investigador puede cerrar sesión cuando lo requiera.
6. Al cerrar sesión, el sistema finaliza el acceso autenticado.

**Flujos alternativos:**

- Si las credenciales no son válidas, el sistema rechaza el acceso.
- Si un usuario no autenticado intenta acceder a una función administrativa, el sistema deniega el acceso.

**Requisitos relacionados:** `RF-01`, `RF-02`, `RF-03`, `RF-40` a `RF-45`, `RS-01`, `RS-02`, `RS-11` a `RS-14`.

### Criterios de aceptación

- **CA-UC01-01:** Dadas credenciales válidas de un investigador autorizado, cuando inicia sesión, entonces el sistema permite acceder al panel administrativo.
- **CA-UC01-02:** Dadas credenciales inválidas, cuando se intenta iniciar sesión, entonces el sistema deniega el acceso.
- **CA-UC01-03:** Dado un usuario no autenticado, cuando intenta acceder a una función administrativa, entonces el sistema deniega la operación.
- **CA-UC01-04:** Dado un investigador autenticado, cuando cierra sesión, entonces deja de tener acceso a las funciones administrativas protegidas.
- **CA-UC01-05:** Dada una cookie de renovación válida, cuando el panel se recarga, entonces restaura la sesión sin persistir tokens en almacenamiento web.
- **CA-UC01-06:** Dado un refresh token rotado que se reutiliza, cuando se intenta renovar, entonces el sistema revoca su familia y deniega la solicitud.
- **CA-UC01-07:** Dada una cuenta desactivada o con contraseña reemplazada, cuando usa un JWT emitido previamente, entonces la API deniega inmediatamente la operación.

## UC-09 — Gestionar cuentas administrativas

**Actor principal:** Investigador administrador

**Objetivo:** Mantener varias cuentas autorizadas sin perder continuidad administrativa.

**Flujo principal:**

1. El administrador consulta las cuentas registradas.
2. Abre la ventana «Nueva cuenta» e indica nombre, correo único, contraseña, perfil, fecha de registro y, si corresponde, fecha de finalización; o edita una cuenta existente.
3. El sistema registra al creador, conserva únicamente el hash de contraseña y devuelve datos públicos.
4. Si cambia la contraseña o el perfil, o desactiva una cuenta, el sistema revoca todas sus sesiones.

**Requisitos relacionados:** `RF-40`, `RF-41`, `RF-42`, `RF-45`, `RF-48`, `RF-49`, `RS-02`, `RS-04`, `RS-05`, `RS-15`.

### Criterios de aceptación

- **CA-UC09-01:** Dado un administrador activo, cuando crea otra cuenta con datos válidos y un perfil, entonces la nueva cuenta puede iniciar sesión con los permisos de ese perfil.
- **CA-UC09-02:** Dado un correo duplicado o datos inválidos, cuando se intenta crear o actualizar una cuenta, entonces la API rechaza la operación sin exponer hashes.
- **CA-UC09-03:** Dadas al menos dos cuentas de administrador activas, cuando se desactiva una, entonces se revocan sus sesiones y permanece otra cuenta de administrador activa.
- **CA-UC09-04:** Dada una única cuenta de administrador activa, cuando se intenta desactivarla o cambiarla a técnico, entonces el sistema conserva su estado y devuelve un conflicto controlado.
- **CA-UC09-05:** Dada una cuenta técnica autenticada, cuando intenta consultar o gestionar cuentas mediante la API, entonces recibe 403; el panel no le muestra la sección de cuentas y sí el resto de funciones.
- **CA-UC09-06:** Dada una cuenta con sesión abierta, cuando un administrador cambia su perfil, entonces sus sesiones se revocan y el nuevo perfil se aplica al volver a iniciar sesión.
- **CA-UC09-07:** Dada una cuenta con fecha de finalización anterior a hoy, cuando intenta iniciar sesión, renovar la sesión o usar un JWT emitido antes, entonces el sistema deniega el acceso sin revelar el motivo.
- **CA-UC09-08:** Dada una fecha de finalización anterior a la de registro, cuando se guarda la cuenta, entonces la API la rechaza y el formulario indica el error junto al campo.

## UC-02 — Gestionar chatbots

**Actor principal:** Investigador técnico o administrador

**Objetivo:** Crear, consultar, editar y eliminar chatbots.

**Precondiciones:**

- el investigador debe estar autenticado.

**Flujo principal:**

1. El investigador abre la sección de chatbots.
2. El sistema muestra los chatbots registrados.
3. El investigador puede crear un nuevo chatbot.
4. El investigador puede consultar su información.
5. El investigador puede modificar su configuración.
6. El investigador puede eliminarlo cuando sea necesario.

**Requisitos relacionados:** `RF-04`, `RF-05`, `RF-06`, `RF-07`.

### Criterios de aceptación

- **CA-UC02-01:** Cuando el investigador registra un chatbot con los datos requeridos, entonces el sistema lo almacena y lo muestra en la lista.
- **CA-UC02-02:** Cuando el investigador consulta la lista de chatbots, entonces el sistema muestra los chatbots registrados.
- **CA-UC02-03:** Cuando el investigador modifica un chatbot con datos válidos, entonces los cambios quedan almacenados.
- **CA-UC02-04:** Cuando el investigador elimina un chatbot y la operación finaliza correctamente, entonces este deja de aparecer como disponible en la gestión administrativa.

## UC-03 — Configurar chatbot

**Actor principal:** Investigador técnico o administrador

**Objetivo:** Definir la configuración necesaria para el comportamiento de un chatbot.

**Precondiciones:**

- el investigador debe estar autenticado;
- el chatbot debe existir.

**Flujo principal:**

1. El investigador selecciona un chatbot.
2. Selecciona primero el proveedor de IA y después uno de los modelos disponibles para ese proveedor.
3. Asocia las fuentes de conocimiento correspondientes.
4. Define las instrucciones de comportamiento, rol, tono y reglas de respuesta.
5. Guarda la configuración.
6. El sistema utiliza posteriormente dicha configuración al atender consultas.

**Requisitos relacionados:** `RF-08`, `RF-09`, `RF-11`, `RF-28`, `RF-29`, `RNF-05`, `RNF-10`, `RNF-12`.

### Criterios de aceptación

- **CA-UC03-01:** Cuando el investigador selecciona un proveedor de IA, el formulario muestra solo sus modelos; al elegir un modelo válido y guardar, el chatbot queda asociado a ese modelo. Al cambiar de proveedor, debe elegir un nuevo modelo antes de guardar.
- **CA-UC03-02:** Cuando el investigador asocia fuentes de conocimiento y guarda los cambios, entonces estas quedan vinculadas al chatbot correspondiente.
- **CA-UC03-07:** Cuando el investigador quita una fuente del chatbot, esta deja de formar parte de su recuperación RAG y permanece disponible para volver a asociarla.
- **CA-UC03-03:** Cuando el investigador define instrucciones de comportamiento y guarda la configuración, entonces estas quedan disponibles para el procesamiento de las consultas.
- **CA-UC03-04:** Cuando se modifica la configuración del modelo de lenguaje del chatbot, entonces no es necesario modificar el código del dashboard donde está integrado.
- **CA-UC03-05:** Cuando el investigador guarda la apariencia y el saludo, entonces se conservan con el chatbot y se muestran al volver a editarlo.
- **CA-UC03-06:** Cuando el investigador abre la vista previa, entonces ve el color, icono y saludo configurados antes de publicar el widget.
- **CA-UC03-08:** El investigador puede seleccionar propuestas de colores e iconos o usar un color personalizado; la selección se refleja en la vista previa y se conserva al guardar (RF-28).

## UC-04 — Gestionar documentos y conocimiento RAG

**Actor principal:** Investigador técnico o administrador

**Objetivo:** Incorporar documentos a la base de conocimiento de un chatbot y permitir su recuperación semántica.

**Precondiciones:**

- el investigador debe estar autenticado;
- el chatbot debe existir.

**Flujo principal:**

1. El investigador selecciona un chatbot.
2. Carga un documento permitido.
3. El sistema valida el archivo.
4. El sistema procesa el documento.
5. El sistema genera las representaciones necesarias para búsqueda semántica.
6. El sistema almacena las representaciones vectoriales.
7. Ante una consulta, el sistema recupera información relacionada únicamente con el chatbot correspondiente.

**Flujos alternativos:**

- Si el archivo no cumple las restricciones establecidas, el sistema rechaza la carga.
- Si la consulta pertenece a otro chatbot, el sistema no debe recuperar información de una base de conocimiento ajena.

**Requisitos relacionados:** `RF-13`, `RF-14`, `RF-15`, `RF-16`, `RF-17`, `RS-05`, `RS-06`, `RS-07`.

### Criterios de aceptación

- **CA-UC04-01:** Cuando el investigador carga un documento permitido, entonces el sistema lo acepta para procesamiento.
- **CA-UC04-06:** Cuando el investigador carga una imagen PNG, JPEG o WebP permitida, el sistema genera una descripción textual con el modelo visual local antes de crear sus embeddings.
- **CA-UC04-02:** Cuando un archivo no cumple el tipo o límites permitidos, entonces el sistema rechaza su incorporación al RAG.
- **CA-UC04-03:** Después de procesar correctamente un documento, entonces sus representaciones quedan disponibles para recuperación semántica.
- **CA-UC04-04:** Dado contenido conocido dentro de una fuente asociada, cuando se realiza una consulta relacionada, entonces el sistema puede recuperar contexto procedente de esa fuente.
- **CA-UC04-05:** Cuando se realiza una consulta a un chatbot, entonces la recuperación no utiliza documentos asociados exclusivamente a otro chatbot.

## UC-05 — Integrar chatbot en un dashboard

**Actor principal:** Investigador técnico o administrador

**Objetivo:** Obtener el mecanismo necesario para utilizar un chatbot desde un dashboard.

**Precondiciones:**

- el investigador debe estar autenticado;
- el chatbot debe existir y tener una configuración válida.

**Flujo principal:**

1. El investigador selecciona un chatbot.
2. Solicita su mecanismo de integración.
3. El sistema proporciona la información necesaria para incorporarlo en el dashboard.
4. El dashboard carga el chatbot.
5. El chatbot se comunica con BIDACHAT mediante la API.

**Requisitos relacionados:** `RF-10`, `RF-23`, `RF-51`, `RNF-01`, `RNF-02`.

### Criterios de aceptación

- **CA-UC05-01:** Cuando el investigador solicita la integración de un chatbot, entonces el sistema proporciona el mecanismo definido para incorporarlo en un dashboard.
- **CA-UC05-02:** Cuando el chatbot está integrado correctamente, entonces el usuario puede abrirlo y realizar consultas desde el dashboard.
- **CA-UC05-03:** El widget o cliente integrado deberá comunicarse con el backend mediante la API y no directamente con la base de datos, el RAG o el proveedor del LLM.
- **CA-UC05-04:** La configuración interna del chatbot podrá cambiar sin requerir modificaciones en el código del dashboard.
- **CA-UC05-05 (RF-51):** Cuando el investigador cambia el nombre, el color, el icono o el saludo de un chatbot ya integrado, el widget muestra la nueva apariencia al recargar el dashboard sin cambiar su código. La configuración pública solo se entrega a orígenes autorizados y no incluye instrucciones, modelo ni fuentes.

## UC-06 — Realizar una consulta conversacional

**Actor principal:** Usuario final del chatbot

**Objetivo:** Obtener una respuesta en lenguaje natural utilizando el contexto del chatbot.

**Precondiciones:**

- el chatbot debe estar disponible;
- el chatbot debe tener una configuración válida.

**Flujo principal:**

1. El usuario abre el chatbot.
2. Escribe una pregunta en lenguaje natural.
3. El sistema identifica el chatbot y su configuración.
4. El sistema recupera contexto de las fuentes de conocimiento correspondientes.
5. El sistema recupera los turnos recientes de la conversación anónima que correspondan al mismo chatbot y origen.
6. Si el sitio anfitrión configuró una región de contexto, el widget añade el texto visible actual de esa región; el sistema lo trata como datos no confiables y construye el contexto para el modelo de lenguaje.
7. El sistema envía la información al modelo configurado.
8. El modelo genera una respuesta.
9. El sistema muestra la respuesta al usuario.
10. El sistema registra la consulta, su tiempo de respuesta y los turnos textuales completados.

**Requisitos relacionados:** `RF-16`, `RF-18`, `RF-20`, `RF-21`, `RF-22`, `RF-24`, `RF-25`, `RF-26`, `RF-31`, `RF-32`, `RF-33`, `RNF-01`, `RNF-04`, `RNF-05`, `RNF-06`, `RNF-07`, `RNF-08`, `RNF-09`, `RS-04`, `RS-07`, `RS-09`.

### Criterios de aceptación

- **CA-UC06-01:** Cuando el usuario envía una pregunta en lenguaje natural, entonces el sistema acepta la consulta sin exigir conocimientos de programación.
- **CA-UC06-02:** Mientras la consulta está siendo procesada, entonces la interfaz muestra retroalimentación visual.
- **CA-UC06-03:** Cuando existe contexto documental relacionado, entonces este se incorpora al contexto utilizado para generar la respuesta.
- **CA-UC06-04:** Cuando el modelo genera una respuesta correctamente, entonces esta se muestra en la interfaz conversacional.
- **CA-UC06-05:** Después de procesar la consulta, entonces el sistema registra la consulta y el tiempo de respuesta asociados al chatbot.
- **CA-UC06-06:** Cuando la respuesta incluye listas o énfasis, el widget los presenta con formato legible en ambos temas; el contenido HTML del modelo se muestra como texto y no se ejecuta.
- **CA-UC06-07:** Cuando el script declara una región de contexto, cada pregunta incluye hasta 6000 caracteres de texto visible actualizado de esa región, sin HTML, formularios ni contenido marcado para excluir; el backend lo distingue del contexto RAG. Si la región no existe o el selector es inválido, la consulta continúa sin contexto de página.
- **CA-UC06-08:** Dada una conversación vigente, cuando el usuario proporciona un dato y después formula una pregunta de seguimiento desde el mismo chatbot y origen, entonces el modelo recibe los turnos textuales recientes dentro de los límites configurados; otro chatbot u origen no puede recuperar esa memoria.
- **CA-UC06-09:** Cuando una conversación vence o su identificador no corresponde al chatbot y origen, entonces el backend crea una conversación nueva sin exponer el historial anterior; las consultas y métricas históricas se conservan.
- **CA-UC06-10:** En la página de prueba, cada consulta contiene el texto visible actualizado del tablero de demostración y no contiene el encabezado, la navegación ni los mensajes del widget.
- **CA-UC06-11:** Al iniciar una nueva conversación o vencer el periodo de inactividad del widget, el siguiente mensaje no incorpora turnos de la conversación anterior.
- **CA-UC06-12:** Una identidad firmada vigente solo recupera memoria de su propia identidad, chatbot y origen; una credencial modificada, vencida o no disponible es rechazada.
- **CA-UC06-13:** La limpieza periódica elimina conversaciones vencidas y conserva consultas y métricas históricas.
- **CA-UC06-14:** Tras una respuesta completada, «Finalizar conversación» registra una sola oferta y muestra la encuesta; «Nueva conversación» y «Cerrar asistente» no la ofrecen automáticamente.
- **CA-UC06-15:** El usuario puede omitir o enviar una satisfacción de 1 a 5 con campos opcionales; un reenvío idéntico se confirma sin duplicar y uno diferente se rechaza. Un fallo de red conserva el borrador.
- **CA-UC06-16:** La API de encuesta rechaza de forma indistinguible conversaciones ajenas, vencidas o sin respuesta completada; exige origen e identidad vigentes y limita solicitudes.
- **CA-UC06-17 (RF-46):** Cuando el modelo empieza a generar, el widget muestra el primer fragmento de la respuesta antes de que termine la generación; el backend registra el tiempo hasta ese primer fragmento y el tiempo total. Si la transmisión falla a mitad, el widget conserva el texto recibido, informa el error y la consulta queda como fallida.
- **CA-UC06-18 (RF-47):** Cuando la respuesta se apoya en fuentes del chatbot, el widget muestra el nombre de cada documento usado (y su página si existe) sin exponer rutas internas ni fuentes de otros chatbots. Cuando no hay evidencia suficiente, la respuesta lo declara y no muestra fuentes.

## UC-07 — Realizar una consulta multimodal con imagen

**Actor principal:** Usuario final del chatbot

**Objetivo:** Resolver una consulta utilizando una imagen o captura de pantalla del dashboard junto con el contexto documental disponible.

**Precondiciones:**

- el chatbot debe estar disponible;
- el usuario debe proporcionar una imagen o captura cuando la consulta dependa de información visual.

**Flujo principal:**

1. El usuario abre el chatbot.
2. Proporciona una imagen o captura de pantalla.
3. Formula una pregunta relacionada con la imagen.
4. El sistema procesa la información visual.
5. El sistema recupera contexto documental cuando corresponda.
6. El sistema combina la consulta, la información documental y la información visual disponible.
7. El sistema envía el contexto al modelo configurado.
8. El sistema devuelve la respuesta al usuario.
9. El sistema registra la consulta y el tiempo de respuesta.

**Requisitos relacionados:** `RF-12`, `RF-16`, `RF-18`, `RF-19`, `RF-20`, `RF-21`, `RF-22`, `RF-24`, `RF-25`.

### Criterios de aceptación

- **CA-UC07-01:** Cuando el usuario proporciona una imagen admitida junto con una pregunta, entonces el sistema acepta ambos elementos para procesamiento.
- **CA-UC07-06:** Cuando el usuario pega una imagen en el campo de pregunta, el widget la muestra como adjunto revisable y permite quitarla antes de enviar la consulta.
- **CA-UC07-02:** Cuando la consulta depende de información visual, entonces el sistema incorpora esa información al contexto enviado al modelo.
- **CA-UC07-03:** Cuando también existe información documental relacionada, entonces el sistema puede combinar el contexto documental con la información visual disponible.
- **CA-UC07-04:** Cuando el procesamiento finaliza correctamente, entonces la respuesta se muestra en la interfaz conversacional.
- **CA-UC07-05:** El procesamiento de una consulta multimodal deberá registrar su tiempo de respuesta.

## UC-08 — Consultar métricas de uso

**Actor principal:** Investigador técnico o administrador

**Objetivo:** Consultar las métricas básicas registradas por BIDACHAT.

**Precondiciones:**

- el investigador debe estar autenticado;
- deben existir métricas registradas para mostrarlas.

**Flujo principal:**

1. El investigador abre la sección de métricas.
2. El sistema obtiene las métricas registradas.
3. El sistema las relaciona con el chatbot correspondiente.
4. El sistema muestra al menos la información de uso y tiempos de respuesta disponible.

**Requisitos relacionados:** `RF-24`, `RF-25`, `RF-26`, `RF-27`, `RNF-06`, `RNF-07`.

### Criterios de aceptación

- **CA-UC08-01:** Cuando existen consultas registradas, entonces el investigador puede consultar las métricas desde la aplicación web.
- **CA-UC08-02:** Las métricas mostradas deben estar asociadas al chatbot correspondiente.
- **CA-UC08-03:** El sistema deberá permitir consultar los tiempos de respuesta registrados.
- **CA-UC08-04:** Un usuario no autorizado no deberá acceder a las métricas administrativas.
- **CA-UC08-05:** Los gráficos y totales deben usar los mismos registros y filtros; se pueden consultar periodos de 7, 30 o 90 días, historial completo o fechas personalizadas inclusivas en UTC.
- **CA-UC08-06:** Al seleccionar un mes calendario, los gráficos muestran todos sus días en UTC. Las consultas se presentan con línea y área, y el tiempo medio con una línea suavizada que se interrumpe donde falta medición. Las agrupaciones diaria, semanal y mensual muestran periodos sin consultas como cero y tiempos sin medición como no disponibles; los filtros se conservan en la URL.
- **CA-UC08-07:** La interfaz permite recuperar fallos de carga, informa rangos inválidos y ofrece tablas accesibles con los valores de los gráficos de uso y satisfacción. Cada tabla muestra un máximo de 20 periodos por página y permite recorrer todos los periodos filtrados.
- **CA-UC08-08:** Las ofertas se agrupan por fecha UTC de oferta; participación usa respuestas/ofertas, CSAT usa puntuaciones 4 o 5/respuestas y claridad y resolución usan solo respuestas con esos datos. Sin muestra, la tasa se presenta como no disponible.
- **CA-UC08-09:** Solo el administrador puede consultar agregados y comentarios paginados; la limpieza de memoria conserva evaluaciones, la limpieza a 90 días borra texto y el borrado del chatbot elimina sus evaluaciones.

---

# 9. Trazabilidad de casos de uso

| Caso de uso | Requisitos funcionales principales |
|---|---|
| **UC-01** Autenticar investigador | RF-01, RF-02, RF-03, RF-43, RF-44, RF-45 |
| **UC-09** Gestionar cuentas | RF-40, RF-41, RF-42, RF-45, RF-48, RF-49 |
| **UC-02** Gestionar chatbots | RF-04, RF-05, RF-06, RF-07 |
| **UC-03** Configurar chatbot | RF-08, RF-09, RF-11 |
| **UC-04** Gestionar documentos y RAG | RF-13, RF-14, RF-15, RF-16, RF-17 |
| **UC-05** Integrar chatbot | RF-10, RF-23 |
| **UC-06** Consulta conversacional | RF-16, RF-18, RF-20, RF-21, RF-22, RF-24, RF-25, RF-26, RF-31, RF-32, RF-33, RF-37, RF-39, RF-46, RF-47 |
| **UC-07** Consulta multimodal | RF-12, RF-16, RF-18, RF-19, RF-20, RF-21, RF-22, RF-24, RF-25 |
| **UC-08** Consultar métricas | RF-24, RF-25, RF-26, RF-27, RF-38, RF-39 |

---

# 10. Criterio general de aceptación de la versión completa

La versión completa de BIDACHAT se considerará funcional cuando sea posible completar de extremo a extremo el siguiente flujo:

```text
Investigador inicia sesión
        |
        v
Crea y configura un chatbot
        |
        v
Asocia y carga documentos
        |
        v
El sistema procesa el conocimiento
        |
        v
El chatbot se integra en un dashboard
        |
        v
Usuario realiza una consulta
        |
        +----------------------+
        |                      |
        v                      v
   Consulta textual       Consulta + imagen
        |                      |
        +----------+-----------+
                   |
                   v
            Recuperación RAG
                   |
                   v
           Modelo de lenguaje
                   |
                   v
             Respuesta final
                   |
                   v
          Registro de métricas
```

Además:

- el acceso administrativo debe estar protegido;
- las fuentes de conocimiento de diferentes chatbots deben mantenerse aisladas;
- los secretos deben permanecer en el backend;
- el usuario debe recibir retroalimentación mientras una consulta se procesa;
- los tiempos de respuesta deben quedar registrados;
- la aplicación deberá poder ejecutarse de forma reproducible mediante Docker.

---

# 11. Observaciones pendientes de aprobación

1. **Normalización de RF:** este SRS corrige la duplicación actual de `RF-11` y `RF-12` mediante renumeración única.
2. **RNF-05 y RNF-10:** se mantienen separados aunque actualmente son similares.
3. **Criterios de aceptación:** los criterios `CA-*` fueron derivados de los requisitos existentes para volverlos verificables. La fuente de Notion establece que las historias de usuario deben tener criterios de aceptación, pero no contiene todavía estos criterios detallados.
4. **Umbrales de rendimiento y calidad:** resuelto el 2026-11-30. El usuario aprobó los umbrales RNF-16 a RNF-21 (sección 6.1) para la configuración de referencia con Vertex AI. RF-46 (streaming) y RF-47 (fuentes en la respuesta) se implementaron el 2026-11-30; el backend registra `first_token_ms` y `retrieval_ms` en cada consulta. Falta crear el conjunto de 50 preguntas y ejecutar la evaluación de la sección 6.2.
5. **Alcance de la versión completa:** las funcionalidades adicionales aprobadas deberán documentarse en una revisión posterior de este SRS.
6. **Perfil técnico:** aprobado el 2026-12-01. Las cuentas del panel tienen perfil administrador o técnico; solo el administrador gestiona cuentas (RF-40 a RF-42, RF-45, RS-15, UC-09). Las cuentas existentes pasan a administrador.
7. **Datos y vigencia de las cuentas:** aprobado el 2026-12-01. Nombre, fecha de registro editable (hoy por defecto) y fecha de finalización opcional que bloquea el acceso al vencer (RF-48, RF-49, UI-09). La fecha de finalización es el último día de acceso, en UTC.
8. **Orígenes del widget editables:** aprobado el 2026-12-02. Lista global (válida para todos los chatbots), gestionada solo por administradores; los orígenes de `WIDGET_ALLOWED_ORIGINS` siguen siendo fijos (RF-50, RS-10).
9. **Apariencia del widget desde el panel:** aprobado el 2026-12-08. El código de integración se pega una sola vez; el widget pide su apariencia a la API pública con la misma validación de origen y límite de uso de las consultas. Los atributos `data-*` explícitos siguen teniendo prioridad para no romper integraciones existentes (RF-51).

---

## Estado del documento

Este documento representa la línea base de especificación para la **versión completa** de BIDACHAT. Cada nuevo requisito aprobado deberá añadirse aquí antes de implementarse.


## Criterios de interfaz autorizados — 5 de octubre de 2026

La solicitud «ejecutalo» autoriza el cambio `professionalize-frontend-experience`.
Estos criterios amplían la aceptación de RF-01 a RF-10, RF-24 a RF-29 y RNF de
usabilidad; no añaden otro sistema de analítica ni alteran la arquitectura:

- UI-01: La navegación muestra sección, chatbot y paso actual y admite acceso directo, recarga y historial.
- UI-02: El retorno desde vista previa conserva el editor y la sesión vigente; una reautenticación mantiene un destino interno válido.
- UI-03: Los borradores requieren confirmación antes de descartarse; las rutas inválidas o eliminadas ofrecen una recuperación válida.
- UI-04: Ambos temas comparten componentes, estados legibles, foco visible y preferencia persistente; navegación y formularios se adaptan a móvil.
- UI-05: El resumen compara consultas por chatbot y resultados mediante agregados reales del mismo periodo; no genera series inexistentes.
- UI-06: La vista visual reutiliza el widget real, distingue apariencia de prueba conversacional y conserva fuentes compartidas al quitar una asociación.
- UI-07: Enlaces, recursos y script generado se verifican mediante recorridos de navegador e integración externa independiente, incluyendo errores y permisos denegados.
- UI-08 (aprobado el 10 de noviembre de 2026): La carga inicial de chatbots, resumen, métricas, documentos y configuración muestra skeletons acordes al contenido, con anuncio accesible, compatibilidad con ambos temas y movimiento reducido. Los estados vacíos y errores permanecen diferenciados de la carga.
- UI-09 (aprobado el 1 de diciembre de 2026): «Cuentas» es un módulo propio de la navegación, visible solo para administradores. Lista nombre, correo, perfil, fechas de registro y finalización y estado; crea y edita cada cuenta en una ventana modal accesible por teclado.
- UI-10 (aprobado el 2 de diciembre de 2026): Cada sección principal del panel tiene una ruta propia en inglés: `/` (Resumen), `/chatbots`, `/chatbots/new`, `/chatbots/{chatbot_id}`, `/documents`, `/metrics`, `/settings` y `/accounts`. Los parámetros de consulta se reservan para estado interno de la sección (paso del editor, chatbot y filtros). Cada ruta acepta solo los parámetros que define; cualquier otro, como el antiguo `?view=`, se rechaza sin redirigir. El aviso de cambios sin guardar se mantiene al cambiar de ruta y con el botón Atrás.
- UI-11 (aprobado el 2 de diciembre de 2026): La lista de chatbots ofrece un buscador por nombre que filtra al escribir, sin distinguir mayúsculas ni tildes; muestra cuántos coinciden, permite limpiar la búsqueda y anuncia el resultado a lectores de pantalla. La tecla `/` lleva al buscador.

La especificación detallada, escenarios y matriz L01–L18 se conservan en
`openspec/changes/professionalize-frontend-experience/`.

### Identidad del panel — 6 de octubre de 2026

El usuario aprobó el panel de referencia y el logo
`docs/brand/Logotipo BC de Circuito Futurista.png` para la identidad administrativa.
El panel incorpora la marca desvanecida del lateral, el lema «Datos que conversan»
y el bloque institucional BI-DATA, adaptados a los temas claro y oscuro.
El listado presenta la actividad acumulada mediante métricas existentes y un
acceso funcional para crear chatbots; los valores de la maqueta no son datos del sistema.

**Identidad por tema — 6 de octubre de 2026:** El panel usa «Logotipo BC de Circuitos Tecnológicos.png» en modo claro y «Logotipo BC de Circuito Futurista.png» en modo oscuro, incluidos sus usos en la marca BIDACHAT y el bloque BI-DATA. El lema «Datos que conversan» conserva el estilo manuscrito, inclinado, de dos líneas y con subrayado turquesa de la referencia aportada.

**Identidad del acceso — 7 de octubre de 2026 (sustituida por el criterio del 21 de octubre):** La pantalla de inicio de sesión cambia el logo con el tema. En modo oscuro utiliza `docs/brand/logotipo-autenticacion-blanco.png`; en modo claro conserva su variante para fondo claro.

### Logo de autenticación — 21 de octubre de 2026

- El inicio de sesión utiliza `/brand/login-logo-dark.png` en modo claro y oscuro, conservando las proporciones y los colores originales de la misma imagen.
