# Arquitectura

BIDACHAT es una aplicación web cliente-servidor con arquitectura orientada a servicios, desplegada con Docker Compose. Los diagramas siguen el modelo C4: contexto, contenedores y componentes. Una línea continua indica comunicación principal; una discontinua, una integración opcional según la configuración.

Cada diagrama tiene su fuente editable `.mmd` en [`diagrams/`](diagrams/). Para regenerarlos, consulta [diagrams/README.md](diagrams/README.md).

## 1. Contexto

![Contexto del sistema](diagrams/c4-context.png)

El **investigador** configura chatbots desde el panel. El **visitante** usa un dashboard BI-DATA que incluye el widget. BIDACHAT recupera conocimiento, genera respuestas con un proveedor de IA y registra métricas.

## 2. Contenedores

![Contenedores](diagrams/c4-containers.png)

- **Nginx** reparte el tráfico entre el panel (Next.js) y la API (FastAPI).
- **El panel y el widget** solo hablan con la API REST `/api/v1`. Nunca acceden a la base de datos ni a los proveedores de IA.
- **FastAPI** usa PostgreSQL + pgvector, un volumen privado para los archivos originales, Ollama (local) y, de forma opcional, LiteLLM como gateway hacia las APIs externas.
- **Sesión del panel:** el JWT se guarda solo en memoria y se renueva con una cookie `HttpOnly`. Detalles en [authentication.md](authentication.md).

## 3. Componentes del backend

![Componentes del backend](diagrams/c4-backend-components.png)

Las rutas validan la entrada y delegan en los servicios. La **orquestación conversacional** reúne la pregunta, la imagen opcional, el contexto de la página, la memoria y los fragmentos recuperados. El servicio **RAG** indexa las fuentes y limita la búsqueda al chatbot actual. Los **adaptadores de IA** aíslan a cada proveedor.

## 4. Procesamiento de documentos

![Procesamiento RAG](diagrams/rag-document-processing.png)

## Dónde está cada parte en el código

| Parte              | Código                                                                                              |
| ------------------ | --------------------------------------------------------------------------------------------------- |
| Servicios Docker   | [`docker-compose.yml`](../docker-compose.yml)                                                       |
| Enrutamiento Nginx | [`docker/nginx/default.conf`](../docker/nginx/default.conf)                                         |
| Rutas de la API    | [`backend/app/api/`](../backend/app/api/)                                                           |
| Lógica de negocio  | [`backend/app/services/`](../backend/app/services/)                                                 |
| Proveedores de IA  | [`backend/app/llm/`](../backend/app/llm/)                                                           |
| Datos              | [`backend/app/models/`](../backend/app/models/) y [`database/migrations/`](../database/migrations/) |
| Panel              | [`frontend/`](../frontend/)                                                                         |
| Widget             | [`widget/`](../widget/)                                                                             |
