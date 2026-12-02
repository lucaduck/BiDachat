# Skeleton loading — 2026-11-10

Implementación del criterio autorizado UI-08: estados iniciales de chatbots,
resumen, métricas, documentos y configuración mediante SkeletonState/Skeleton.
Sin dependencias adicionales. Colores del tema, texto de estado accesible,
formas decorativas ocultas y animación desactivada con movimiento reducido.
Los spinners de acciones y el estado de conversación se conservan.

Verificación: lint correcto, 30 pruebas unitarias correctas y build de Next.js
correcto. Seis pruebas Playwright correctas: transición de carga a datos en
resumen/métricas, y carga/error/reintento vacío a 390 y 1440 px en ambos temas.
Se verificaron ausencia de desbordamiento y animación desactivada. Capturas
en docs/qa/frontend/test-results/skeleton-*/. No se hizo prueba manual con
lector de pantalla. Documentos/configuración se validaron por compilación;
los escenarios de navegador se concentraron en las tres vistas principales.

La aplicación conserva su navegación existente: cambiar filtros de métricas
remonta el panel y muestra la carga de la nueva consulta; no se implementó
una caché de resultados anteriores. No se reconstruyó el contenedor Docker
en esta tarea; es necesario actualizar la imagen frontend para verlo allí.
