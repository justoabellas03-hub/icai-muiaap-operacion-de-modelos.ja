# Respuestas — Microejercicios de la clase 1 (S9)

Respuestas obtenidas ejecutando las demos de `examples/` desde
`semana9/modules/09-api-professional`.

## M1 — Serialización

`/v1/scores/leaky` devuelve:

```json
{"band": "acceptable", "confidence": 0.8312377, "raw_score": 6.137,
 "threshold_config": "/srv/models/thresholds.yaml"}
```

`/v1/scores/public` devuelve:

```json
{"band": "acceptable", "confidence": 0.83, "served_at": "2026-12-08T21:10:28.110448Z",
 "note": null, "is_reliable": true}
```

1. **Campos que aparecen en la primera y no en la segunda:** `raw_score` y
   `threshold_config`. Son datos internos del modelo; el segundo, además,
   revela una ruta del servidor. La `confidence` también cambia: en la primera
   sale con todos los decimales (`0.8312377`) y en la segunda redondeada
   (`0.83`).
2. **Por qué `/v1/scores/filtered` tampoco los devuelve:** porque declara
   `response_model=PublicScore`, y FastAPI valida el `dict` devuelto contra ese
   modelo y serializa solo los campos que declara, descartando `raw_score` y
   `threshold_config` aunque la función los incluya.
3. **¿Aparece `is_reliable` en el esquema `PublicScore` de `/docs`?** Sí. Es un
   `@computed_field`: se calcula a partir de `confidence` (`>= 0.8`), así que
   aparece en el esquema de respuesta como propiedad de solo lectura, aunque
   nadie lo envíe.

## M2 — Errores

| Petición | Status | `error.code` | `error.fields` |
| --- | ---: | --- | --- |
| `POST /v1/scores` `{"age": 30, "income": 1000}` | 200 | — (`{"score": 0.01}`) | — |
| `POST /v1/scores` `{"age": "treinta", "income": 1000}` | 422 | `validation_error` | `[{"field": "age", "message": "Input should be a valid integer, unable to parse string as an integer"}]` |
| `POST /v1/scores` `{"age": 30}` | 422 | `validation_error` | `[{"field": "income", "message": "Field required"}]` |
| `GET /v1/nada` | 404 | `not_found` | — |
| `GET /v1/boom` | 500 | `internal_error` | — |

Las cuatro respuestas de error tienen la clave `error` en la raíz y ninguna
contiene `TU_SECRETO`: el texto de la excepción de `/v1/boom` solo va al log.

2. **Sin `handle_validation`**, FastAPI devuelve su error por defecto, que no
   sigue nuestro sobre y además devuelve el valor enviado en `input`:

   ```json
   {"detail": [{"type": "int_parsing", "loc": ["body", "age"],
     "msg": "Input should be a valid integer, unable to parse string as an integer",
     "input": "treinta"}]}
   ```

   El status sigue siendo 422, pero el cliente tendría que entender dos formas
   de error distintas. Copiar `input` puede filtrar datos del usuario. Después
   de probarlo se restaura el decorador.

## M3 — OpenAPI

1. En `/openapi.json`, dentro de `paths["/v1/scores"]["post"]`:
   - `summary="Calcular el score de riesgo"` → campo `summary` de la operación.
   - El docstring de `create_score` → campo `description` (en Markdown).
   - `responses=` del router → `responses["422"]` y `responses["503"]`, ambos
     con `$ref` a `#/components/schemas/ErrorResponse`, junto al `200`
     generado a partir del tipo de retorno `ScoringResponse`.
2. El ejemplo `minor` (`{"age": 16, "income": 1}`) ejecutado con «Try it out»
   devuelve **422**, porque `age` debe estar entre 18 y 100.
3. Añadido el ejemplo `no_income` (`{"age": 42}`) en
   `examples/openapi_demo.py`. El desplegable muestra ahora `valid`, `minor` y
   `no_income`, y ejecutarlo devuelve 422. El test
   `test_openapi_documents_errors_and_examples`, que contaba los ejemplos, se
   ha adaptado para esperar los tres.

## M4 — Tests

1. El test que usa `dependency_overrides` es
   `test_dependency_override_simulates_unavailable_model`: sustituye
   `get_model` por un modelo con `ready = False` y comprueba el 503
   `model_unavailable` sin tocar el código de la API. El fixture
   `errors_client` limpia los overrides al terminar.
2. **Sin `raise_server_exceptions=False`**, `TestClient` vuelve a lanzar en el
   propio test la excepción que se produjo en el servidor. El test
   `test_unexpected_error_hides_secrets` deja de recibir la respuesta 500 y
   falla con `RuntimeError: password=TU_SECRETO in /etc/app.conf`. Con el flag
   a `False`, el test ve lo mismo que vería un cliente real: un 500 con el
   sobre `internal_error` y sin el secreto.
3. Test nuevo en `tests/test_examples.py`:

   ```python
   def test_zero_income_is_rejected(errors_client: TestClient) -> None:
       response = errors_client.post("/v1/scores", json={"age": 30, "income": 0})

       assert response.status_code == 422
       assert response.json()["error"]["fields"][0]["field"] == "income"
   ```

   Con él, `uv run pytest -q` da 10 tests en verde.
