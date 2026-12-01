# Autenticación administrativa

BIDACHAT admite varias cuentas administrativas equivalentes. No existen roles ni
registro público. `ADMIN_EMAIL` y `ADMIN_PASSWORD` aprovisionan la primera cuenta
solo cuando `users` está vacía; después se administran las cuentas desde
Configuración o mediante `/api/v1/users`.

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
contraseña o desactivar una cuenta revoca todas sus sesiones. La reutilización de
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
