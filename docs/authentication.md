# Autenticación administrativa

BIDACHAT no tiene registro público. Cada cuenta del panel tiene uno de dos
perfiles:

| Perfil            | Qué puede hacer                                                                                                                                                  |
| ----------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Técnico**       | Todo el panel: chatbots, documentos, integración, métricas y configuración de solo lectura                                                                       |
| **Administrador** | Lo mismo que el técnico y, además, gestionar cuentas: crear técnicos o administradores, activarlas o desactivarlas, cambiar su perfil y reemplazar su contraseña |

`ADMIN_EMAIL` y `ADMIN_PASSWORD` crean la primera cuenta, como administrador,
solo cuando `users` está vacía (`ADMIN_NAME` opcional, «Administrador» por
defecto). Después, las cuentas se gestionan en el módulo **Cuentas** del panel,
visible solo para administradores, o mediante `/api/v1/users`. Una cuenta nueva
es técnica si no se indica otro perfil.

Cada cuenta guarda el nombre de la persona, una **fecha de registro** (hoy por
defecto, editable) y una **fecha de finalización** opcional. La fecha de
finalización es el último día de acceso, en UTC: desde el día siguiente la
cuenta no puede iniciar sesión, renovar la sesión ni usar sesiones abiertas.
Sus datos se conservan y un administrador puede ampliar o quitar la fecha
(RF-48, RF-49).

La API decide los permisos, no el panel: cada petición a `/api/v1/users` lee el
perfil de la cuenta en PostgreSQL y responde `403` a un técnico (RS-15). No se
puede desactivar ni pasar a técnico al último administrador activo (RF-42).

## Sesión

1. `POST /api/v1/auth/login` valida correo y contraseña.
2. El backend devuelve un JWT `HS256` con `sub`, `sid`, `iss`, `aud`, `iat`,
   `nbf`, `exp`, `type=access` y `jti`.
3. El frontend conserva el JWT únicamente en memoria.
4. El refresh token opaco se guarda como SHA-256 en `auth_sessions` y se envía
   mediante una cookie host-only `HttpOnly`, `SameSite=Strict`, limitada a
   `/api/v1/auth` y `Secure` en producción.
5. `/auth/refresh` rota el token y `/auth/logout` revoca toda la familia. Ambos
   exigen mismo origen.

Cada operación administrativa valida el JWT y comprueba en PostgreSQL que la
cuenta sigue activa y que la familia conserva una renovación vigente. Cambiar la
contraseña o el perfil, o desactivar una cuenta, revoca todas sus sesiones. La reutilización de
un refresh token sustituido revoca la familia completa.

## Configuración y operación

Genera el secreto sin incluirlo en el repositorio:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Configura `JWT_SECRET_KEY`, `JWT_ACCESS_TTL_MINUTES` (15 por defecto),
`JWT_REFRESH_TTL_MINUTES` (10080 por defecto), `JWT_ISSUER` y `JWT_AUDIENCE`.
Producción exige HTTPS para que la cookie `Secure` funcione. La
[migración consolidada](../database/migrations/001_bidachat_schema.sql) conserva
las cuentas al actualizar desde el esquema de sesiones opacas. En esa transición
se invalidan las sesiones anteriores y los administradores deben volver a iniciar
sesión. Repetir la migración sobre el esquema JWT conserva las sesiones vigentes.

La rotación de `JWT_SECRET_KEY` invalida los JWT actuales. Para una rotación
coordinada, actualiza el secreto del backend, despliega y comunica la necesidad
de autenticarse otra vez. Nunca registres JWT, refresh tokens, contraseñas ni el
secreto de firma.
