import json

from gen.messages_pb2 import CardinalityReportInput, CardinalityStats
from gen.axiom_context import AxiomContext

from nodes import _profkit as pk


def cardinality_report(ax: AxiomContext, input: CardinalityReportInput) -> CardinalityStats:
    """A table-wide distinct-value report: for every column, the distinct
    count, the cardinality ratio, whether it looks like a likely
    identifier/free-text column (high-cardinality) or a constant column, and
    its top-N most frequent values. Returns a structured error, never a
    crash, on malformed or empty input.
    """
    out = CardinalityStats()
    try:
        df = pk.parse(input.csv, input.format)
        top_n = input.top_n if input.top_n and input.top_n > 0 else 10
        threshold = (
            input.high_cardinality_threshold
            if 0 < input.high_cardinality_threshold <= 1
            else 0.9
        )

        report = {}
        for col in df.columns:
            s = df[col]
            entry = pk.cardinality_stats(s, threshold)
            entry["top_values"] = pk.top_values(s, top_n)
            report[str(col)] = entry

        out.num_rows = int(df.shape[0])
        out.json = json.dumps(report, sort_keys=True)
    except pk.ProfileError as e:
        ax.log.info("CardinalityReport rejected input", code=e.code)
        out.error.code, out.error.message = e.code, e.message
    except Exception as e:
        ax.log.error("CardinalityReport failed", detail=str(e))
        out.error.code, out.error.message = "COMPUTE_ERROR", str(e)[:500]
    return out
