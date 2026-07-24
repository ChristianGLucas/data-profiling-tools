import json

from gen.messages_pb2 import InferSchemaInput
from nodes.infer_schema import infer_schema
from nodes._fixtures import CANONICAL_CSV, ax


def test_infer_schema_on_canonical_table():
    result = infer_schema(ax(), InferSchemaInput(csv=CANONICAL_CSV))
    assert result.error.code == ""
    schema = json.loads(result.json)

    assert schema["id"]["inferred_type"] == "integer"
    assert schema["id"]["nullable"] is False

    assert schema["score"]["inferred_type"] == "integer"
    assert schema["score"]["nullable"] is True
    assert schema["score"]["suggested_constraints"]["min"] == 10.0
    assert schema["score"]["suggested_constraints"]["max"] == 1000.0

    assert schema["category"]["inferred_type"] == "categorical"
    assert schema["category"]["nullable"] is False
    assert set(schema["category"]["suggested_constraints"]["allowed_values"]) == {"A", "B"}


def test_infer_schema_detects_boolean_and_datetime_from_strings():
    csv = (
        "flag,event_date\n"
        "true,2024-01-01\n"
        "false,2024-02-15\n"
        "true,2024-03-20\n"
    )
    result = infer_schema(ax(), InferSchemaInput(csv=csv))
    assert result.error.code == ""
    schema = json.loads(result.json)
    assert schema["flag"]["inferred_type"] == "boolean"
    assert schema["event_date"]["inferred_type"] == "datetime"
    assert schema["event_date"]["suggested_constraints"]["min"].startswith("2024-01-01")
    assert schema["event_date"]["suggested_constraints"]["max"].startswith("2024-03-20")


def test_infer_schema_respects_categorical_max_unique():
    # 3 distinct string values; with categorical_max_unique=1 none qualify as
    # categorical (falls back to "string"); with the default (20) they do.
    csv = "color\nred\ngreen\nblue\n"
    strict = infer_schema(ax(), InferSchemaInput(csv=csv, categorical_max_unique=1))
    loose = infer_schema(ax(), InferSchemaInput(csv=csv))
    assert json.loads(strict.json)["color"]["inferred_type"] == "string"
    assert json.loads(loose.json)["color"]["inferred_type"] == "categorical"


def test_infer_schema_rejects_empty_input_with_structured_error():
    result = infer_schema(ax(), InferSchemaInput(csv=""))
    assert result.error.code == "INVALID_INPUT"
    assert result.json == ""
