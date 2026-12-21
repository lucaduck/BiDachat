# Diagramas

Cada diagrama tiene dos archivos: la fuente `.mmd` (Mermaid), que es la que se edita, y la imagen `.png`, que se genera a partir de ella.

| Diagrama                  | Muestra                                     |
| ------------------------- | ------------------------------------------- |
| `c4-context`              | Usuarios, BIDACHAT y sistemas externos      |
| `c4-containers`           | Servicios Docker y cómo se comunican        |
| `c4-backend-components`   | Servicios internos de FastAPI               |
| `rag-document-processing` | Cómo se procesa una fuente para el RAG      |
| `database-erd`            | Tablas y relaciones de la base de datos     |
| `pipeline-cicd`           | Integración y despliegue con GitHub Actions |
| `query-sequence`          | Recorrido de una consulta desde el widget   |
| `authentication-sequence` | Acceso, renovación y cierre de sesión       |

## Regenerar las imágenes

Después de editar un `.mmd`, desde esta carpeta:

```bash
npx -y @mermaid-js/mermaid-cli -i database-erd.mmd -o database-erd.png -b white -s 2 -w 1600
```

Si `npx` no encuentra un navegador, indica el Chrome instalado con `-p puppeteer.json`, donde ese archivo contiene `{"executablePath": "<ruta a chrome>"}`.
