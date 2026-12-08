from datetime import UTC, datetime
from typing import Annotated, Any

from fastapi import APIRouter, Body

from wine_api.dependencies import PredictorDep, RequestIdDep
from wine_api.schemas import (
    VALID_FEATURES_EXAMPLE,
    ErrorResponse,
    Prediction,
    PredictionRequest,
    PredictionResponse,
)

# S9.3a y S9.3c: prefijo, tag y errores comunes se declaran una vez en el
# router. Así el 422 se documenta con nuestro sobre y no con
# `HTTPValidationError`, que ya no es lo que devuelve la API.
router = APIRouter(
    prefix="/v1/predictions",
    tags=["predictions"],
    responses={
        400: {
            "model": ErrorResponse,
            "description": "El cuerpo de la petición no es un JSON válido",
        },
        422: {
            "model": ErrorResponse,
            "description": (
                "El JSON es válido, pero falta alguna feature o tiene un valor "
                "fuera del contrato; `error.fields` indica cuál"
            ),
        },
        503: {
            "model": ErrorResponse,
            "description": "El modelo de predicción todavía no está cargado",
        },
    },
)

# S9.3f: un ejemplo válido y tres inválidos en el desplegable de Swagger.
PREDICTION_EXAMPLES: dict[str, dict[str, Any]] = {
    "valid": {
        "summary": "Petición válida",
        "description": "Todas las features presentes y en rango. Devuelve 200.",
        "value": {"features": VALID_FEATURES_EXAMPLE},
    },
    "missing_feature": {
        "summary": "Inválida: falta una feature",
        "description": "Sin `alcohol`. Devuelve 422 con `features.alcohol`.",
        "value": {
            "features": {
                name: value
                for name, value in VALID_FEATURES_EXAMPLE.items()
                if name != "alcohol"
            }
        },
    },
    "wrong_type": {
        "summary": "Inválida: tipo incorrecto",
        "description": "`alcohol` es un texto en lugar de un número. Devuelve 422.",
        "value": {"features": {**VALID_FEATURES_EXAMPLE, "alcohol": "mucho"}},
    },
    "out_of_range": {
        "summary": "Inválida: valor fuera de rango",
        "description": "`ph` vale 9, por encima del máximo de 4.5. Devuelve 422.",
        "value": {"features": {**VALID_FEATURES_EXAMPLE, "ph": 9}},
    },
}

PredictionBody = Annotated[
    PredictionRequest, Body(openapi_examples=PREDICTION_EXAMPLES)
]


@router.post(
    "",
    summary="Predecir la calidad de un vino",
    response_description="Banda de calidad predicha, request_id y hora del servicio",
)
def create_prediction(
    payload: PredictionBody,
    predictor: PredictorDep,
    request_id: RequestIdDep,
) -> PredictionResponse:
    """Predice la banda de calidad de un vino tinto a partir de 11 variables.

    **Petición:** un objeto `features` con las once variables fisicoquímicas.
    Los rangos son inclusivos y están en el esquema `WineFeatures`; cualquier
    campo de más o de menos se rechaza.

    **Respuesta (200):**
    - `prediction.quality_band`: `needs_review`, `acceptable` o `excellent`.
    - `prediction.confidence`: entre 0 y 1, redondeada a **2 decimales**.
    - `prediction.model_version` y `prediction.preprocessing_version`: versiones
      usadas, para reproducir o auditar la predicción.
    - `request_id`: el mismo valor que la cabecera `X-Request-Id`.
    - `served_at`: momento de la predicción en UTC (ISO 8601, sufijo `Z`).

    **Errores:** 400 si el cuerpo no es JSON, 422 si alguna feature falta o no
    es válida (`error.fields` indica cuál) y 503 si el modelo no está listo.
    """
    output = predictor.predict(payload.features)
    # S9.1e: el contrato de salida filtra `raw_score` y redondea la confianza.
    return PredictionResponse(
        prediction=Prediction.model_validate(output),
        request_id=request_id,
        served_at=datetime.now(UTC),
    )
