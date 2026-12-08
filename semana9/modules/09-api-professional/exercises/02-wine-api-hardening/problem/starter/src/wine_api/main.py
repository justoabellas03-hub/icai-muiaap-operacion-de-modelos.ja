"""Punto de entrada de la API: `fastapi dev` usa `wine_api.main:app`."""

import os
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from wine_api.errors import install_error_handlers
from wine_api.predictor import Predictor, build_predictor
from wine_api.request_id import request_id_middleware
from wine_api.routers import health, predictions

# S9.3g: metadatos que lee quien consume la API en /docs. `served_at` es un
# campo nuevo y compatible: versión menor, 1.0.0 -> 1.1.0.
API_VERSION = "1.1.0"
API_SUMMARY = "Predice la banda de calidad de un vino tinto a partir de 11 variables."
API_DESCRIPTION = """
Wine Quality API: contrato público de S7, endurecido en S9.

**Trazabilidad.** Cada respuesta lleva un `request_id`, el mismo que la
cabecera `X-Request-Id`. Inclúyelo al reportar un problema.

**Errores.** Todos los errores comparten el mismo sobre:

```json
{
  "error": {"code": "validation_error", "message": "...", "fields": [...]},
  "request_id": "req_0123456789ab"
}
```

Programa contra `error.code`, que es estable, y no contra el texto de
`message`. `fields` solo aparece en errores de validación (422).
"""
OPENAPI_TAGS = [
    {
        "name": "health",
        "description": "Estado del servicio y del modelo cargado.",
    },
    {
        "name": "predictions",
        "description": "Predicción de la banda de calidad de un vino.",
    },
]


def create_app(predictor: Predictor | None = None) -> FastAPI:
    """Crea la aplicación; los tests inyectan su propio predictor."""

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
        app.state.predictor = predictor or build_predictor(
            os.environ.get("WINE_API_MODE", "ready")
        )
        yield

    app = FastAPI(
        title="Wine Quality API",
        version=API_VERSION,
        summary=API_SUMMARY,
        description=API_DESCRIPTION,
        openapi_tags=OPENAPI_TAGS,
        lifespan=lifespan,
    )
    app.middleware("http")(request_id_middleware)
    install_error_handlers(app)
    app.include_router(health.router)
    app.include_router(predictions.router)
    return app


app = create_app()
