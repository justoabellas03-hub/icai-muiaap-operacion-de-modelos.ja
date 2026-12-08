# Evidencia S7.2 — De gateway local a cliente HTTP

Resultados obtenidos arrancando la API de `examples/wine-quality-api/server.py`
(como caja negra) y enviando las peticiones con el mismo código que usa la app:
`build_gateway()` + `PredictionController.submit()`.

## Comprobaciones

```bash
uv run pytest -q              # 34 passed
uv run ruff check .           # All checks passed!
uv run ruff format --check .  # 18 files already formatted
```

## Modo demo y modo HTTP

| Configuración | Gateway elegido | Texto en la app |
| --- | --- | --- |
| Sin `MODEL_API_URL` | `DemoGateway` | Modo de inferencia: demo local (sin MODEL_API_URL) |
| `MODEL_API_URL=http://127.0.0.1:8000` | `HttpInferenceGateway` | Modo de inferencia: API HTTP en http://127.0.0.1:8000 |

Una `MODEL_API_URL` en blanco cuenta como no configurada y la app conserva el
modo demo (o el bundle, si `MODEL_UI_BUNDLE` está definido).

## Petición válida y petición inválida con `request_id`

Respuesta HTTP de la API:

| Caso | Status | `X-Request-Id` | Cuerpo |
| --- | ---: | --- | --- |
| Muestra por defecto del formulario | 200 | `req_ee40d27694e7` | `prediction` con `quality_band: needs_review`, `confidence: 0.71`, `model_version: wine-quality-demo-v1`, y el mismo `request_id` |
| Misma muestra con `ph = 99` | 422 | `req_004492835e3e` | `error.code: validation_error`, `fields: [{"field": "features.ph", ...}]` |

Lo que ve la app en cada caso (salida de `PredictionController`):

| Caso | Fase | `request_id` local (UI) | `request_id` remoto (`last_request_id`) | Lo que se muestra |
| --- | --- | --- | --- | --- |
| Válida | `success` | `20afd07197` | `req_bad2c6899537` | `needs_review`, confianza 71 %, modelo `wine-quality-demo-v1` |
| `ph = 99` | `error` (`invalid_input`) | `857341078a` | `req_55123e880d4a` | «Revisa los datos» / «La muestra no cumple el contrato de entrada.» |

El controlador conserva su propio `request_id` para la pantalla y la
telemetría; el ID de la API queda en `gateway.last_request_id` solo para
diagnóstico (cruzarlo con los logs del servidor). En la app, los límites de
`st.number_input` impiden enviar `ph = 99`, por eso el 422 se ha provocado
llamando al gateway directamente.

## Traducción de fallos a errores de dominio

| Situación | Lo que hace `HttpInferenceGateway` | Error de dominio | Mensaje en la app |
| --- | --- | --- | --- |
| HTTP 422 | No lee el cuerpo; guarda `X-Request-Id` | `InputContractError` | «Revisa los datos» |
| HTTP 503 (`--mode unavailable`) | No lee el cuerpo; guarda `X-Request-Id` (`req_caf715d2a520`) | `ArtifactUnavailableError` | «Modelo no disponible» |
| Timeout (`--delay-seconds 6`, timeout de 5 s) | `requests.Timeout` | `InferenceTimeoutError` | «La respuesta está tardando» |
| Conexión rechazada (API apagada) | `requests.ConnectionError` | `ArtifactUnavailableError` | «Modelo no disponible» |
| Otro status (500, 302…) | No lee el cuerpo | `BackendInferenceError` | «No se pudo obtener una predicción» |
| 2xx con JSON inválido o `prediction` incompatible | Valida con `PredictionPayload` | `BackendInferenceError` | «No se pudo obtener una predicción» |

**Por qué así:**
- Los status de error se traducen **antes** de leer el cuerpo. Puede no ser
  JSON (por ejemplo, HTML de un proxy) y su contenido nunca debe llegar al
  usuario.
- Los mensajes de las excepciones son fijos. El texto original de `requests`
  (host, puerto, URL) queda solo en la causa encadenada (`from error`), no en
  la pantalla.
- `Timeout` se comprueba antes que `ConnectionError` porque `ConnectTimeout`
  hereda de los dos y es un problema de tiempo.
- Al empezar cada petición `last_request_id` vuelve a `None`, y es local a
  cada hilo: un fallo nunca muestra el ID de la petición anterior ni el de
  otra sesión de Streamlit.

Solo cambian el adaptador (`http_gateway.py`) y la configuración
(`build_gateway` en `app.py`): el controlador, la presentación y la sesión
siguen dependiendo del protocolo `InferenceGateway` y no saben que hay HTTP.

## Cómo reproducirlo

Terminal 1, desde `semana7/modules/07-http-rest-clients`:

```bash
uv run python examples/wine-quality-api/server.py
```

Terminal 2, desde el starter:

```bash
MODEL_API_URL=http://127.0.0.1:8000 uv run streamlit run app.py   # modo HTTP
uv run streamlit run app.py                                        # modo demo
```

Para el 503 y el timeout, arranca la API con `--mode unavailable` o con
`--delay-seconds 6`.
