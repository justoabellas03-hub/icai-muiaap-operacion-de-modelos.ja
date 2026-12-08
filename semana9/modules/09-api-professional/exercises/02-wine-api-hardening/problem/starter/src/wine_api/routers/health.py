from fastapi import APIRouter

from wine_api.dependencies import PredictorDep, RequestIdDep
from wine_api.errors import ModelUnavailableError
from wine_api.schemas import ErrorResponse, HealthResponse

SERVICE_NAME = "wine-quality-prediction"

# S9.3a: el tag se declara en el router, no en include_router().
router = APIRouter(tags=["health"])


@router.get(
    "/health",
    summary="Comprobar el estado del servicio",
    response_description="El servicio está en marcha y el modelo listo para predecir",
    responses={
        503: {
            "model": ErrorResponse,
            "description": "El modelo de predicción todavía no está cargado",
        },
    },
)
def read_health(predictor: PredictorDep, request_id: RequestIdDep) -> HealthResponse:
    """Indica si la API puede atender predicciones.

    Úsalo antes de enviar tráfico o desde un balanceador: un **200** significa
    que el servicio está en marcha y el modelo está cargado. Un **503** con
    `error.code = "model_unavailable"` significa que la API responde pero el
    modelo no está listo: reintenta más tarde.
    """
    # S9.2f: error de dominio; el manejador decide el status y el sobre.
    if not predictor.is_ready():
        raise ModelUnavailableError()
    # S9.1d: respuesta tipada en lugar de un dict.
    return HealthResponse(
        status="ok",
        service=SERVICE_NAME,
        model_status="ready",
        model_version=predictor.model_version,
        request_id=request_id,
    )
