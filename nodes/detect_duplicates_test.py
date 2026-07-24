import json

from gen.messages_pb2 import DetectDuplicatesInput
from nodes.detect_duplicates import detect_duplicates
from nodes._fixtures import CANONICAL_CSV, ax


def test_detect_duplicates_whole_row_default_subset():
    # Row index 1 (2,B,20,Bob) and row index 7 (2,B,20,Bob) are the only
    # exact whole-row duplicate — see nodes/_fixtures.py for the arithmetic.
    result = detect_duplicates(ax(), DetectDuplicatesInput(csv=CANONICAL_CSV))
    assert result.error.code == ""
    assert result.num_rows == 8
    assert result.duplicate_row_count == 2
    assert result.duplicate_group_count == 1
    groups = json.loads(result.json)
    assert len(groups) == 1
    assert sorted(groups[0]["row_indices"]) == [1, 7]
    assert groups[0]["count"] == 2


def test_detect_duplicates_by_subset_column():
    # On subset=["name"] alone: Alice at indices 0,6 and Bob at indices 1,7.
    result = detect_duplicates(
        ax(), DetectDuplicatesInput(csv=CANONICAL_CSV, subset=["name"])
    )
    assert result.error.code == ""
    assert result.duplicate_row_count == 4
    assert result.duplicate_group_count == 2
    groups = {tuple(sorted(g["row_indices"])): g["count"] for g in json.loads(result.json)}
    assert groups[(0, 6)] == 2
    assert groups[(1, 7)] == 2


def test_detect_duplicates_reports_zero_when_no_duplicates():
    csv = "a,b\n1,x\n2,y\n3,z\n"
    result = detect_duplicates(ax(), DetectDuplicatesInput(csv=csv))
    assert result.error.code == ""
    assert result.duplicate_row_count == 0
    assert result.duplicate_group_count == 0
    assert json.loads(result.json) == []


def test_detect_duplicates_rejects_unknown_subset_column():
    result = detect_duplicates(
        ax(), DetectDuplicatesInput(csv=CANONICAL_CSV, subset=["does_not_exist"])
    )
    assert result.error.code == "UNKNOWN_COLUMN"


def test_detect_duplicates_rejects_empty_input_with_structured_error():
    result = detect_duplicates(ax(), DetectDuplicatesInput(csv=""))
    assert result.error.code == "INVALID_INPUT"
