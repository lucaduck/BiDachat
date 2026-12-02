## Purpose

Define sesiones administrativas renovables y revocables que usan JWT de acceso
de corta duración sin persistir credenciales de larga duración en JavaScript.

## ADDED Requirements

### Requirement: Inicio de sesión con JWT de acceso
El sistema SHALL autenticar una cuenta activa mediante correo y contraseña y,
cuando las credenciales sean válidas, SHALL emitir un JWT de acceso firmado con
expiración corta y los identificadores de usuario y sesión necesarios para
autorizar solicitudes administrativas.

#### Scenario: Credenciales válidas
- **WHEN** una cuenta activa presenta un correo y una contraseña válidos
- **THEN** el sistema devuelve un JWT de acceso con tipo Bearer y su fecha de expiración
- **AND** no incluye la contraseña, su hash ni secretos de configuración en el JWT

#### Scenario: Credenciales inválidas o cuenta inactiva
- **WHEN** el correo o la contraseña son inválidos o la cuenta está inactiva
- **THEN** el sistema rechaza el login con una respuesta genérica sin revelar qué condición falló
- **AND** registra el intento dentro de los límites de acceso existentes

### Requirement: Refresh token protegido y rotatorio
El sistema MUST emitir un refresh token opaco de alta entropía en una cookie
`HttpOnly`, de alcance restringido a autenticación, con `SameSite` restrictivo y
con `Secure` habilitado en producción. El sistema MUST almacenar únicamente su
hash y MUST rotarlo de forma atómica después de cada renovación exitosa.

#### Scenario: Renovación válida
- **WHEN** el navegador presenta un refresh token activo y no vencido
- **THEN** el sistema revoca ese token, emite otro refresh token y devuelve un JWT de acceso nuevo

#### Scenario: Refresh token ausente, vencido o revocado
- **WHEN** una solicitud de renovación no contiene un refresh token válido y activo
- **THEN** el sistema rechaza la renovación y elimina la cookie de autenticación

#### Scenario: Reutilización de un refresh token rotado
- **WHEN** se vuelve a presentar un refresh token que ya fue sustituido
- **THEN** el sistema rechaza la solicitud y revoca la familia de sesión asociada

### Requirement: Validación administrativa en cada solicitud
La API SHALL validar la firma, emisor, audiencia, tipo y expiración del JWT de
acceso y SHALL comprobar que la sesión asociada no está revocada y que la cuenta
permanece activa antes de ejecutar una operación administrativa.

#### Scenario: JWT y sesión válidos
- **WHEN** una solicitud administrativa incluye un JWT válido para una sesión activa
- **THEN** la API ejecuta la autorización y permite continuar la operación

#### Scenario: JWT inválido o sesión revocada
- **WHEN** el JWT es inválido, está vencido, tiene audiencia o tipo incorrectos, o su sesión fue revocada
- **THEN** la API responde `401 Unauthorized` sin revelar información interna

### Requirement: Restauración segura de sesión
El frontend SHALL mantener el JWT de acceso únicamente en memoria y SHALL usar el
refresh token protegido para intentar restaurar una sesión después de recargar la
aplicación. El frontend MUST NOT guardar tokens de acceso o refresh tokens en
`localStorage` ni `sessionStorage`.

#### Scenario: Recarga con refresh token válido
- **WHEN** el panel se carga sin JWT en memoria y existe una cookie de refresh válida
- **THEN** el frontend obtiene un JWT nuevo antes de presentar funciones administrativas

#### Scenario: Recarga sin sesión renovable
- **WHEN** el intento de restauración es rechazado
- **THEN** el frontend muestra la pantalla de inicio de sesión y no conserva credenciales en almacenamiento web

### Requirement: Cierre y revocación de sesiones
El sistema SHALL permitir cerrar la sesión actual, SHALL revocar su familia de
refresh tokens y SHALL eliminar la cookie. Una cuenta desactivada o cuya contraseña
sea reemplazada MUST perder todas sus sesiones administrativas activas.

#### Scenario: Cierre de sesión actual
- **WHEN** un usuario autenticado solicita cerrar sesión
- **THEN** la sesión actual queda revocada y la cookie de refresh es eliminada

#### Scenario: Cambio de estado o contraseña
- **WHEN** una cuenta es desactivada o su contraseña es reemplazada
- **THEN** todas las sesiones asociadas a esa cuenta quedan revocadas dentro de la misma transacción

### Requirement: Migración de sesiones existentes
El despliegue SHALL invalidar de manera segura las sesiones opacas anteriores y
SHALL requerir un nuevo inicio de sesión sin eliminar las cuentas existentes.

#### Scenario: Token opaco anterior a la migración
- **WHEN** un cliente presenta un token emitido por el sistema anterior
- **THEN** la API lo rechaza y solicita autenticación con el flujo nuevo

