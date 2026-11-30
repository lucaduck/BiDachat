# Integración y despliegue con GitHub Actions

![Pipeline CI/CD](../diagrams/pipeline-cicd.png)

Si este texto y los workflows de `.github/workflows/` no coinciden, mandan los workflows.

## Ramas y workflows

| Rama         | Propósito                                                   |
| ------------ | ----------------------------------------------------------- |
| `develop`    | Integración de cambios mediante pull request                |
| `production` | Versión publicada; solo recibe PR aprobados desde `develop` |

| Workflow                          | Cuándo corre                             | Qué hace                                                                                                                     |
| --------------------------------- | ---------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------- |
| `ci.yml` (Continuous Integration) | En cada PR a `develop` o `production`    | Backend (migraciones, Ruff, pytest), frontend y widget (Prettier, ESLint, Vitest, build) y navegador (Playwright)            |
| `publish-production.yml`          | Al fusionar un PR `develop → production` | Comprueba la aprobación, publica las imágenes en GHCR con el SHA del commit y, si `DEPLOY_ENABLED=true`, despliega en el VPS |

## Configurar GitHub (una sola vez)

1. Proteger `develop` y `production`:
   - exigir PR con al menos una aprobación;
   - invalidar la aprobación si llegan commits nuevos;
   - exigir los checks `backend`, `frontend` y `browser`.
2. Crear el entorno `production` con estos secretos:

| Secreto                  | Valor                                           |
| ------------------------ | ----------------------------------------------- |
| `DEPLOY_HOST`            | DNS o IP del VPS                                |
| `DEPLOY_USER`            | Usuario limitado con acceso a Docker            |
| `DEPLOY_PATH`            | Carpeta del VPS que contiene el `.env`          |
| `DEPLOY_SSH_PRIVATE_KEY` | Clave SSH privada del usuario de despliegue     |
| `DEPLOY_KNOWN_HOSTS`     | Salida verificada de `ssh-keyscan` del servidor |

3. Crear la variable de repositorio `DEPLOY_ENABLED=true` (y, si quieres, `PRODUCTION_URL`). Sin esa variable, el flujo solo publica las imágenes.

## Preparar el VPS (una sola vez)

1. Instala Docker Engine y Docker Compose. Si usarás GPU, instala también NVIDIA Container Toolkit.
2. Crea el usuario de despliegue y la carpeta `DEPLOY_PATH`.
3. Copia `.env.example` como `.env` en esa carpeta y completa como mínimo:
   - Base de datos: `POSTGRES_DB`, `POSTGRES_USER` y `POSTGRES_PASSWORD` (aleatoria y fuerte).
   - Primera cuenta: `ADMIN_EMAIL` y `ADMIN_PASSWORD`.
   - Sesiones: `JWT_SECRET_KEY` (32 bytes o más).
   - Modelos: `OLLAMA_ACCELERATION` (`cpu` o `gpu`), `OLLAMA_MODEL` y el perfil `EMBEDDING_*`. Ver [Proveedores de IA](../ai-providers.md).
   - Widget: los orígenes autorizados.
   - Recursos: los diez límites `*_CPU_LIMIT` y `*_MEMORY_LIMIT` (Ollama, backend, frontend, Nginx y base de datos). Mide el VPS (`nproc`, `free -h`) antes de fijarlos; si falta alguno, el despliegue se detiene.
4. Si las imágenes de GHCR son privadas, ejecuta `docker login ghcr.io` con un token que tenga `read:packages`.
5. Configura HTTPS en el proxy del servidor hacia `http://127.0.0.1:3000`. Ver [Proxy inverso](reverse-proxy.md).

## Qué hace cada despliegue

`docker/deploy-production.sh` (con `IMAGE_TAG=<sha>`):

1. Elige el Compose según `OLLAMA_ACCELERATION` y si Vertex está activo.
2. Descarga los modelos de Ollama que falten.
3. Aplica [`001_bidachat_schema.sql`](../../database/migrations/001_bidachat_schema.sql) antes de reemplazar el backend. Si el esquema está a medias, se detiene.
4. Levanta los servicios y comprueba `/api/v1/health` a través de Nginx.

Solo Nginx publica un puerto (`127.0.0.1:${FRONTEND_PORT:-3000}`). El backend, PostgreSQL y Ollama quedan dentro de la red de Docker.

## Después de desplegar

- [ ] `https://<dominio>/api/v1/health` responde.
- [ ] El inicio de sesión funciona.
- [ ] Una consulta real desde el widget recibe respuesta.
- [ ] `docker stats` no muestra contenedores sin memoria (OOM).
- [ ] Hay un respaldo antes de cada actualización con cambios de esquema ([Respaldos](backups.md)).
