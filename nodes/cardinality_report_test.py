import json

from gen.messages_pb2 import CardinalityReportInput
from nodes.cardinality_report import cardinality_report
from nodes._fixtures import CANONICAL_CSV, ax


def test_cardinality_report_on_canonical_table():
    result = cardinality_report(ax(), CardinalityReportInput(csv=CANONICAL_CSV))
    assert result.error.code == ""
    assert result.num_rows == 8
    report = json.loads(result.json)

    category = report["category"]
    assert category["nunique"] == 2
    assert category["cardinality_ratio"] == 0.25
    assert category["is_constant"] is False
    assert category["is_high_cardinality"] is False

    name = report["name"]
    assert name["nunique"] == 6
    assert name["cardinality_ratio"] == 0.75
    top = {tv["value"]: tv["count"] for tv in name["top_values"]}
    assert top["Alice"] == 2
    assert top["Bob"] == 2


def test_cardinality_report_flags_high_cardinality_and_constant_columns():
    csv = "id,constant\n1,x\n2,x\n3,x\n4,x\n5,x\n"
    result = cardinality_report(
        ax(), CardinalityReportInput(csv=csv, high_cardinality_threshold=0.5)
    )
    assert result.error.code == ""
    report = json.loads(result.json)
    assert report["id"]["is_high_cardinality"] is True  # 5/5 = 1.0 > 0.5
    assert report["constant"]["is_constant"] is True
    assert report["constant"]["nunique"] == 1


def test_cardinality_report_rejects_empty_input_with_structured_error():
    result = cardinality_report(ax(), CardinalityReportInput(csv=""))
    assert result.error.code == "INVALID_INPUT"
