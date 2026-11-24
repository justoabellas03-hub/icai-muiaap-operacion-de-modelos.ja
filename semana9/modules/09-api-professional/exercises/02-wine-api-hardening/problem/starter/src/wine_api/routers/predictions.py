from dataclasses import asdict

from fastapi import APIRouter

from wine_api.dependencies import PredictorDep, RequestIdDep
from wine_api.schemas import PredictionRequest, Prediction, PredictionResponse, ErrorResponse

# TODO S9.3a: mueve aquí `prefix="/v1/predictions"` y `tags=["predictions"]`.


# TODO S9.3c: declara a nivel de router `responses=` para 400, 422 y 503 con
# `{"model": ErrorResponse, "description": ...}`. Así el 422 deja de
# documentarse como `HTTPValidationError`, que ya no es lo que devolvemos.
router = APIRouter(prefix="/v1/predictions",
                   tags=["predictions"],
                  responses={
                    400: {
                        "model": ErrorResponse,
                        "description": "El cuerpo de la petición no es un JSON válido",
                    },
                    422: {
                        "model": ErrorResponse,
                        "description": "El JSON es válido, pero falta alguna feature o tiene un valor no válido",
                    },
                    503: {
                        "model": ErrorResponse,
                        "description": "El modelo de predicción todavía no está cargado",
                    },
                  },  
)

PREDICTION_EXAMPLES = {
    "valido": {
        "summary": "Petición válida",
        "description": "Todas las features presentes y con valores correctos. Devuelve 200.",
        "value": {"features": VALID_FEATURES_EXAMPLE},
    },
    "falta_feature": {
        "summary": "Inválida: falta una feature",
        "description": "Se ha quitado `alcohol`. Devuelve 422 con `fields` señalando `features.alcohol`.",
        "value": {
            "features": {
                name: value
                for name, value in VALID_FEATURES_EXAMPLE.items()
                if name != "alcohol"
            }
        },
    },
    "tipo_incorrecto": {
        "summary": "Inválida: valor con tipo incorrecto",
        "description": "`alcohol` es un texto en lugar de un número. Devuelve 422.",
        "value": {"features": {**VALID_FEATURES_EXAMPLE, "alcohol": "mucho"}},
    },
}

@router.post("",
            summary="Se realiza la predicción según los datos introducidos por el cliente",
            response_description="Se recibirá la categoría predicha por el modelo junto al id de la petición y la hora exacta en la que se realizó",
            )
def create_prediction(
    payload: PredictionRequest,
    predictor: PredictorDep,
    request_id: RequestIdDep,
)->PredictionResponse:
        """Predice la banda de calidad de un vino a partir de sus características fisicoquímicas.

    **Petición:** un objeto `features` con todas las características del vino.
    Consulta el esquema `PredictionRequest` para ver los nombres y rangos válidos.

    **Respuesta (200):**
    - `prediction.quality_band`: banda de calidad predicha.
    - `prediction.confidence`: confianza del modelo, entre 0 y 1, redondeada a **2 decimales**.
    - `prediction.model_version` y `prediction.preprocessing_version`: versiones usadas,
      útiles para reproducir o auditar una predicción.
    - `request_id`: identificador de la petición; inclúyelo si reportas un problema.

    **Errores:** 400 si el cuerpo no es JSON, 422 si alguna feature falta o no es válida
    (el campo `fields` indica cuál), 503 si el modelo aún no está listo (reintenta más tarde).
    """
    # TODO S9.3e: añade summary, response_description y un docstring útil para
    # quien consume la API (campos, rangos, decimales de confidence).
    # TODO S9.3f: ofrece en Swagger al menos tres ejemplos de cuerpo (uno válido
    # y dos inválidos). Investiga `Annotated[PredictionRequest, Body(...)]` con
    # `openapi_examples=`; usa VALID_FEATURES_EXAMPLE como base.
    output = Predictor.predict(payload.features)
    
    # TODO S9.1e: este dict expone `raw_score` y la confianza sin redondear.
    # Declara `-> PredictionResponse` y construye el modelo; para pasar de la
    # dataclass ModelOutput a Prediction investiga `from_attributes=True`.
    return PredictionResponse(
        prediction=Prediction.model_validate(output),
        request_id=request_id,
    )


