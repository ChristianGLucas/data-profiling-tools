import json

from gen.messages_pb2 import DetectAnomaliesInput
from nodes.detect_anomalies import detect_anomalies
from nodes._fixtures import CANONICAL_CSV, ax


def test_detect_anomalies_iqr_default_flags_the_extreme_value():
    # Independent hand computation (nodes/_fixtures.py docstring): q1=20,
    # q3=45, IQR=25, bounds=[-17.5, 82.5] -> only the 1000 value (row index 5)
    # is outside.
    result = detect_anomalies(ax(), DetectAnomaliesInput(csv=CANONICAL_CSV, columns=["score"]))
    assert result.error.code == ""
    report = json.loads(result.json)
    score = report["score"]
    assert score["method"] == "iqr"
    assert score["bounds"]["lower"] == -17.5
    assert score["bounds"]["upper"] == 82.5
    assert score["outlier_count"] == 1
    assert score["row_indices"] == [5]


def test_detect_anomalies_defaults_to_every_numeric_column():
    result = detect_anomalies(ax(), DetectAnomaliesInput(csv=CANONICAL_CSV))
    assert result.error.code == ""
    report = json.loads(result.json)
    assert "score" in report
    assert "id" in report  # id is numeric too
    assert "category" not in report
    assert "name" not in report


def test_detect_anomalies_reports_non_numeric_column_as_a_per_column_error():
    result = detect_anomalies(ax(), DetectAnomaliesInput(csv=CANONICAL_CSV, columns=["name"]))
    assert result.error.code == ""  # the request as a whole still succeeds
    report = json.loads(result.json)
    assert "error" in report["name"]


def test_detect_anomalies_reports_unknown_column_as_a_per_column_error():
    result = detect_anomalies(ax(), DetectAnomaliesInput(csv=CANONICAL_CSV, columns=["nope"]))
    assert result.error.code == ""
    report = json.loads(result.json)
    assert "error" in report["nope"]


def test_detect_anomalies_rejects_bad_method():
    result = detect_anomalies(
        ax(), DetectAnomaliesInput(csv=CANONICAL_CSV, columns=["score"], method="banana")
    )
    assert result.error.code == "INVALID_ARGUMENT"


def test_detect_anomalies_rejects_empty_input_with_structured_error():
    result = detect_anomalies(ax(), DetectAnomaliesInput(csv=""))
    assert result.error.code == "INVALID_INPUT"
