# Documentación de BIDACHAT

Para arrancar el proyecto, empieza por el [README principal](../README.md). Los requisitos están en [SRS.md](../SRS.md) y las reglas de implementación en [AGENTS.md](../AGENTS.md).

## Entender el sistema

| Documento                                    | Contenido                                                    |
| -------------------------------------------- | ------------------------------------------------------------ |
| [architecture.md](architecture.md)           | Diagramas C4: contexto, contenedores y componentes           |
| [database-design.md](database-design.md)     | Tablas, relaciones, reglas y normalización                   |
| [api-routes.md](api-routes.md)               | Todas las rutas de `/api/v1`                                 |
| [authentication.md](authentication.md)       | Inicio de sesión con JWT y cuentas administrativas           |
| [conversations.md](conversations.md)         | Memoria, contexto de página, identidad y encuesta del widget |
| [project-structure.md](project-structure.md) | Qué hay en cada carpeta                                      |

## Configurar y operar

| Documento                                                    | Contenido                                               |
| ------------------------------------------------------------ | ------------------------------------------------------- |
| [ai-providers.md](ai-providers.md)                           | Ollama, LiteLLM, Gemini, Vertex AI, OpenAI y OpenRouter |
| [deployment/github-actions.md](deployment/github-actions.md) | CI y despliegue al VPS                                  |
| [deployment/reverse-proxy.md](deployment/reverse-proxy.md)   | Nginx, Apache y la IP real del visitante                |
| [deployment/backups.md](deployment/backups.md)               | Respaldo y restauración                                 |
| [../database/README.md](../database/README.md)               | Aplicar la migración del esquema                        |

## Recursos

- [diagrams/](diagrams/): fuentes `.mmd` y sus imágenes PNG ([cómo regenerarlas](diagrams/README.md)).
- [brand/](brand/): los tres logos originales que usa la aplicación.
- [examples/](examples/): ejemplo de firma de identidad para el widget.
- [qa/](qa/README.md): evidencias de pruebas fechadas.

## Regla para mantener la documentación

Cuando cambie el código, actualiza en el **mismo commit** el documento que lo explica. Si un texto y el código no coinciden, manda el código.
