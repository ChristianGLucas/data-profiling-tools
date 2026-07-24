import json

from gen.messages_pb2 import CorrelationMatrixInput
from nodes.correlation_matrix import correlation_matrix
from nodes._fixtures import ax


def test_correlation_matrix_pearson_perfect_linear_relationship():
    # y = 2x exactly -> Pearson correlation is exactly 1.0, a clean
    # hand-verifiable oracle independent of any library's internals.
    csv = "x,y\n1,2\n2,4\n3,6\n4,8\n"
    result = correlation_matrix(ax(), CorrelationMatrixInput(csv=csv, method="pearson"))
    assert result.error.code == ""
    assert list(result.columns) == ["x", "y"]
    report = json.loads(result.json)
    matrix = report["matrix"]
    assert matrix[0][0] == 1.0
    assert matrix[1][1] == 1.0
    assert abs(matrix[0][1] - 1.0) < 1e-9
    assert abs(matrix[1][0] - 1.0) < 1e-9


def test_correlation_matrix_cramers_v_perfect_association_is_one():
    # x determines y exactly (x=A -> y=P, x=B -> y=Q). By the closed-form
    # bias-corrected Cramer's V formula (Bergsma & Wicher 2013), a perfectly
    # deterministic 2x2 association gives V=1.0 regardless of n — hand
    # computation: n=4, chi2=4, phi2=1, phi2corr=1-1/3=2/3, kcorr=rcorr=5/3,
    # denom=2/3, V=sqrt((2/3)/(2/3))=1.0.
    csv = "x,y\nA,P\nA,P\nB,Q\nB,Q\n"
    result = correlation_matrix(ax(), CorrelationMatrixInput(csv=csv, method="cramers_v"))
    assert result.error.code == ""
    report = json.loads(result.json)
    assert abs(report["matrix"][0][1] - 1.0) < 1e-9


def test_correlation_matrix_cramers_v_independence_is_zero():
    # Every (x, y) combination appears exactly once -> observed == expected
    # in the contingency table -> chi2=0 -> V=0.0 exactly.
    csv = "x,y\nA,P\nA,Q\nB,P\nB,Q\n"
    result = correlation_matrix(ax(), CorrelationMatrixInput(csv=csv, method="cramers_v"))
    assert result.error.code == ""
    report = json.loads(result.json)
    assert abs(report["matrix"][0][1] - 0.0) < 1e-9


def test_correlation_matrix_auto_skips_mixed_type_pairs():
    csv = "num,cat\n1,A\n2,B\n3,A\n4,B\n"
    result = correlation_matrix(ax(), CorrelationMatrixInput(csv=csv, method="auto"))
    assert result.error.code == ""
    report = json.loads(result.json)
    assert report["matrix"][0][1] is None
    assert len(report["skipped_pairs"]) == 1
    assert {report["skipped_pairs"][0]["a"], report["skipped_pairs"][0]["b"]} == {"num", "cat"}


def test_correlation_matrix_rejects_too_few_applicable_columns():
    csv = "onlynum\n1\n2\n3\n"
    result = correlation_matrix(ax(), CorrelationMatrixInput(csv=csv, method="pearson"))
    assert result.error.code == "INVALID_ARGUMENT"


def test_correlation_matrix_rejects_empty_input_with_structured_error():
    result = correlation_matrix(ax(), CorrelationMatrixInput(csv=""))
    assert result.error.code == "INVALID_INPUT"
