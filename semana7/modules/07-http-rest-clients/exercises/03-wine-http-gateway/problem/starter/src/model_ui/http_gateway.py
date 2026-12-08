"""Cliente HTTP que adapta la API Wine al contrato de inferencia de la UI."""

from __future__ import annotations

from collections.abc import Mapping
from threading import local
from typing import Any

import requests
from pydantic import ValidationError

from model_ui.contracts import PredictionPayload
from model_ui.errors import (
    ArtifactUnavailableError,
    BackendInferenceError,
    InferenceTimeoutError,
    InputContractError,
)


class HttpInferenceGateway:
    """Implementa la frontera de inferencia mediante una llamada HTTP REST."""

    def __init__(
        self,
        base_url: str,
        *,
        timeout: float = 5.0,
        session: Any | None = None,
    ) -> None:
        normalized = base_url.strip().rstrip("/")
        if not normalized:
            raise ValueError("base_url no puede estar vacia")
        if timeout <= 0:
            raise ValueError("timeout debe ser positivo")

        self._prediction_url = f"{normalized}/v1/predictions"
        self._timeout = float(timeout)
        self._session = session if session is not None else requests.Session()
        self._request_context = local()
        self.last_request_id: str | None = None

    @property
    def last_request_id(self) -> str | None:
        """Devuelve el identificador de la ultima llamada en el contexto actual."""
        return getattr(self._request_context, "request_id", None)

    @last_request_id.setter
    def last_request_id(self, value: str | None) -> None:
        self._request_context.request_id = value

    def predict(self, values: Mapping[str, object]) -> PredictionPayload:
        """Envia la muestra por HTTP y devuelve el contrato interno de S6."""

        # Cada llamada empieza sin ID: si falla antes de recibir respuesta, no
        # debe quedar el ID de la petición anterior como pista de diagnóstico.
        self.last_request_id = None

        # S7.1: POST con el contrato acordado, Accept JSON y timeout explícito.
        # S7.2: los fallos de transporte se traducen a errores de dominio sin
        # copiar el texto de la excepción (puede incluir host, puerto o URL).
        # Timeout va primero: ConnectTimeout es a la vez Timeout y ConnectionError.
        try:
            response = self._session.post(
                self._prediction_url,
                json={"features": dict(values)},
                headers={"Accept": "application/json"},
                timeout=self._timeout,
            )
        except requests.Timeout as error:
            raise InferenceTimeoutError(
                "La API de predicción no respondió a tiempo."
            ) from error
        except requests.ConnectionError as error:
            raise ArtifactUnavailableError(
                "No se pudo conectar con la API de predicción."
            ) from error
        except requests.RequestException as error:
            raise BackendInferenceError(
                "La llamada a la API de predicción falló."
            ) from error

        # S7.3: el ID remoto de la cabecera se guarda antes de mirar el status,
        # para poder diagnosticar también las respuestas de error.
        self.last_request_id = self._header_request_id(response)

        # Los status de error se traducen sin leer el cuerpo: puede no ser JSON
        # y nunca debe llegar al usuario.
        status = response.status_code
        if status == 422:
            raise InputContractError(
                "La API rechazó la muestra: no cumple el contrato de entrada."
            )
        if status == 503:
            raise ArtifactUnavailableError(
                "El modelo de la API no está disponible en este momento."
            )
        if not 200 <= status < 300:
            raise BackendInferenceError(f"La API respondió con HTTP {status}.")

        body = self._read_object(response)
        self.last_request_id = self._request_id(response, body)

        # S7.4: un dict sin validar no cumple el contrato de salida.
        try:
            return PredictionPayload.model_validate(body["prediction"])
        except (KeyError, ValidationError) as error:
            raise BackendInferenceError(
                "La API devolvió una predicción con un formato incompatible."
            ) from error

    @staticmethod
    def _read_object(response: Any) -> dict[str, Any]:
        """Lee una respuesta JSON que debe representar un objeto."""

        try:
            body = response.json()
        except ValueError as error:
            raise BackendInferenceError("La API no devolvió un JSON válido.") from error
        if not isinstance(body, dict):
            raise BackendInferenceError("La API no devolvió un objeto JSON.")
        return body

    @staticmethod
    def _request_id(response: Any, body: dict[str, Any]) -> str | None:
        """Obtiene request_id del cuerpo y usa la cabecera como alternativa."""

        request_id = body.get("request_id")
        if isinstance(request_id, str) and request_id:
            return request_id
        return HttpInferenceGateway._header_request_id(response)

    @staticmethod
    def _header_request_id(response: Any) -> str | None:
        headers = getattr(response, "headers", {})
        return headers.get("X-Request-Id")
