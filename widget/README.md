# Widget

Cliente JavaScript embebible e independiente del framework del dashboard. Compílalo con `npm run build` dentro de `widget/`; el archivo resultante queda en `dist/bidachat-widget.js`.

```html
<script
  src="https://TU-DOMINIO/bidachat-widget.js"
  data-chatbot-id="UUID-DEL-CHATBOT"
  data-context-selector="main"
></script>
```

Este código se pega una sola vez (RF-51). Al cargar, el widget pide a
`GET /api/v1/chatbots/{chatbot_id}/widget-settings` el nombre, color, icono y
saludo guardados en el panel, con la misma validación de origen que las
consultas; un cambio de apariencia se ve al recargar el dashboard. Si la
petición falla, el widget usa la apariencia predeterminada y sigue funcionando.
Los navegadores no envían `Origin` en un `GET` al mismo origen, así que en una
página servida por el propio BIDACHAT conviene usar los atributos `data-*`.

El identificador es público y no es una credencial. El widget usa Shadow DOM
para aislar sus estilos, admite preguntas y una captura opcional PNG/JPEG/WebP
de hasta 4 MiB y consulta por HTTP `POST`
`/api/v1/chatbots/{chatbot_id}/queries`. El botón
**Adjuntar** selecciona una imagen local; **Capturar** solicita permiso del
navegador para capturar una pestaña, ventana o pantalla y prepara un fotograma
JPEG. El usuario puede revisar o quitar la imagen antes de enviarla. Una imagen
también puede pegarse en el campo de pregunta con `Ctrl+V`; se aplican las mismas
validaciones de formato y 4 MiB que al seleccionar un archivo. El pegado de texto
sin imagen conserva el comportamiento normal del campo. La captura requiere
un contexto seguro (HTTPS o localhost) y soporte de `getDisplayMedia`.
El frontend
Docker publica el script en `/bidachat-widget.js` y una prueba en
`/widget-example.html`. En una página externa, autoriza su origen en el panel
(**Configuración → Orígenes externos autorizados → Agregar origen**) y usa la URL
pública HTTPS del frontend en `src`.
El script no contiene claves ni accede a la base de datos o al proveedor LLM.

La lista autorizada suma dos fuentes (RF-50, RS-10):

- **Fijos:** `WIDGET_ALLOWED_ORIGINS` en el `.env` del backend. Debe incluir el
  origen del panel para usar la vista previa. El panel los muestra, pero no los
  puede quitar; cambiarlos exige recrear el backend con
  `docker compose up -d --force-recreate --no-deps backend`.
- **Gestionados:** los que un administrador agrega o quita en el panel. Se aplican
  al instante, sin reiniciar ni recompilar, y se guardan en `widget_origins`.

Sin ningún origen autorizado se bloquean todas las consultas públicas. El backend exige un único
encabezado `Origin` con coincidencia exacta; rechaza su ausencia, `null`, rutas,
subdominios no registrados y valores múltiples antes de consultar datos o IA.
Los orígenes se normalizan (dominio, puerto predeterminado y barra final), pero
no se admiten comodines ni rutas. En producción el panel solo acepta orígenes
HTTPS, salvo `localhost`; no copies los valores localhost del ejemplo de desarrollo.
CORS y la validación usan la misma lista. Los clientes de API fuera del
navegador también deben enviar un origen permitido, pero pueden falsificarlo:
esta lista no reemplaza autenticación, identidad firmada ni límites de consumo.

El código generado incluye `data-context-selector="main"`. Al enviar cada
pregunta, el widget extrae hasta 6000 caracteres de texto visible del primer
elemento que coincida con ese selector y los envía como `page_context` a la
API REST. Para otra estructura, cambia el selector por ejemplo a
`data-context-selector="#dashboard"`; para desactivar el envío, elimina el
atributo. No rastrea URLs ni lee HTML, campos de formulario, contenido editable,
botones, elementos ocultos o subárboles con `data-bidachat-ignore`. Es contexto
de la consulta actual, independiente de las fuentes RAG almacenadas. El sitio
anfitrión debe mantener fuera de esa región cualquier dato que no deba enviarse
al chatbot o al proveedor de IA configurado.

Las respuestas del asistente se presentan con párrafos, listas, énfasis y bloques
de código cuando el modelo los devuelve. El widget construye estos elementos
como nodos de texto seguros; no interpreta HTML recibido del modelo.

La respuesta aparece mientras se genera: el widget pide `text/event-stream` y
muestra cada fragmento al llegar (RF-46). Si el servidor responde con JSON, la
muestra completa al final. Si la conexión falla a mitad, conserva el texto
recibido, marca «Respuesta incompleta» y devuelve la pregunta al campo. Al
terminar, lista bajo la respuesta las **Fuentes** que el modelo citó con `[n]`,
agrupadas por documento y página, por ejemplo «[1, 2] ventas.pdf, p. 3» (RF-47).
Solo se muestran citas que corresponden a fragmentos realmente recuperados. El
formato de los eventos está en [Rutas de la API](../docs/api-routes.md).

Los atributos `data-title`, `data-primary-color` (color hexadecimal), `data-icon`
y `data-welcome-message` siguen siendo opcionales y tienen prioridad sobre la API;
si están los cuatro, el widget no la consulta. Así siguen funcionando los scripts
copiados antes de RF-51 y la vista de apariencia del editor. Los iconos admitidos
son `bot`, `chat`, `chart`, `book`, `sparkles` y `headset`.

## Memoria e identidad del sitio

El widget ofrece **Nueva conversación** y reinicia por inactividad; el valor inicial es 30 minutos y se ajusta con `data-idle-minutes` (1–1440). La integración opcional con sitios que autentican visitantes se configura con `data-identity-endpoint`. Consulte la [guía de memoria e identidad](../docs/conversations.md) antes de activar esta opción.

Después de una respuesta completada, **Finalizar conversación** registra una oferta y abre un cuestionario voluntario. La puntuación de satisfacción (1–5) es obligatoria solo si se envía; resolución, claridad y comentario son opcionales. **Omitir** inicia una nueva conversación sin valoración. Un error de red mantiene los datos seleccionados para reintentar. **Cerrar asistente** oculta el panel y mantiene el formulario. La vista de apariencia del editor no envía encuestas. El flujo usa las rutas REST `survey-offers` y `survey-responses` con el mismo origen e identidad de la conversación; consulta la [guía de satisfacción](../docs/conversations.md#encuesta-de-satisfacción).
