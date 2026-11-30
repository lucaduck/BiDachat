# Aceptación de la interfaz

**Fecha de la aceptación completa:** 5 y 6 de octubre de 2026 (cambio `professionalize-frontend-experience`). **Capturas actuales:** 11 de noviembre de 2026, después del cambio a JWT.

## Capturas

En [`screenshots/`](screenshots/) están las 8 pantallas del panel (resumen, chatbots, editor, conocimiento, documentos, vista previa, métricas y configuración) en tema claro y oscuro, a 1440 px (escritorio) y 320 px (móvil). También está el widget insertado en un sitio externo (`widget-external-site.png`).

Las pruebas de Playwright vuelven a generar capturas en `after/`, `login/`, `metrics/` y otras carpetas. Esas salidas no se versionan.

## Resultados

| Comprobación                                                                                             | Resultado                                | Evidencia                                                                                            |
| -------------------------------------------------------------------------------------------------------- | ---------------------------------------- | ---------------------------------------------------------------------------------------------------- |
| Recorridos del panel (L01–L18): secciones, enlaces profundos, historial, sesión vencida, 404, borradores | Aprobados                                | Pruebas en `frontend/e2e/`                                                                           |
| Diseño adaptable                                                                                         | Sin desbordamiento en 5 anchos × 2 temas | Capturas                                                                                             |
| Accesibilidad automática (Axe, WCAG 2.1 AA)                                                              | 33 auditorías sin infracciones           | Playwright                                                                                           |
| Flujo real: crear, procesar TXT, RAG, integrar en sitio externo, imagen                                  | Aprobado                                 | [live-results.json](live-results.json)                                                               |
| Fuente compartida entre chatbots                                                                         | Al quitarla de A se conserva en B        | [live-results.json](live-results.json)                                                               |
| Recursos (JS, fuentes, iconos)                                                                           | MIME y huellas correctos                 | [resource-results.json](resource-results.json)                                                       |
| Rendimiento                                                                                              | Dentro de la política definida           | [performance-policy.md](performance-policy.md), [performance-results.json](performance-results.json) |
| Unidades, lint, tipos y build                                                                            | Aprobados                                | [verification-results.json](verification-results.json)                                               |
| Captura nativa de pantalla                                                                               | Confirmada por el usuario                | [manual-results.json](manual-results.json)                                                           |
| Versión evaluada                                                                                         | Huellas de la compilación                | [release-manifest.json](release-manifest.json)                                                       |

## Pendiente

- Probar con un lector de pantalla real.
- Probar el zoom nativo del navegador al 200 % (el reflujo equivalente a 720 px sí se comprobó).
- Cancelar el selector nativo de captura en un navegador real.

Esta revisión no certifica WCAG ni la preparación para producción pública.
