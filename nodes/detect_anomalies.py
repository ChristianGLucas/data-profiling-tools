import json

import pandas as pd

from gen.messages_pb2 import DetectAnomaliesInput, AnomaliesReport
from gen.axiom_context import AxiomContext

from nodes import _profkit as pk


def detect_anomalies(ax: AxiomContext, input: DetectAnomaliesInput) -> AnomaliesReport:
    """Flags statistical outliers in one or more numeric columns using the
    IQR method (values outside [Q1 - k*IQR, Q3 + k*IQR], k defaulting to 1.5)
    or the z-score method (|value - mean| / std over a threshold defaulting
    to 3.0). Reports the bounds/threshold used, an outlier count, and the
    0-based row indices of the outliers, per column. A requested column that
    doesn't exist or isn't numeric is reported per-column as an error
    ("error" key) rather than failing the whole request; the request itself
    only fails on unparseable input or a bad method/threshold.
    """
    out = AnomaliesReport()
    try:
        df = pk.parse(input.csv, input.format)
        requested = list(input.columns)
        if requested:
            cols = requested
        else:
            cols = [c for c in df.columns if pk.is_numeric_col(df[c])]
            if not cols:
                raise pk.ProfileError(
                    "INVALID_ARGUMENT", "no numeric columns found to check for anomalies"
                )

        method = input.method or "iqr"
        report = {}
        for col in cols:
            if col not in set(map(str, df.columns)):
                report[str(col)] = {"error": f"column not found: {col}"}
                continue
            s = df[col]
            if not pk.is_numeric_col(s):
                report[str(col)] = {"error": "column is not numeric"}
                continue
            numeric = pd.to_numeric(s, errors="coerce").dropna()
            mask, bounds, method_used, threshold_used = pk.detect_outliers(
                numeric, method, input.threshold
            )
            outlier_positions = [int(i) for i in numeric.index[mask.to_numpy()]]
            report[str(col)] = {
                "method": method_used,
                "threshold": threshold_used,
                "bounds": bounds,
                "outlier_count": int(mask.sum()),
                "row_indices": outlier_positions[:1000],
            }

        out.num_rows = int(df.shape[0])
        out.json = json.dumps(report, sort_keys=True)
    except pk.ProfileError as e:
        ax.log.info("DetectAnomalies rejected input", code=e.code)
        out.error.code, out.error.message = e.code, e.message
    except Exception as e:
        ax.log.error("DetectAnomalies failed", detail=str(e))
        out.error.code, out.error.message = "COMPUTE_ERROR", str(e)[:500]
    return out
