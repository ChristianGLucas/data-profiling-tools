import json

from gen.messages_pb2 import DetectDuplicatesInput, DuplicatesReport
from gen.axiom_context import AxiomContext

from nodes import _profkit as pk


def detect_duplicates(ax: AxiomContext, input: DetectDuplicatesInput) -> DuplicatesReport:
    """Reports on duplicate rows without removing them: total rows that
    belong to any duplicate group, the number of distinct duplicate groups
    (over an optional column subset, or the whole row), and up to
    max_examples example groups with their 0-based row indices and repeat
    counts. Returns a structured error, never a crash, on malformed input or
    an unknown subset column.
    """
    out = DuplicatesReport()
    try:
        df = pk.parse(input.csv, input.format)
        result = pk.duplicate_groups(df, list(input.subset), input.max_examples)

        out.num_rows = int(df.shape[0])
        out.duplicate_row_count = result["duplicate_row_count"]
        out.duplicate_group_count = result["duplicate_group_count"]
        out.json = json.dumps(result["groups"], sort_keys=True)
    except pk.ProfileError as e:
        ax.log.info("DetectDuplicates rejected input", code=e.code)
        out.error.code, out.error.message = e.code, e.message
    except Exception as e:
        ax.log.error("DetectDuplicates failed", detail=str(e))
        out.error.code, out.error.message = "COMPUTE_ERROR", str(e)[:500]
    return out
