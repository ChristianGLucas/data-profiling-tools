import json

import pandas as pd

from gen.messages_pb2 import ProfileTableInput, ProfileReport
from gen.axiom_context import AxiomContext

from nodes import _profkit as pk


def profile_table(ax: AxiomContext, input: ProfileTableInput) -> ProfileReport:
    """Compute a full one-pass per-column profiling report: dtype, inferred
    semantic type, null count/rate, distinct count and cardinality ratio, top
    values, and (for numeric columns) a quantile summary plus an outlier
    count. Also reports table-level duplicate-row and complete-row counts
    under a "_table" key. Returns a structured error, never a crash, on
    malformed or empty input.
    """
    out = ProfileReport()
    try:
        df = pk.parse(input.csv, input.format)
        top_n = input.top_n if input.top_n and input.top_n > 0 else 10
        outlier_method = input.outlier_method or "iqr"
        hc_threshold = (
            input.high_cardinality_threshold
            if 0 < input.high_cardinality_threshold <= 1
            else 0.9
        )
        cat_max_unique = 20

        report = {}
        for col in df.columns:
            s = df[col]
            inferred = pk.infer_column_type(s, cat_max_unique)
            count = int(s.count())
            null_count = int(s.isna().sum())
            total = count + null_count
            entry = {
                "dtype": str(s.dtype),
                "inferred_type": inferred,
                "count": count,
                "null_count": null_count,
                "null_pct": (null_count / total) if total > 0 else 0.0,
                "top_values": pk.top_values(s, top_n),
            }
            entry.update(pk.cardinality_stats(s, hc_threshold))
            if inferred in ("integer", "float"):
                numeric = pd.to_numeric(s, errors="coerce").dropna()
                entry.update(pk.numeric_summary(s))
                mask, bounds, method_used, _ = pk.detect_outliers(
                    numeric, outlier_method, 0.0
                )
                entry["outlier_count"] = int(mask.sum())
                entry["outlier_method"] = method_used
                entry["outlier_bounds"] = bounds
            report[str(col)] = entry

        dup = pk.duplicate_groups(df, [], 0)
        miss = pk.missing_patterns(df, 1)
        report["_table"] = {
            "duplicate_row_count": dup["duplicate_row_count"],
            "complete_row_count": miss["complete_row_count"],
        }

        out.num_rows = int(df.shape[0])
        out.num_cols = int(df.shape[1])
        for c in df.columns:
            out.columns.append(str(c))
        out.json = json.dumps(report, sort_keys=True)
    except pk.ProfileError as e:
        ax.log.info("ProfileTable rejected input", code=e.code)
        out.error.code, out.error.message = e.code, e.message
    except Exception as e:
        ax.log.error("ProfileTable failed", detail=str(e))
        out.error.code, out.error.message = "COMPUTE_ERROR", str(e)[:500]
    return out
