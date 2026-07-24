import json

from gen.messages_pb2 import ColumnProfileInput
from nodes.column_profile import column_profile
from nodes._fixtures import CANONICAL_CSV, ax


def test_column_profile_numeric_column_matches_hand_computed_values():
    result = column_profile(ax(), ColumnProfileInput(csv=CANONICAL_CSV, column="score"))
    assert result.error.code == ""
    assert result.column == "score"
    assert result.inferred_type == "integer"
    assert result.count == 7
    assert result.null_count == 1
    assert abs(result.null_pct - 0.125) < 1e-9
    assert result.nunique == 6
    assert abs(result.cardinality_ratio - 6 / 7) < 1e-9
    assert result.min == 10.0
    assert result.max == 1000.0
    assert abs(result.mean - 1170 / 7) < 1e-9
    assert result.q1 == 20.0
    assert result.median == 30.0
    assert result.q3 == 45.0
    assert result.outlier_count == 1
    assert result.outlier_method == "iqr"


def test_column_profile_string_column_top_values_non_ascii():
    result = column_profile(ax(), ColumnProfileInput(csv=CANONICAL_CSV, column="name", top_n=10))
    assert result.error.code == ""
    assert result.nunique == 6
    top = {tv["value"]: tv["count"] for tv in json.loads(result.top_values_json)}
    assert top["Alice"] == 2
    assert top["Bob"] == 2
    assert top["José"] == 1
    assert top["北京"] == 1


def test_column_profile_zscore_method():
    # Independent oracle: statistics.mean/stdev (stdlib, not pandas) on the
    # same 7 non-null values give mean=167.142857..., stdev=367.501215...,
    # so |1000 - mean| / stdev = 2.2663 — inside the default threshold of 3.0
    # (the single extreme value inflates its own std, unlike IQR). At a
    # lowered threshold of 2.0 it is flagged.
    import statistics

    values = [10, 20, 30, 40, 50, 1000, 20]
    mean = statistics.mean(values)
    stdev = statistics.stdev(values)
    z_of_1000 = abs(1000 - mean) / stdev
    assert 2.0 < z_of_1000 < 3.0

    default = column_profile(
        ax(), ColumnProfileInput(csv=CANONICAL_CSV, column="score", outlier_method="zscore")
    )
    assert default.error.code == ""
    assert default.outlier_method == "zscore"
    assert default.outlier_count == 0

    sensitive = column_profile(
        ax(),
        ColumnProfileInput(csv=CANONICAL_CSV, column="score", outlier_method="zscore", threshold=2.0),
    )
    assert sensitive.outlier_count == 1


def test_column_profile_rejects_unknown_column_with_structured_error():
    result = column_profile(ax(), ColumnProfileInput(csv=CANONICAL_CSV, column="does_not_exist"))
    assert result.error.code == "UNKNOWN_COLUMN"


def test_column_profile_rejects_empty_input_with_structured_error():
    result = column_profile(ax(), ColumnProfileInput(csv="", column="x"))
    assert result.error.code == "INVALID_INPUT"
