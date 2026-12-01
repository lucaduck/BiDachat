# Evidencia JWT y cuentas administrativas — 11 de noviembre de 2026

> Desde el 30 de noviembre de 2026, la instalación y actualización usan únicamente [001_bidachat_schema.sql](../../database/migrations/001_bidachat_schema.sql). Las numeraciones anteriores en esta evidencia identifican las ejecuciones realizadas en sus fechas originales.

## Alcance

Esta ejecución valida RF-01 a RF-03, RF-40 a RF-45, RS-01, RS-02 y RS-11 a
RS-14 sobre el entorno local PostgreSQL + pgvector. No demuestra todavía las
banderas observadas a través del proxy HTTPS del VPS.

## Resultados automatizados

- Ruff: sin errores en `backend/app` y `backend/tests`.
- Pytest completo sin proveedores externos: 148 pruebas aprobadas y 4 pruebas
  externas excluidas. Incluye PostgreSQL real, login JWT, expiración, claims,
  rotación, reutilización, revocación, múltiples cuentas y widget público.
- Vitest: 28 pruebas aprobadas.
- Next.js: build de producción y comprobación TypeScript aprobados.
- Playwright afectado: restauración sin almacenamiento web, login, navegación,
  administración de cuentas y widget. La ejecución conjunta aprobó 27 casos y
  detectó una interferencia de foco del toolbar de desarrollo en un caso legado;
  el caso se volvió determinista enfocando el documento antes de probar Tab y se
  ejecutó nuevamente.

## Migración

`008_jwt_administrator_auth` se aplicó sobre la base local. Eliminó 60 sesiones
opacas y conservó los usuarios. Se ejecutaron el `down` y el `up` y se compararon
conteo y digest de identificadores antes y después: `users_preserved=true`. El
rollback no recupera sesiones, por diseño.

## Trazabilidad

| Criterio | Evidencia |
| --- | --- |
| CA-UC01-01/02 | Login válido e inválido en servicio y API |
| CA-UC01-03 | Dependencia Bearer valida firma, claims, cuenta y familia |
| CA-UC01-04 | Logout revoca familia y el JWT deja de autorizar |
| CA-UC01-05 | Playwright recarga el panel mediante `/auth/refresh` y comprueba almacenamiento vacío |
| CA-UC01-06 | Reutilización del refresh anterior revoca toda la familia en PostgreSQL |
| CA-UC01-07 | Cuenta inactiva y familias revocadas dejan de autorizar inmediatamente |
| CA-UC09-01/02 | API crea, lista y actualiza sin devolver contraseña ni hash; duplicados responden conflicto |
| CA-UC09-03/04 | Servicio revoca sesiones y bloquea la última cuenta activa en una transacción |
| Widget público | La suite completa conserva consultas públicas sin exigir JWT administrativo |

## Pendiente externo

En un dominio HTTPS real se debe inspeccionar la cookie en DevTools y confirmar
`HttpOnly`, `Secure`, `SameSite=Strict`, path `/api/v1/auth`, restauración tras
recarga y revocación después de logout. El entorno local HTTP permite comprobar
todas las banderas salvo el transporte efectivo `Secure` a través del proxy TLS.
