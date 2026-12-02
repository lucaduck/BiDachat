## Purpose

Permitir que BIDACHAT mantenga varias cuentas administrativas activas con
aprovisionamiento controlado, trazabilidad y protección contra el bloqueo total.

## ADDED Requirements

### Requirement: Aprovisionamiento inicial
El sistema SHALL utilizar las credenciales administrativas de configuración para
crear la primera cuenta solamente cuando no exista ningún usuario. Después del
aprovisionamiento inicial, cambiar esas variables MUST NOT sobrescribir cuentas o
contraseñas existentes.

#### Scenario: Instalación sin usuarios
- **WHEN** el backend inicia con una base sin usuarios y las credenciales iniciales están configuradas
- **THEN** crea una cuenta activa con el correo normalizado y la contraseña protegida

#### Scenario: Instalación con usuarios existentes
- **WHEN** el backend inicia y ya existe al menos una cuenta
- **THEN** no crea ni actualiza cuentas a partir de las credenciales iniciales

### Requirement: Creación de administradores
Una cuenta autenticada y activa SHALL poder crear otra cuenta administrativa con
un correo único y una contraseña que cumpla la política aprobada. El sistema SHALL
registrar quién creó la cuenta y MUST NOT devolver hashes de contraseña.

#### Scenario: Creación válida
- **WHEN** un administrador envía un correo no registrado y una contraseña válida
- **THEN** el sistema crea una cuenta activa y devuelve únicamente sus datos públicos

#### Scenario: Correo duplicado o entrada inválida
- **WHEN** el correo ya está registrado o los datos no cumplen el contrato
- **THEN** el sistema rechaza la creación sin modificar otras cuentas

### Requirement: Consulta de administradores
Una cuenta autenticada y activa SHALL poder consultar la lista de cuentas
administrativas y el detalle de una cuenta sin recibir contraseñas, hashes,
tokens ni secretos.

#### Scenario: Listado protegido
- **WHEN** un administrador autenticado consulta las cuentas
- **THEN** obtiene identificador, correo, estado, creador y fechas de cada cuenta

#### Scenario: Consulta sin autenticación
- **WHEN** una solicitud sin sesión administrativa válida consulta cuentas
- **THEN** la API responde `401 Unauthorized`

### Requirement: Actualización de administradores
Una cuenta autenticada y activa SHALL poder actualizar el correo, estado activo o
contraseña de una cuenta mediante una operación transaccional. El correo MUST
permanecer normalizado y único.

#### Scenario: Actualización de datos
- **WHEN** un administrador actualiza datos válidos de una cuenta existente
- **THEN** el sistema conserva los cambios y actualiza su fecha de modificación

#### Scenario: Reemplazo de contraseña
- **WHEN** un administrador reemplaza la contraseña de una cuenta
- **THEN** el sistema guarda un hash nuevo y revoca todas las sesiones de esa cuenta

### Requirement: Protección de continuidad administrativa
El sistema MUST impedir que una actualización deje a BIDACHAT sin cuentas activas.
La validación y el cambio de estado SHALL ocurrir dentro de una transacción que
evite desactivaciones concurrentes incompatibles.

#### Scenario: Desactivación de una cuenta entre varias activas
- **WHEN** existen al menos dos cuentas activas y se desactiva una de ellas
- **THEN** el sistema desactiva la cuenta y revoca todas sus sesiones

#### Scenario: Desactivación de la última cuenta activa
- **WHEN** se intenta desactivar la única cuenta activa restante
- **THEN** el sistema rechaza la operación y conserva la cuenta activa

### Requirement: Igualdad de permisos administrativos
Todas las cuentas activas SHALL tener el mismo acceso a las funciones
administrativas existentes. Este cambio MUST NOT introducir una jerarquía de
roles ni alterar el acceso público controlado del widget.

#### Scenario: Nueva cuenta activa
- **WHEN** una cuenta creada inicia una sesión válida
- **THEN** puede utilizar las mismas funciones administrativas protegidas que las cuentas existentes

#### Scenario: Consulta pública del widget
- **WHEN** un visitante usa un widget desde un origen autorizado
- **THEN** el flujo público continúa usando sus controles de origen, identidad opcional y límites sin requerir JWT administrativo

