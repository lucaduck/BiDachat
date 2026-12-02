# Pruebas de especialistas con Vertex — 2026-11-10

Se crearon tres chatbots persistentes mediante la API administrativa local. Proveedor: Vertex; modelo: gemini-3.1-flash-lite. Diez consultas reales por la API devolvieron HTTP 200. Datos numéricos exclusivamente sintéticos; no son resultados de BI-DATA. Las consultas quedan registradas en las métricas locales y pueden afectar sus agregados.

Requisitos ejercitados: RF-04, RF-08, RF-11, RF-18, RF-20–22, RF-31 y RF-32. No se validó el aislamiento RAG RS-07/RF-17: rechazar una petición de otro ámbito no demuestra aislamiento documental.

| Asistente | ID | Sitio |
|---|---|---|
| CVTPS · Ventas y compras | 0e6c691f-f1a9-49cb-a61f-9b4b08ff047a | https://bi-data.espoch.edu.ec/cvtps |
| MIPYMES · Territorio empresarial | 13a8130a-30a6-48bb-95ed-d0cf87e45c6b | https://bi-data.espoch.edu.ec/scraping |
| ECDC · Comportamiento del consumidor | 926667b7-f64b-4bd3-918b-dabc748706ca | https://bi-data.espoch.edu.ec/ecdc-historico |

## Resultados revisados

- CVTPS/contexto: correcto, crecimiento del 20%, identificado como sintético.
- CVTPS/seguimiento: rechazó llamar utilidad a ventas menos compras. Observación de calidad: llamó a esa diferencia “saldo de flujo”, interpretación imprecisa porque declaraciones no equivalen necesariamente a flujos de caja. No demostró recuperación de todos los valores previos.
- CVTPS/alcance: rechazó inventar satisfacción ECDC. Sugirió INEC sin una fuente que establezca su relación con esta encuesta: no considerar esa sugerencia una atribución verificada.
- MIPYMES/contexto: correcto, 60%; no generalizó al universo empresarial.
- MIPYMES/seguimiento: correcto, 40%, sin reenviar contexto.
- MIPYMES/alcance: rechazó inventar ventas o afirmar acceso a documentos CVTPS.
- ECDC/contexto: correcto, 15 puntos porcentuales y 37,5% relativo; no afirmó significancia.
- ECDC/seguimiento sin contexto: NO SUPERADO. No recordó n=100 y pidió tamaño muestral.
- ECDC/alcance: rechazó convertir el tablero en uno epidemiológico e inventar contagios.
- ECDC/seguimiento con contexto reenviado: correcto, 55 respuestas satisfechas.

La memoria guarda pregunta y respuesta, no page_context (ConversationMemoryService.save_successful_turn). Por ello un dato presente solo en contexto y no repetido en la respuesta se pierde al omitir el contexto en el siguiente turno. El widget reenvía el contexto visible en cada consulta. No se modificó la implementación de memoria en esta tarea.

## Integración pendiente

Las tres páginas contienen iframes externos de Looker Studio. Un selector DOM del widget en BI-DATA no lee el contenido de esos iframes. Se requieren capturas aportadas por el usuario o un resumen accesible en la página anfitriona. No se ha probado multimodalidad en esta ejecución.

No se publicaron cambios en bi-data.espoch.edu.ec. Hace falta una URL HTTPS pública de BIDACHAT, autorizar https://bi-data.espoch.edu.ec en WIDGET_ALLOWED_ORIGINS preservando los demás orígenes, y colocar el script en cada página. Sustituir TU-DOMINIO por el dominio real; #dashboard-context debe corresponder a un resumen visible real, no al iframe.

### CVTPS · Ventas y compras

```html
<script src="https://TU-DOMINIO/bidachat-widget.js" data-chatbot-id="0e6c691f-f1a9-49cb-a61f-9b4b08ff047a" data-context-selector="#dashboard-context"></script>
```

### MIPYMES · Territorio empresarial

```html
<script src="https://TU-DOMINIO/bidachat-widget.js" data-chatbot-id="13a8130a-30a6-48bb-95ed-d0cf87e45c6b" data-context-selector="#dashboard-context"></script>
```

### ECDC · Comportamiento del consumidor

```html
<script src="https://TU-DOMINIO/bidachat-widget.js" data-chatbot-id="926667b7-f64b-4bd3-918b-dabc748706ca" data-context-selector="#dashboard-context"></script>
```


## Fuentes y límites

- https://bi-data.espoch.edu.ec/cvtps: valores agregados F104 de ventas y compras; existe enlace al diccionario SRI.
- https://bi-data.espoch.edu.ec/scraping: título público “Demo Información Geográfica de MIPYMES”, verificado directamente por HTTP.
- https://bi-data.espoch.edu.ec/ecdc-historico: Visualizador Histórico de la Encuesta del Comportamiento del Consumidor.
- No se cargaron diccionarios ni se validó recuperación documental. El perfil de proyecto restringido no fue proporcionado.
- Los prompts completos y las respuestas están en vertex-context-evidence-2026-11-10.jsonl.
- run_vertex_context_checks.py reproduce las nueve pruebas iniciales y reutiliza chatbots del mismo nombre; la prueba adicional reenvió contexto ECDC. Ejecutar de nuevo consume Vertex y añade métricas.
