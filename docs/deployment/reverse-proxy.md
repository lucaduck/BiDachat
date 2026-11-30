# Proxy inverso (Nginx y Apache)

```text
Navegador o widget
      │ HTTPS
      ▼
Apache del servidor (TLS)  ──►  Nginx en Docker · 127.0.0.1:3000
                                   ├─ /api/v1/*  ──► FastAPI :8000
                                   └─ resto      ──► Next.js :3000
```

El panel, la vista previa, el script del widget y la API comparten un mismo origen. Las reglas están en [`docker/nginx/default.conf`](../../docker/nginx/default.conf).

- Solo Nginx publica un puerto, y solo en `127.0.0.1` (`FRONTEND_PORT`, 3000 por defecto). Si cambias el puerto, cambia también el destino en Apache.
- Nginx acepta cuerpos de hasta 25 MiB, para que el límite de 20 MiB de los documentos lo valide FastAPI. Espera hasta 660 s, más que el límite de Ollama.

## Configuración de Apache (HTTPS)

En el VirtualHost HTTPS del dominio:

```apache
ProxyRequests Off
ProxyPreserveHost On
ProxyAddHeaders Off
RequestHeader set X-Forwarded-For "expr=%{REMOTE_ADDR}"
RequestHeader set X-Forwarded-Proto "https"
ProxyPass /.well-known !
ProxyPass / http://127.0.0.1:3000/ timeout=660
ProxyPassReverse / http://127.0.0.1:3000/
```

`/.well-known` queda fuera del proxy para renovar certificados. `ProxyAddHeaders Off` y `RequestHeader set` impiden que un cliente falsifique su IP.

## IP real del visitante

El límite de consultas del widget (RS-08) cuenta por IP, así que la IP debe venir de un proxy de confianza:

1. **Nginx** confía solo en los proxies de `trusted-proxies.production.conf` (loopback y redes de Docker) y reenvía a FastAPI una única IP. En desarrollo, `trusted-proxies.development.conf` no confía en ninguno.
2. **Uvicorn** acepta cabeceras de proxy solo desde redes privadas (las de los contenedores).
3. **Con Cloudflare delante:** activa `mod_remoteip` en Apache con `CF-Connecting-IP` y solo las redes de Cloudflare. Si no, todos los visitantes compartirían el mismo contador.

**Prueba:** envía más de 10 consultas en un minuto cambiando `X-Forwarded-For`. La undécima debe recibir `429`.

## Comprobar

```bash
docker compose up -d --build
curl --fail http://127.0.0.1:3000/api/v1/health
curl --fail http://127.0.0.1:3000/
```

- `/`, `/preview`, `/bidachat-widget.js` y `/api/v1/health` responden a través de Nginx.
- Una petición administrativa sin token devuelve `401`.
- Un archivo mayor que el límite devuelve `413`.
- En desarrollo, la documentación de la API está en `http://127.0.0.1:3000/api/v1/docs`. En producción está desactivada.
