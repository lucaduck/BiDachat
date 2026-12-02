# Auditoría de seguridad de la aplicación completa

> La referencia a la migración 008 identifica el esquema evaluado el 22 de noviembre. La instalación y actualización vigentes utilizan [001_bidachat_schema.sql](../../database/migrations/001_bidachat_schema.sql).

Fecha: 22 de noviembre de 2026. Base: rama `develop` en `79688a1`, más los
cambios sin confirmar del árbol de trabajo (autenticación JWT, gestión de
cuentas y migración 008). Entorno: Docker Compose local con el override de
Vertex, `APP_ENV=development`, en Windows 11 con Docker Desktop y WSL.

Esta auditoría combina revisión de código, ejecución de las pruebas y pruebas
manuales contra el stack local. No incluye el VPS, Apache ni Cloudflare, ni
una prueba de penetración automatizada. Tampoco evalúa a fondo la inyección de
instrucciones contra los modelos. Los hallazgos que dependen de producción se
marcan como tales.

## Resumen

| ID   | Severidad   | Hallazgo                                                                      | Requisito    | Estado                                           |
| ---- | ----------- | ----------------------------------------------------------------------------- | ------------ | ------------------------------------------------ |
| A-01 | Alta        | El límite de consultas públicas se elude falsificando `X-Forwarded-For`       | RS-08        | Corregido el 23/11 (local)                       |
| A-02 | Alta        | `pypdf` 6.19.0 con 18 vulnerabilidades conocidas procesa documentos subidos   | RS-06        | Corregido el 23/11                               |
| A-03 | Media       | No se envían cabeceras de seguridad HTTP (CSP, marcos, HSTS)                  | RS-03, RS-12 | Confirmado en local                              |
| A-04 | Media       | Contraseñas de un carácter y cambio de credenciales sin reautenticación       | RS-01, RS-05 | Confirmado por código                            |
| A-05 | Media       | Cualquier persona puede bloquear el inicio de sesión de todas las cuentas     | RS-01        | Confirmado por código                            |
| A-06 | Media       | Next.js 16.4.2 y `certifi` con avisos publicados                              | —            | Confirmado con `npm audit`                       |
| A-07 | Baja        | DOCX sin límite de descompresión; el análisis bloquea el bucle de eventos     | RS-06        | Confirmado por código                            |
| A-08 | Baja        | La verificación de mismo origen confía en `X-Forwarded-Proto` del cliente     | RS-14        | Confirmado en local                              |
| A-09 | Baja        | Parámetros de `scrypt` por debajo de la recomendación actual                  | —            | Confirmado por código                            |
| A-10 | Baja        | La familia de sesión no tiene duración máxima absoluta                        | RS-13        | Confirmado por código                            |
| A-11 | Baja        | El login acepta solicitudes sin cabecera `Origin`                             | RS-14        | Confirmado en local                              |
| A-12 | Informativa | El widget envía texto visible del dashboard y capturas a proveedores externos | RS-04        | Por diseño; falta documentar                     |
| A-13 | Informativa | Las pruebas de integración usan la base de desarrollo si existe `.env`        | —            | Confirmado por código                            |
| A-14 | Informativa | La imagen base del frontend no está fijada por digest                         | —            | Confirmado por código                            |
| A-15 | Informativa | Restos del modelo de sesión opaca (`session_ttl_minutes`, `SECRET_KEY`)       | —            | Parcial: `session_ttl_minutes` retirado el 02/12 |

## Hallazgos

### A-01 · Alta · Elusión del límite de consultas públicas

**Dónde.** `backend/app/api/queries.py:34` y `backend/app/api/satisfaction.py:43`
identifican al cliente con `request.client.host`. Uvicorn arranca con
`--proxy-headers --forwarded-allow-ips='*'` en `docker-compose.yml` y en
`docker-compose.production.yml`. `docker/nginx/default.conf` usa
`$proxy_add_x_forwarded_for`, que añade la IP real a la cabecera recibida en
lugar de reemplazarla.

**Evidencia.** Doce consultas a un chatbot inexistente con la misma
`X-Forwarded-For` devolvieron `404` diez veces y después `429`. Las mismas
doce consultas, cambiando la cabecera en cada una, devolvieron `404` todas las
veces. El log del backend registró como cliente la IP inventada.

**Impacto.**

- Cualquier cliente HTTP puede hacer consultas ilimitadas. `Origin` se
  falsifica fuera del navegador y el identificador del chatbot es público en el
  código de integración, así que cada consulta puede generar costo en Vertex,
  Gemini, OpenAI u OpenRouter y ocupar Ollama.
- `_requests` es un `defaultdict` que nunca elimina claves. Con IP rotativas
  crece sin límite y consume la memoria del backend.
- En producción, la guía de Apache reemplaza `X-Forwarded-For` por
  `REMOTE_ADDR`, lo que neutraliza la falsificación. Pero detrás de Cloudflare
  `REMOTE_ADDR` es una IP de Cloudflare: muchos visitantes comparten contador
  y reciben `429` por tráfico ajeno. Esto no se verificó en el VPS.

**Recomendación.**

1. En Nginx, `proxy_set_header X-Forwarded-For $remote_addr;`, o el módulo
   `realip` confiando solo en la IP del proxy anterior.
2. En Uvicorn, sustituir `'*'` por la dirección o red de Nginx.
3. En Apache detrás de Cloudflare, `mod_remoteip` con `CF-Connecting-IP`
   aceptado solo desde los rangos publicados por Cloudflare.
4. Añadir un tope global o por chatbot en el mismo proceso y borrar las colas
   vacías. No hace falta Redis mientras haya una sola réplica.

### A-02 · Alta · `pypdf` vulnerable en el procesamiento de documentos

**Dónde.** `backend/requirements.txt` fija `pypdf==6.19.0`; lo usa
`backend/app/services/document_processing_service.py`.

**Evidencia.** `pip-audit -r requirements.txt` reporta 18 avisos para
`pypdf` 6.19.0. Todos tienen corrección, la última en 6.21.4. La mayoría de los
avisos de `pypdf` publicados hasta ahora son de consumo de recursos; hay que
revisar cada uno antes de dar su alcance por cerrado.

**Impacto.** Solo una cuenta administrativa puede subir documentos. Aun así,
los PDF suelen venir de terceros, y el análisis corre de forma síncrona dentro
de la petición (A-07): un PDF malicioso puede detener toda la API, incluidas
las consultas del widget.

**Recomendación.** Actualizar a `pypdf>=6.21.4` en `pyproject.toml`, `uv.lock`
y `requirements.txt` y volver a ejecutar las pruebas de ingesta.

### A-03 · Media · Sin cabeceras de seguridad HTTP

**Evidencia.** `GET /` y `GET /api/v1/health` a través de Nginx no devuelven
`Content-Security-Policy`, `X-Frame-Options` ni `frame-ancestors`, ni tampoco
`X-Content-Type-Options`, `Referrer-Policy` o `Strict-Transport-Security`.
Next.js añade `X-Powered-By: Next.js`. Producción monta el mismo
`docker/nginx/default.conf`.

**Impacto.** El panel puede cargarse dentro de un `iframe` ajeno
(_clickjacking_). Sin CSP no hay segunda barrera ante un XSS. Mantener el JWT
en memoria (RS-12) evita que se lea desde almacenamiento, pero un script
inyectado puede seguir usando la sesión activa. La revisión del 16 de octubre
ya dejó este punto abierto.

**Recomendación.**

- Panel: `Content-Security-Policy` con `frame-ancestors 'none'`,
  `X-Content-Type-Options: nosniff` y `Referrer-Policy: same-origin`.
- `poweredByHeader: false` en `next.config.ts`.
- `Strict-Transport-Security` en el terminador TLS.
- `widget-example.html` y el script del widget necesitan su propia política,
  porque se cargan desde dashboards de otros orígenes.

### A-04 · Media · Política de contraseñas y cambio de credenciales

**Dónde.** `backend/app/schemas/user.py` acepta `password` con
`min_length=1`; `bootstrap.py` no valida `ADMIN_PASSWORD`. `PUT /users/{id}`
cambia el correo o la contraseña de cualquier cuenta, incluida la propia, sin
pedir la contraseña actual.

**Impacto.** Se pueden crear cuentas con contraseñas triviales. Quien obtenga
un JWT de acceso (15 minutos de validez) puede cambiar la contraseña de otra
cuenta, lo que revoca las sesiones de su dueño, y después entrar con la nueva
contraseña. Así convierte un acceso temporal en control permanente. Todas las
cuentas tienen los mismos permisos por diseño, pero no queda registro de quién
cambió qué.

**Recomendación.**

- Longitud mínima de 12 caracteres en el esquema y en el arranque.
- Pedir la contraseña actual al cambiar las propias credenciales.
- Registrar en el log del servidor quién crea, modifica o desactiva cuentas.

### A-05 · Media · Bloqueo del inicio de sesión

**Dónde.** `backend/app/services/login_rate_limit_service.py`: 60 fallos
globales por minuto bloquean todos los inicios de sesión, y 5 fallos en 15
minutos bloquean una cuenta.

**Impacto.** Sin autenticarse, un atacante bloquea el panel para todas las
cuentas con una solicitud por segundo, o bloquea una cuenta concreta conociendo
su correo. El contador no tiene dimensión por IP.

**Recomendación.** Cuando A-01 dé una IP fiable, añadir un contador por IP.
Además, subir el umbral global o convertirlo en un retardo progresivo en lugar
de un bloqueo, y conservar el contador por cuenta.

### A-06 · Media · Dependencias con avisos publicados

- `next` 16.4.2: `npm audit --omit=dev` reporta avisos de severidad moderada
  sobre fuga de caché entre parámetros, el optimizador de imágenes SVG y
  cookies `HttpOnly` en rutas Edge. La corrección está en 16.4.5 o posterior.
  No se comprobó cuáles afectan a este panel.
- `certifi`: dos avisos con versión corregida disponible.

**Recomendación.** Actualizar ambos paquetes y regenerar los informes
`dependency-audit-*.json`.

### A-07 · Baja · DOCX sin límite de descompresión y análisis síncrono

`DocumentService._validate_content` solo comprueba que el ZIP contenga
`[Content_Types].xml`. Un DOCX de 20 MB puede descomprimirse hasta varios GB.
`DocumentProcessingService._extract_content` llama a `_extract_text` (pypdf,
python-docx) directamente dentro de una función `async`, sin hilo aparte, así
que el análisis bloquea al resto de solicitudes.

**Recomendación.**

- Sumar `ZipInfo.file_size` y rechazar los archivos que superen un límite o
  una relación de compresión excesiva.
- Ejecutar la extracción con `asyncio.to_thread`.

### A-08 · Baja · Mismo origen basado en cabeceras del cliente

`_require_same_origin` en `backend/app/api/auth.py` compara `Origin` con
`X-Forwarded-Proto` y `Host`. Nginx reenvía el `X-Forwarded-Proto` que manda
el cliente (`map $http_x_forwarded_proto`). Se comprobó que una petición con
`Origin: https://127.0.0.1:3000` y `X-Forwarded-Proto: https` supera la
verificación sobre HTTP. Un navegador no puede fijar esa cabecera en una
petición entre sitios, así que el impacto práctico es bajo.

**Recomendación.** Que solo el terminador TLS fije `X-Forwarded-Proto`, y en
producción comparar con un origen público configurado.

### A-09 · Baja · Coste de `scrypt`

`core/security.py` usa `N=2^14, r=8, p=1`. OWASP recomienda hoy `N=2^17` con
`r=8, p=1`. `verify_password` rechaza cualquier hash con otros parámetros, así
que subir el coste exige migrar: verificar con los parámetros guardados y
volver a calcular el hash en el siguiente login correcto.

### A-10 · Baja · Sesiones sin duración absoluta

Cada renovación crea un refresh token con siete días más de vida dentro de la
misma familia. Una sesión renovada al menos una vez por semana no caduca nunca.
Conviene guardar la fecha de inicio de la familia y rechazar renovaciones
pasado un máximo, por ejemplo 30 días.

### A-11 · Baja · Login sin `Origin`

`POST /auth/login` respondió `200` sin cabecera `Origin`. Con
`SameSite=Strict` el riesgo de CSRF de login es bajo. Aplicar
`_require_same_origin` también al login sería coherente con RS-14.

### A-12 · Informativa · Datos del dashboard hacia proveedores externos

El widget envía hasta 6000 caracteres de texto visible de la página y, si el
usuario la adjunta, una captura de pantalla. Según el modelo del chatbot, esos
datos llegan a Vertex, Gemini, OpenAI u OpenRouter. Las claves siguen en el
backend (RS-04), pero los datos del dashboard salen de la infraestructura
controlada. Debe constar en la documentación para quien integra el widget y,
si los datos son sensibles, limitarse a Ollama.

### A-13 · Informativa · Pruebas de integración contra la base de desarrollo

`Settings` lee el `.env` de la raíz. Las pruebas marcadas `integration` usan
ese `DATABASE_URL` si no hay otro, así que en Linux escriben en la base de
desarrollo. Para esta auditoría se ejecutaron contra un PostgreSQL desechable.
Lo recomendable es exigir una variable propia de pruebas o rechazar las bases
cuyo nombre no termine en `_test`.

### A-14 · Informativa · Imagen del frontend sin digest

`docker/frontend.Dockerfile` usa `node:24-alpine` sin digest. Las imágenes de
Python, Nginx, PostgreSQL, Ollama y LiteLLM sí están fijadas.

### A-15 · Informativa · Restos del modelo de sesión opaca

`GET /api/v1/settings` sigue devolviendo `session_ttl_minutes`, que ya no
controla nada con JWT. El `.env` local conserva `SECRET_KEY` y
`SESSION_TTL_MINUTES`, que no están en `.env.example`. Conviene quitarlos para
que nadie crea que siguen vigentes.

## Controles verificados

| Control                      | Evidencia                                                                                                                                                                        |
| ---------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| JWT de acceso (RS-11)        | HS256 fijo, se exigen `iss`, `aud`, `exp`, `nbf`, `type` y `jti`. Cada petición comprueba en PostgreSQL que la cuenta siga activa y la familia no esté revocada.                 |
| Refresh tokens (RS-13)       | 32 bytes aleatorios, solo se guarda su SHA-256. Cookie `HttpOnly`, `SameSite=Strict`, `Path=/api/v1/auth` y `Secure` en producción.                                              |
| Rotación y reutilización     | En vivo: la renovación devuelve `200`; reutilizar el token anterior devuelve `401` y revoca la familia, de modo que el token nuevo también devuelve `401`.                       |
| Mismo origen (RS-14)         | Renovar desde `https://evil.example` devuelve `403`.                                                                                                                             |
| Token en memoria (RS-12)     | El frontend no guarda tokens en `localStorage` ni `sessionStorage` y borra la clave heredada. Cierra el riesgo abierto el 16 de octubre.                                         |
| Autorización (RS-01, RS-02)  | Todas las rutas de chatbots, documentos, modelos, métricas, satisfacción, cuentas y configuración dependen de `get_current_session`. Sin token responden `401`.                  |
| Enumeración de cuentas       | Si la cuenta no existe se ejecuta igualmente una derivación `scrypt`; el mensaje es el mismo en ambos casos.                                                                     |
| Aislamiento RAG (RS-07)      | La recuperación filtra por `ChatbotDocument.chatbot_id`. La memoria conversacional exige que coincidan chatbot, origen e identidad firmada.                                      |
| Origen del widget (RS-10)    | Sin `Origin`, con `Origin` no autorizado o con dos cabeceras `Origin`: `403`. La solicitud previa CORS desde un origen ajeno: `400`.                                             |
| Identidad firmada del widget | HMAC-SHA256 con clave derivada por chatbot y origen, vigencia máxima de 10 minutos y comparación en tiempo constante.                                                            |
| Carga de documentos (RS-06)  | Lista de extensiones y tipos MIME, firmas mágicas, UTF-8 para texto y límite de tamaño. El nombre en disco es un UUID; el nombre original se reduce con `Path.name`.             |
| Imágenes en consultas        | Base64 estricto, 4 MiB como máximo, tipo MIME permitido y firma coherente con el tipo.                                                                                           |
| Errores (RS-09)              | El `500` es genérico y los fallos del proveedor se traducen a `503`. `/settings` solo devuelve indicadores booleanos, nunca claves.                                              |
| XSS en el widget             | Las respuestas se insertan con `textContent`; los enlaces solo admiten `http(s)` y llevan `rel="noopener noreferrer"`. El color se valida con `^#[0-9a-fA-F]{6}$`.               |
| XSS en el panel              | No se usa `dangerouslySetInnerHTML` ni `eval`.                                                                                                                                   |
| Inyección de instrucciones   | El contexto, el historial y los documentos se marcan como datos no confiables y se omiten las líneas con forma de instrucción. Mitiga el riesgo, pero no lo elimina.             |
| Secretos (RS-04)             | `.env` y `storage/` están excluidos de Git. Una búsqueda de patrones de claves en los archivos versionados no encontró nada. La credencial de Vertex está fuera del repositorio. |
| Exposición de red            | En desarrollo los puertos se ligan a `127.0.0.1`; en producción solo Nginx publica puerto. Backend y frontend corren sin privilegios de root.                                    |
| LiteLLM                      | Exige `LITELLM_MASTER_KEY` de al menos 32 caracteres, tiene la interfaz de administración desactivada y no publica puerto.                                                       |
| CI/CD                        | Acciones fijadas por SHA. Solo se usa `pull_request`, nunca `pull_request_target`. El despliegue exige un PR fusionado desde `develop` del mismo repositorio.                    |

## Pruebas ejecutadas

- Ruff (`check` y `format --check`): sin errores.
- `pytest -m "not external"` en WSL contra PostgreSQL desechable: 149 pasan,
  4 deseleccionadas. En Windows nativo fallan 7, todas por el entorno (bucle
  `ProactorEventLoop` de psycopg, scripts `sh` y saltos de línea CRLF).
- Frontend: ESLint y `tsc --noEmit` sin errores; Vitest 28/28. Prettier
  falla en `components/auth/session-provider.tsx` y `services/api-client.ts`.
- Widget: el build termina correctamente.
- `pip-audit -r backend/requirements.txt` y `npm audit --omit=dev`.
- Pruebas manuales con `curl` a través de Nginx: login, renovación,
  reutilización, origen, rutas sin token, cabeceras de seguridad, CORS,
  origen del widget y límite de consultas.

## Incidencias operativas encontradas

- LiteLLM se reiniciaba en bucle con `docker compose up`. El `.env` activa
  `COMPOSE_PROFILES=vertex`, pero el montaje de la credencial está en
  `docker-compose.vertex.yml`, que no se carga por defecto. Hay que arrancar
  con `-f docker-compose.yml -f docker-compose.vertex.yml` o definir
  `COMPOSE_FILE` en `.env`, y explicarlo en el README.
- `backend/.venv` y `frontend/node_modules` se crearon desde WSL. En Windows
  nativo no sirven: los binarios nativos son de Linux.

## Estado de las condiciones abiertas el 16 de octubre

| Condición                              | Estado                                                                    |
| -------------------------------------- | ------------------------------------------------------------------------- |
| Identidad del cliente tras Cloudflare  | Corregida en Nginx y Uvicorn (A-01); falta `mod_remoteip` en el VPS.      |
| Permisos y retención de logs en el VPS | Sin verificar: queda fuera de esta auditoría.                             |
| Límite conversacional bajo carga real  | Sin medir. Con A-01 corregido ya puede medirse.                           |
| Token en `localStorage` y CSP          | Token resuelto con JWT en memoria (RS-12); la CSP sigue pendiente (A-03). |

## Prioridad sugerida

1. A-01 y A-02: corregidos el 23 de noviembre (ver más abajo).
2. A-03, A-04, A-05 y A-06 en el mismo ciclo.
3. A-07 a A-11 como endurecimiento.
4. A-12 a A-15 como documentación y limpieza.

## Correcciones del 23 de noviembre de 2026

### A-01

- [`docker/nginx/default.conf`](../../docker/nginx/default.conf) incluye una
  lista de proxies confiables que cambia según el entorno y reenvía
  `X-Forwarded-For $remote_addr` en lugar de añadir a la cadena recibida. En
  desarrollo no se confía en ningún proxy; en producción, solo en el loopback
  y las redes privadas desde las que Docker presenta a Apache.
- Uvicorn acepta encabezados de proxy solo desde `10.0.0.0/8`,
  `172.16.0.0/12` y `192.168.0.0/16`, no desde `*`.
- `SlidingWindowRateLimiter` (`backend/app/core/rate_limit.py`) sustituye los
  diccionarios de `queries.py` y `satisfaction.py`. Purga una vez por ventana
  los clientes vencidos, así la memoria ya no crece con cada IP nueva. Los
  límites aprobados (10 y 20 por minuto) no cambian.
- El workflow de publicación copia `trusted-proxies.production.conf` al VPS.
  [`reverse-proxy.md`](../deployment/reverse-proxy.md) explica la cadena y
  cómo comprobarla.

**Verificación.** En local, doce consultas cambiando `X-Forwarded-For`
devuelven diez `404` y luego `429`; el backend registra la IP real de la
conexión. Con un Nginx desechable que usa la configuración de producción:

- una IP enviada por el proxy confiable llega al backend;
- en una cadena, el backend recibe la última dirección no confiable y no la
  que antepuso el cliente.

**Pendiente.** Configurar `mod_remoteip` con `CF-Connecting-IP` en Apache y
repetir la prueba en el VPS.

### A-02

`pypdf` pasa de 6.19.0 a 6.21.4 en `uv.lock` y `requirements.txt`, y el
mínimo en `pyproject.toml` sube a `>=6.21.4`. `pip-audit` ya no reporta
`pypdf`; siguen los dos avisos de `certifi` (A-06).

**Verificación.** Ruff sin errores. `pytest -m "not external"` en WSL con
PostgreSQL desechable: 152 pasan, incluidas tres pruebas nuevas del limitador.
El contenedor reconstruido ejecuta `pypdf` 6.21.4 y `nginx -t` es correcto.
