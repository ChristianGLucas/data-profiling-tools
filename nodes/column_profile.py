import json

import pandas as pd

from gen.messages_pb2 import ColumnProfileInput, ColumnProfileReport
from gen.axiom_context import AxiomContext

from nodes import _profkit as pk


def column_profile(ax: AxiomContext, input: ColumnProfileInput) -> ColumnProfileReport:
    """A single column's deep statistical profile: dtype, inferred semantic
    type, null count/rate, distinct count and cardinality ratio, the top-N
    most frequent values, and — for a numeric column — the full quantile
    summary and an IQR- or z-score-based outlier count. Returns a structured
    error, never a crash, on malformed input or an unknown column.
    """
    out = ColumnProfileReport()
    try:
        df = pk.parse(input.csv, input.format)
        pk.require_column(df, input.column)
        s = df[input.column]
        top_n = input.top_n if input.top_n and input.top_n > 0 else 10
        cat_max_unique = 20

        inferred = pk.infer_column_type(s, cat_max_unique)
        count = int(s.count())
        null_count = int(s.isna().sum())
        total = count + null_count

        out.column = str(input.column)
        out.dtype = str(s.dtype)
        out.inferred_type = inferred
        out.count = count
        out.null_count = null_count
        out.null_pct = (null_count / total) if total > 0 else 0.0
        card = pk.cardinality_stats(s, 0.9)
        out.nunique = card["nunique"]
        out.cardinality_ratio = card["cardinality_ratio"]
        out.top_values_json = json.dumps(pk.top_values(s, top_n))

        if inferred in ("integer", "float"):
            numeric = pd.to_numeric(s, errors="coerce").dropna()
            summary = pk.numeric_summary(s)
            out.min = summary["min"] or 0.0
            out.max = summary["max"] or 0.0
            out.mean = summary["mean"] or 0.0
            out.std = summary["std"] or 0.0
            out.q1 = summary["q1"] or 0.0
            out.median = summary["median"] or 0.0
            out.q3 = summary["q3"] or 0.0
            mask, _, method_used, _ = pk.detect_outliers(
                numeric, input.outlier_method or "iqr", input.threshold
            )
            out.outlier_count = int(mask.sum())
            out.outlier_method = method_used
    except pk.ProfileError as e:
        ax.log.info("ColumnProfile rejected input", code=e.code)
        out.error.code, out.error.message = e.code, e.message
    except Exception as e:
        ax.log.error("ColumnProfile failed", detail=str(e))
        out.error.code, out.error.message = "COMPUTE_ERROR", str(e)[:500]
    return out
