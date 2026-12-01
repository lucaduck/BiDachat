## Why

BIDACHAT aprovisiona actualmente una sola cuenta mediante variables de entorno y
mantiene un token opaco persistido en el navegador. El proyecto necesita admitir
múltiples investigadores autorizados y renovar sesiones administrativas sin
exponer un token de larga duración a JavaScript, ampliando RF-01 a RF-03 y
manteniendo RS-01 a RS-04 y RS-09.

## What Changes

- Incorporar cuentas administrativas múltiples, con creación, consulta,
  actualización, activación y desactivación desde funciones protegidas.
- Conservar `ADMIN_EMAIL` y `ADMIN_PASSWORD` únicamente para aprovisionar la
  primera cuenta cuando la instalación todavía no tiene usuarios.
- Sustituir el token opaco de acceso por un JWT firmado, de duración corta y
  transmitido mediante `Authorization: Bearer`.
- Incorporar un refresh token opaco, rotatorio y revocable en una cookie
  `HttpOnly`, `Secure` en producción y con política `SameSite` restrictiva.
- Añadir renovación de sesión, cierre de la sesión actual y revocación de todas
  las sesiones cuando una cuenta se desactive o cambie su contraseña.
- Evitar la desactivación de la última cuenta administrativa activa.
- Actualizar la interfaz administrativa, las migraciones, la documentación y las
  pruebas críticas de autenticación y autorización.
- **BREAKING**: la respuesta de login y la persistencia del frontend cambian; el
  token de acceso deja de almacenarse en `localStorage` y las sesiones opacas
  existentes dejan de ser válidas después de la migración.

## Capabilities

### New Capabilities

- `jwt-session-authentication`: Inicio, renovación, validación y revocación de
  sesiones administrativas con JWT de acceso corto y refresh token rotatorio.
- `administrator-management`: Administración segura de múltiples cuentas
  autorizadas, incluida la protección de la última cuenta activa.

### Modified Capabilities

No existen especificaciones principales OpenSpec que deban modificarse; el SRS
vigente se actualizará durante la aplicación para incorporar los requisitos
aprobados y su trazabilidad.

## Impact

- Backend: rutas de autenticación, servicio de sesiones, seguridad, configuración,
  modelos SQLAlchemy, bootstrap y una nueva migración PostgreSQL.
- Frontend: proveedor de sesión, cliente API, pantalla de acceso y una superficie
  protegida para administrar cuentas.
- API: nuevos contratos de refresh y administración de usuarios; cambio del
  contrato de login y logout.
- Seguridad: nuevo secreto de firma en configuración del backend, cookies seguras,
  rotación de refresh tokens y comprobaciones de revocación.
- Dependencias: biblioteca Python de JWT compatible con el stack FastAPI existente;
  no se añade otro servicio ni almacén.
- Pruebas y documentación: autenticación, expiración, renovación, reutilización de
  tokens, autorización administrativa y migración de sesiones existentes.
