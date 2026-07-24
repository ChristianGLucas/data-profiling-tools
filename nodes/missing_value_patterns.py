import json

from gen.messages_pb2 import MissingValuePatternsInput, MissingPatternsReport
from gen.axiom_context import AxiomContext

from nodes import _profkit as pk


def missing_value_patterns(ax: AxiomContext, input: MissingValuePatternsInput) -> MissingPatternsReport:
    """Analyzes how missing values are distributed and co-occur across
    columns: a per-column null count/rate, the count of fully-complete rows,
    and the most common missingness patterns (which combination of columns
    is null together, and how many rows share it). Returns a structured
    error, never a crash, on malformed or empty input.
    """
    out = MissingPatternsReport()
    try:
        df = pk.parse(input.csv, input.format)
        result = pk.missing_patterns(df, input.max_patterns)

        out.num_rows = result["num_rows"]
        out.complete_row_count = result["complete_row_count"]
        out.json = json.dumps(
            {"per_column": result["per_column"], "patterns": result["patterns"]},
            sort_keys=True,
        )
    except pk.ProfileError as e:
        ax.log.info("MissingValuePatterns rejected input", code=e.code)
        out.error.code, out.error.message = e.code, e.message
    except Exception as e:
        ax.log.error("MissingValuePatterns failed", detail=str(e))
        out.error.code, out.error.message = "COMPUTE_ERROR", str(e)[:500]
    return out
