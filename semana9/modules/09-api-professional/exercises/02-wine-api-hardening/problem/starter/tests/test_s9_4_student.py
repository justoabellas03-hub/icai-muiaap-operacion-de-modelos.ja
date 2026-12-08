"""S9.4 — Tests que escribe el alumnado.

Cada test demuestra una parte del contrato que los tests de S9.1–S9.3 no
cubren: el 503 sin tocar el código de la API, los rangos del contrato y que
el OpenAPI versionado en Git coincide con el que genera la aplicación.
"""

import json
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from wine_api.dependencies import get_predictor
from wine_api.export_openapi import render_openapi
from wine_api.predictor import UnavailablePredictor

CONTRACT_PATH = Path(__file__).resolve().parents[1] / "contracts" / "openapi.json"


def test_prediction_returns_503_when_model_is_unavailable(
    client: TestClient, valid_payload: dict
) -> None:
    # S9.4a: el override sustituye la dependencia solo en este test; la API no
    # se modifica. El `finally` lo limpia aunque falle la petición.
    app = client.app
    app.dependency_overrides[get_predictor] = UnavailablePredictor
    try:
        response = client.post("/v1/predictions", json=valid_payload)
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 503
    body = response.json()
    assert body["error"]["code"] == "model_unavailable"
    assert "fields" not in body["error"]
    assert response.headers["X-Request-Id"] == body["request_id"]


@pytest.mark.parametrize(
    ("field", "value"),
    [
        pytest.param("alcohol", 4.99, id="alcohol-justo-por-debajo"),
        pytest.param("alcohol", 20.01, id="alcohol-justo-por-encima"),
        pytest.param("ph", 2.49, id="ph-justo-por-debajo"),
        pytest.param("density", 1.0101, id="density-justo-por-encima"),
        pytest.param("chlorides", -0.001, id="chlorides-negativo"),
        pytest.param("sulphates", None, id="sulphates-null"),
        pytest.param("residual_sugar", "1.9", id="residual-sugar-texto"),
        pytest.param("citric_acid", True, id="citric-acid-booleano"),
    ],
)
def test_out_of_contract_values_are_rejected(
    client: TestClient, valid_payload: dict, field: str, value: Any
) -> None:
    # S9.4b: un caso por fila; cada uno debe señalar exactamente su campo.
    valid_payload["features"][field] = value

    response = client.post("/v1/predictions", json=valid_payload)

    assert response.status_code == 422
    body = response.json()
    assert body["error"]["code"] == "validation_error"
    assert [error["field"] for error in body["error"]["fields"]] == [
        f"features.{field}"
    ]


@pytest.mark.parametrize("alcohol", [5, 20])
def test_range_limits_are_inclusive(
    client: TestClient, valid_payload: dict, alcohol: int
) -> None:
    # S9.4c: `ge` y `le` incluyen los extremos: 5 y 20 son válidos.
    valid_payload["features"]["alcohol"] = alcohol

    response = client.post("/v1/predictions", json=valid_payload)

    assert response.status_code == 200


def test_openapi_matches_versioned_contract() -> None:
    # S9.4d: snapshot del contrato. Si alguien cambia el esquema sin querer,
    # este test falla en la revisión. Para un cambio intencionado, regenera el
    # archivo con `uv run python -m wine_api.export_openapi` y versiónalo.
    assert CONTRACT_PATH.exists(), (
        "Falta contracts/openapi.json: genéralo con "
        "`uv run python -m wine_api.export_openapi`"
    )

    versioned = json.loads(CONTRACT_PATH.read_text(encoding="utf-8"))
    current = json.loads(render_openapi())

    assert current == versioned
