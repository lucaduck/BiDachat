# Base de datos

La [migración única de BIDACHAT](migrations/001_bidachat_schema.sql) contiene el esquema completo de PostgreSQL y pgvector. El mismo archivo crea una base nueva o completa una instalación anterior en una transacción. La [prueba de integridad](tests/verify_initial_schema.sql) verifica el esquema con registros temporales. El [diseño de datos](../docs/database-design.md) explica las entidades y sus relaciones.

## Ejecución local con Docker

Desde la raíz del repositorio:

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
# Completar POSTGRES_PASSWORD y revisar EMBEDDING_DIMENSIONS en .env
docker compose up -d database
docker compose ps
```

Con un volumen vacío, el [script de inicialización](../docker/postgres/init-database.sh) valida la dimensión de los embeddings y aplica la migración.

El ejemplo local usa `vector(768)` y configura Ollama con `embeddinggemma:300m` para los embeddings. El proveedor y modelo de embeddings se eligen en `.env` de forma independiente del modelo de respuesta. Cambiar la dimensión requiere una migración compatible; cambiar el modelo exige regenerar los embeddings.

Comprobación de integridad:

```powershell
Get-Content database/tests/verify_initial_schema.sql -Raw |
  docker compose exec -T database sh -c 'psql --set ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" --set embedding_dimensions="$EMBEDDING_DIMENSIONS"'
```

Para detener la base sin borrar datos:

```powershell
docker compose stop database
```

Para desmontar el esquema en una base desechable, el mismo SQL admite el parámetro explícito de psql `--set revert_bidachat_schema=true`. Esta operación elimina las tablas y sus datos. Para recuperar una instalación con datos se utiliza un respaldo verificado.

Esta configuración es local. Las credenciales permanecen en `.env`, excluido por Git; `.env.example` solo documenta variables. FastAPI es el único cliente de la base desde la aplicación; frontend y widget usan la API.

## Conexiones y persistencia

- Desde el equipo: `localhost:5433`, base `bidachat`, con las credenciales del `.env` local.
- Desde el backend en la misma red Compose: host `database`, puerto `5432`.
- Frontend y widget se conectan a la API, nunca a PostgreSQL.
- El volumen `bidachat_postgres_data` conserva los datos al detener o recrear el contenedor. `docker compose down` conserva el volumen; añadir `-v` lo eliminaría y no es una operación normal de apagado.
- Los scripts de inicialización solo se ejecutan en un volumen vacío. Editar el SQL no actualiza una base existente automáticamente.

## Migraciones posteriores

Antes de actualizar una instalación con datos, verifica un respaldo y prueba la actualización en una copia. Los cambios de esquema futuros se versionarán a partir de esta base.

En producción, `docker/deploy-production.sh` ejecuta el corredor después de iniciar PostgreSQL y antes de reemplazar el backend:

```bash
docker compose -f docker-compose.production.yml exec -T database sh -s \
  < docker/postgres/migrate-database.sh
```

Una base nueva registra una sola versión, `001_bidachat_schema`, en `schema_migrations`. En bases anteriores se conservan las entradas históricas. El SQL comprueba los objetos existentes y se detiene si detecta una actualización incompleta. Las instalaciones que todavía usen sesiones opacas requieren un nuevo inicio de sesión al pasar a JWT. Las sesiones JWT existentes se conservan al adoptar o repetir la migración.

En una base local existente, ejecuta una vez el mismo [script de actualización](../docker/postgres/migrate-database.sh) para aplicar la migración consolidada:

```powershell
Get-Content docker/postgres/migrate-database.sh -Raw |
  docker compose exec -T database sh -s
```

Después, ejecutar la comprobación de integridad y las pruebas del backend. No se usa `docker compose down -v` como mecanismo de migración: elimina datos.

## Respaldo y restauración

Para producción, utiliza el [procedimiento coordinado y su verificación aislada](../docs/deployment/backups.md). Los comandos de esta sección son una referencia manual de desarrollo y no sustituyen una restauración ensayada.

Los datos persistentes se dividen entre PostgreSQL (`postgres_data`) y los originales privados de documentos (`bidachat_document_storage`). Un respaldo recuperable debe incluir ambos, tomados mientras el backend está detenido para evitar escrituras durante la copia.

```powershell
docker compose stop backend
New-Item -ItemType Directory -Force backups | Out-Null
$backupName = "bidachat-$(Get-Date -Format yyyyMMdd-HHmmss)"
docker compose exec -T database sh -c 'pg_dump --format=custom --username "$POSTGRES_USER" --dbname "$POSTGRES_DB"' `
  > "backups/$backupName.postgres.dump"
docker run --rm -v bidachat_document_storage:/source:ro -v "${PWD}/backups:/backup" alpine `
  tar -C /source -czf "/backup/$backupName.documents.tar.gz" .
docker compose start backend
```

Los archivos de `backups/` están ignorados por Git. Guardarlos cifrados y con control de acceso fuera del repositorio, porque contienen preguntas, respuestas y documentos privados. Verificar el archivo de PostgreSQL sin modificar la base:

```powershell
Get-Content "backups/$backupName.postgres.dump" -AsByteStream |
  docker compose exec -T database sh -c 'pg_restore --list --username "$POSTGRES_USER"'
```

La restauración sobrescribe el contenido de los volúmenes. Requiere una ventana de mantenimiento, un respaldo actual y autorización explícita. Detener backend, restaurar PostgreSQL y después los originales en el volumen privado:

```powershell
docker compose stop backend
Get-Content "backups/$backupName.postgres.dump" -AsByteStream |
  docker compose exec -T database sh -c 'pg_restore --clean --if-exists --no-owner --username "$POSTGRES_USER" --dbname "$POSTGRES_DB"'
docker run --rm -e BACKUP_NAME=$backupName -v bidachat_document_storage:/target -v "${PWD}/backups:/backup:ro" alpine `
  sh -c 'rm -rf /target/* && tar -C /target -xzf "/backup/$BACKUP_NAME.documents.tar.gz"'
docker compose start backend
```

Tras restaurar, verificar `docker compose ps`, `GET /api/v1/health`, el conteo esperado de documentos y una consulta administrativa autenticada. Nunca restaurar solo PostgreSQL si se necesita reprocesar los originales asociados.
