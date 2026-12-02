## Context

Véase [proposal.md](proposal.md) para la motivación. BIDACHAT tiene un backend
FastAPI único, un panel Next.js del mismo origen y PostgreSQL disponible en cada
operación administrativa. La autenticación vigente genera un token aleatorio,
guarda su hash en `auth_sessions` y conserva el token original en `localStorage`.
La tabla `users` admite varias filas, pero solo el bootstrap crea cuentas y no hay
API de administración. El widget público conserva su autorización por origen,
identidad opcional y límites; no forma parte de la sesión administrativa.

El diseño mantiene la arquitectura cliente-servidor y la base PostgreSQL descrita
en [docs/database-design.md](../../../docs/database-design.md). No incorpora un
proveedor de identidad, otro almacén ni un servicio independiente.

## Goals / Non-Goals

**Goals:**

- Emitir JWT de acceso corto, verificable y asociado a una sesión revocable.
- Mantener credenciales de larga duración fuera del acceso de JavaScript.
- Admitir múltiples cuentas administrativas con los mismos permisos.
- Revocar sesiones inmediatamente al cerrar sesión, desactivar una cuenta o
  reemplazar su contraseña.
- Preservar límites de login, mensajes genéricos y protección de endpoints.
- Migrar sin eliminar usuarios, chatbots ni autoría existente.

**Non-Goals:**

- Añadir roles, permisos granulares, OAuth, SSO o autenticación multifactor.
- Autenticar visitantes del widget mediante el JWT administrativo.
- Distribuir validación JWT entre microservicios o añadir Redis.
- Permitir eliminación física de usuarios o transferencia de autoría.

## Decisions

### JWT firmado con secreto simétrico y validación con estado

El backend emitirá JWT `HS256` mediante PyJWT. `JWT_SECRET_KEY` será un secreto de
al menos 32 bytes configurado solo en el backend. El token incluirá `sub` (usuario),
`sid` (familia de sesión), `iss`, `aud`, `iat`, `nbf`, `exp` y `type=access`; no
incluirá correo, contraseña ni permisos. La duración predeterminada será 15 minutos
y será configurable con un límite superior pequeño.

Cada solicitud verificará criptografía y claims y después comprobará en PostgreSQL
que la familia de sesión conserva un refresh token activo y que el usuario está
activo. Se mantiene una consulta por solicitud, pero se preservan revocación
inmediata y RS-02. La alternativa puramente stateless reduciría consultas, pero
permitiría que una cuenta desactivada siguiera operando hasta expirar el JWT.

### Refresh token opaco y familia de sesión

`auth_sessions` representará tokens de renovación, no tokens de acceso. La
migración eliminará las sesiones antiguas y adaptará la tabla con:

- `refresh_token_hash` único;
- `family_id` indexado, compartido por todas las rotaciones de un login;
- `replaced_by_id` opcional hacia la siguiente rotación;
- fechas existentes de creación, expiración y revocación.

Cada usuario tendrá relación uno a muchos con sesiones; una familia tendrá una
cadena de uno a muchos registros de rotación. El token original tendrá alta
entropía y solo su SHA-256 llegará a PostgreSQL. La renovación bloqueará la fila,
revocará el registro usado e insertará el reemplazo dentro de una transacción. La
reutilización de un registro sustituido revocará todos los registros de la familia.

La cookie será host-only, `HttpOnly`, `SameSite=Strict`, con ruta
`/api/v1/auth`; usará `Secure` cuando `APP_ENV=production`. El refresh durará siete
días de forma predeterminada y será configurable. Refresh y logout exigirán una
solicitud del mismo origen además de las defensas de la cookie.

### Token de acceso solo en memoria

El `SessionProvider` guardará el JWT únicamente en estado React. Al cargar la
aplicación llamará una vez a `/auth/refresh` con credenciales same-origin. Las
peticiones concurrentes compartirán una sola promesa de renovación para evitar
rotaciones duplicadas. La coordinación entre pestañas comunicará login y logout
sin escribir tokens en almacenamiento web.

Ante `401`, el cliente intentará una renovación una sola vez y repetirá la
petición original únicamente si obtiene otro JWT. Un segundo `401` limpiará el
estado y mostrará el login. No se reintentará automáticamente una operación si el
cuerpo no puede reproducirse con seguridad.

### Administración sin jerarquía de roles

Todas las filas activas de `users` serán investigadores autorizados equivalentes.
Se expondrán `GET /users`, `POST /users`, `GET /users/{user_id}` y
`PUT /users/{user_id}` detrás de la dependencia administrativa existente. No se
ofrecerá `DELETE`: la desactivación conserva `chatbots.created_by` y la trazabilidad.

`users.created_by` será una FK nullable a `users.id`: `NULL` identifica la cuenta
de bootstrap y `ON DELETE SET NULL` conserva el registro aunque una futura política
permita eliminar cuentas. La creación y actualización no devolverán hashes. Una
actualización de estado bloqueará las cuentas activas y comprobará en la misma
transacción que al menos una permanezca activa. Desactivar o cambiar contraseña
revocará todas las familias de la cuenta antes del commit.

No se añade un campo `role`: todos los usuarios actuales ya representan acceso
administrativo y una jerarquía requeriría reglas funcionales nuevas.

### Aprovisionamiento y secretos

El bootstrap usará `ADMIN_EMAIL` y `ADMIN_PASSWORD` solo si la tabla `users` está
vacía. Si hay cualquier cuenta, ignorará ambas variables y nunca reemplazará una
contraseña. La aplicación fallará al iniciar si no existe ninguna cuenta y faltan
esas variables, o si falta `JWT_SECRET_KEY`.

`.env.example` documentará el secreto y las duraciones sin proporcionar un secreto
real. Docker Compose pasará estas variables exclusivamente al backend.

### Transacciones y errores

Login creará la sesión y limpiará el límite de cuenta en un commit. Refresh
rotará exactamente una fila bajo bloqueo. Actualizar una cuenta y revocar sus
sesiones ocurrirá en un solo commit. Los conflictos de correo serán respuestas
controladas y no expondrán restricciones SQL. Errores de tokens conservarán
mensajes genéricos y no registrarán tokens completos.

## Risks / Trade-offs

- [JWT con validación en base no elimina la consulta por solicitud] → Se acepta
  para conservar revocación inmediata y simplificar la arquitectura actual.
- [Rotaciones simultáneas entre pestañas pueden parecer reutilización] → El
  frontend serializará refresh y sincronizará el estado; el backend mantendrá la
  política estricta ante reutilización real.
- [Un secreto de firma débil compromete todos los JWT] → Validar longitud mínima,
  mantenerlo fuera del repositorio y documentar rotación operativa.
- [La migración invalida sesiones existentes] → Desplegar como cambio coordinado y
  comunicar que el primer acceso posterior requiere login.
- [Administradores equivalentes pueden modificar a sus pares] → Proteger la última
  cuenta activa, registrar creador y conservar la ausencia de roles aprobada.
- [Cookie Secure impide refresh sobre HTTP de producción] → Exigir HTTPS en
  producción; desarrollo conserva cookie sin `Secure` solo bajo `APP_ENV=development`.

## Migration Plan

1. Incorporar la dependencia JWT, configuración y pruebas unitarias de tokens.
2. Aplicar la migración: añadir autoría de usuarios, invalidar sesiones antiguas y
   convertir `auth_sessions` al modelo de refresh rotatorio.
3. Desplegar backend con login, refresh, logout y administración de cuentas.
4. Desplegar el frontend que elimina credenciales almacenadas y restaura por cookie.
5. Actualizar el SRS, diseño de datos, API y arquitectura; ejecutar pruebas de
   autenticación, integración PostgreSQL, frontend y flujo en navegador.

El rollback de código puede restaurar el esquema mediante la migración inversa,
pero no puede recuperar tokens invalidados; todos los usuarios deberán iniciar
sesión nuevamente. Los usuarios y sus contraseñas protegidas se conservan.
