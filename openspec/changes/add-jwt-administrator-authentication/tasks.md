## 1. Requisitos y configuración

- [ ] 1.1 Incorporar en `SRS.md` los requisitos aprobados, casos de uso y criterios de aceptación para múltiples administradores, JWT, renovación y revocación.
- [ ] 1.2 Añadir PyJWT y las variables de secreto y duración al backend, `.env.example`, Docker Compose y validaciones de configuración.
- [ ] 1.3 Añadir pruebas unitarias de emisión y validación de claims, firma, audiencia, tipo y expiración JWT.

## 2. Esquema y persistencia

- [ ] 2.1 Crear la migración PostgreSQL ascendente y descendente para `users.created_by` y el modelo rotatorio de `auth_sessions`, invalidando las sesiones anteriores sin eliminar usuarios.
- [ ] 2.2 Actualizar los modelos SQLAlchemy y sus restricciones, índices y relaciones de autoría y familias de sesión.
- [ ] 2.3 Ampliar las pruebas de migración e integración para comprobar claves, índices, rollback y conservación de usuarios con PostgreSQL + pgvector.

## 3. Sesiones JWT del backend

- [ ] 3.1 Implementar generación de refresh tokens, cookies seguras y JWT de acceso corto sin registrar secretos.
- [ ] 3.2 Refactorizar `AuthenticationService` para login, rotación transaccional, detección de reutilización, revocación por familia y revocación total por usuario.
- [ ] 3.3 Actualizar la dependencia administrativa para validar JWT y comprobar usuario y familia activos en PostgreSQL.
- [ ] 3.4 Añadir `/auth/refresh` y adaptar login y logout al nuevo contrato y a la comprobación de mismo origen.
- [ ] 3.5 Actualizar pruebas unitarias y de API para expiración, renovación, rotación, reutilización, cookies y revocación inmediata.

## 4. Gestión de administradores

- [ ] 4.1 Crear esquemas y un servicio de usuarios para listar, consultar, crear y actualizar cuentas sin exponer hashes ni tokens.
- [ ] 4.2 Implementar protección transaccional de la última cuenta activa y revocación total al desactivar o reemplazar contraseña.
- [ ] 4.3 Añadir rutas REST protegidas `/api/v1/users` y `/api/v1/users/{user_id}` con manejo controlado de conflictos.
- [ ] 4.4 Ajustar el bootstrap para aprovisionar credenciales de entorno únicamente cuando la tabla `users` esté vacía.
- [ ] 4.5 Añadir pruebas de servicio y API para múltiples administradores, correo único, autoría, igualdad de permisos y continuidad administrativa.

## 5. Sesión y administración en el frontend

- [ ] 5.1 Eliminar tokens de `localStorage` y `sessionStorage` y restaurar la sesión mediante `/auth/refresh` al iniciar la aplicación.
- [ ] 5.2 Incorporar renovación única ante `401`, serialización de refresh y sincronización entre pestañas sin persistir credenciales.
- [ ] 5.3 Adaptar login, logout, cliente API, tipos y pruebas al contrato JWT y a cookies same-origin.
- [ ] 5.4 Crear la superficie administrativa en español para listar, crear, activar, desactivar y reemplazar contraseñas de cuentas.
- [ ] 5.5 Añadir pruebas de componentes y E2E para restauración, expiración, cierre, múltiples cuentas y protección de la última activa.

## 6. Verificación y documentación

- [ ] 6.1 Actualizar diseño de datos, rutas API, arquitectura, README y guía operativa de secretos y migración de sesiones.
- [ ] 6.2 Ejecutar Ruff, pytest unitario e integración con PostgreSQL + pgvector, ESLint, Prettier, Vitest, build de Next.js y E2E afectados.
- [ ] 6.3 Verificar manualmente en HTTPS las banderas de cookie, recarga, renovación, cierre, revocación y ausencia de tokens en almacenamiento web.
- [ ] 6.4 Registrar evidencia de aceptación trazable a los nuevos requisitos y confirmar que el widget público conserva su comportamiento.
