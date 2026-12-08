# Nota de compatibilidad: Wine Quality API 1.1.0

Los cambios de S9 son compatibles con los clientes de S7: rutas, cuerpo de
entrada y sobre de error (`code`, `message`, `fields`, `request_id`) no cambian,
solo se hacen cumplir y se documentan. Lo único nuevo en la respuesta es
`served_at`, y añadir un campo no rompe a un cliente que ignora los que no
conoce; por eso la versión sube a `1.1.0` (menor). Deja de salir `raw_score`,
que nunca fue parte del contrato. Sí rompería a los clientes de S7 quitar o
renombrar un campo de `prediction`, cambiar un `error.code` o volver a
`{"detail": ...}`: eso iría en `2.0.0`, mejor en una ruta nueva
(`/v2/predictions`) manteniendo `/v1` mientras los clientes migran.
