# Tests for ProfileTable. Independent-oracle values are derived by hand in
# nodes/_fixtures.py's module docstring; see there for the arithmetic.
import json

from gen.messages_pb2 import ProfileTableInput
from nodes.profile_table import profile_table
from nodes._fixtures import CANONICAL_CSV, ax


def test_profile_table_combined_report_matches_hand_computed_values():
    result = profile_table(ax(), ProfileTableInput(csv=CANONICAL_CSV))
    assert result.error.code == ""
    assert result.num_rows == 8
    assert result.num_cols == 4
    assert list(result.columns) == ["id", "category", "score", "name"]

    report = json.loads(result.json)

    category = report["category"]
    assert category["inferred_type"] == "categorical"
    assert category["null_count"] == 0
    assert category["nunique"] == 2
    assert category["cardinality_ratio"] == 0.25
    assert category["is_constant"] is False
    assert category["is_high_cardinality"] is False

    score = report["score"]
    assert score["inferred_type"] == "integer"
    assert score["null_count"] == 1
    assert score["null_pct"] == 0.125
    assert score["nunique"] == 6
    assert abs(score["cardinality_ratio"] - 6 / 7) < 1e-9
    assert score["min"] == 10.0
    assert score["max"] == 1000.0
    assert abs(score["mean"] - 1170 / 7) < 1e-9
    assert score["q1"] == 20.0
    assert score["median"] == 30.0
    assert score["q3"] == 45.0
    assert score["outlier_count"] == 1
    assert score["outlier_method"] == "iqr"
    assert score["outlier_bounds"]["lower"] == -17.5
    assert score["outlier_bounds"]["upper"] == 82.5

    name = report["name"]
    assert name["nunique"] == 6
    assert name["cardinality_ratio"] == 0.75
    top = {tv["value"]: tv["count"] for tv in name["top_values"]}
    assert top["Alice"] == 2
    assert top["Bob"] == 2
    # Non-ASCII values must survive intact through parse -> profile -> JSON.
    assert top["José"] == 1
    assert top["François"] == 1
    assert top["北京"] == 1
    assert top["Müller"] == 1

    table_level = report["_table"]
    assert table_level["duplicate_row_count"] == 2  # rows 2 and 8 are an exact whole-row dup
    assert table_level["complete_row_count"] == 7  # every row except the null-score row


def test_profile_table_accepts_json_format():
    rows = [
        {"a": 1, "b": "x"},
        {"a": 2, "b": "y"},
        {"a": 3, "b": "y"},
    ]
    result = profile_table(ax(), ProfileTableInput(csv=json.dumps(rows), format="json"))
    assert result.error.code == ""
    assert result.num_rows == 3
    report = json.loads(result.json)
    assert report["a"]["inferred_type"] == "integer"
    assert report["b"]["nunique"] == 2


def test_profile_table_rejects_empty_input_with_structured_error():
    result = profile_table(ax(), ProfileTableInput(csv="", format="csv"))
    assert result.error.code == "INVALID_INPUT"
    assert result.json == ""


def test_profile_table_rejects_malformed_input_with_structured_error():
    # Invalid JSON syntax is malformed input, not a crash.
    result = profile_table(ax(), ProfileTableInput(csv="{not valid json", format="json"))
    assert result.error.code != ""
    assert result.json == ""
