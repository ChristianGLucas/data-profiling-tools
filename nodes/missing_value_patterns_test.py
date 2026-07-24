import json

from gen.messages_pb2 import MissingValuePatternsInput
from nodes.missing_value_patterns import missing_value_patterns
from nodes._fixtures import CANONICAL_CSV, ax


def test_missing_value_patterns_on_canonical_table():
    # Only "score" has a null, at row index 6 -> 7 complete rows and one
    # pattern {"missing_columns": ["score"], "row_count": 1}.
    result = missing_value_patterns(ax(), MissingValuePatternsInput(csv=CANONICAL_CSV))
    assert result.error.code == ""
    assert result.num_rows == 8
    assert result.complete_row_count == 7
    payload = json.loads(result.json)
    assert payload["per_column"]["score"]["null_count"] == 1
    assert abs(payload["per_column"]["score"]["null_pct"] - 0.125) < 1e-9
    assert payload["per_column"]["id"]["null_count"] == 0
    patterns = {tuple(p["missing_columns"]): p["row_count"] for p in payload["patterns"]}
    assert patterns[()] == 7
    assert patterns[("score",)] == 1


def test_missing_value_patterns_co_occurring_nulls():
    csv = "a,b,c\n1,,3\n1,,3\n,,\n1,2,3\n"
    result = missing_value_patterns(ax(), MissingValuePatternsInput(csv=csv))
    assert result.error.code == ""
    assert result.complete_row_count == 1
    payload = json.loads(result.json)
    patterns = {tuple(p["missing_columns"]): p["row_count"] for p in payload["patterns"]}
    assert patterns[("b",)] == 2
    assert patterns[("a", "b", "c")] == 1
    assert patterns[()] == 1


def test_missing_value_patterns_rejects_empty_input_with_structured_error():
    result = missing_value_patterns(ax(), MissingValuePatternsInput(csv=""))
    assert result.error.code == "INVALID_INPUT"
