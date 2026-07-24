import json

from gen.messages_pb2 import CorrelationMatrixInput, CorrelationMatrixReport
from gen.axiom_context import AxiomContext

from nodes import _profkit as pk


def correlation_matrix(ax: AxiomContext, input: CorrelationMatrixInput) -> CorrelationMatrixReport:
    """A pairwise association matrix across chosen (or all applicable)
    columns, for exploratory profiling: Pearson or Spearman correlation
    between numeric columns, or bias-corrected Cramer's V between
    categorical columns, with method="auto" picking per pair and listing any
    mixed-type pair it skips. Coefficients only — no significance testing;
    use stats-tools' correlation-test nodes for a p-value on one named pair.
    Returns a structured error, never a crash, on malformed input or too few
    applicable columns.
    """
    out = CorrelationMatrixReport()
    try:
        df = pk.parse(input.csv, input.format)
        method = (input.method or "pearson").strip().lower()
        if method not in ("pearson", "spearman", "cramers_v", "auto"):
            raise pk.ProfileError(
                "INVALID_ARGUMENT",
                f"unknown method '{method}'; expected pearson, spearman, cramers_v, or auto",
            )
        requested = list(input.columns)
        if requested:
            pk.require_columns(df, requested)
            cols = requested
        elif method in ("pearson", "spearman"):
            cols = [c for c in df.columns if pk.is_numeric_col(df[c])]
        elif method == "cramers_v":
            cols = [c for c in df.columns if not pk.is_numeric_col(df[c])]
        else:
            cols = list(df.columns)

        if len(cols) < 2:
            raise pk.ProfileError(
                "INVALID_ARGUMENT",
                f"at least 2 applicable columns are required for method '{method}'; found {len(cols)}",
            )

        n = len(cols)
        matrix = [[None] * n for _ in range(n)]
        skipped_pairs = []
        for i in range(n):
            matrix[i][i] = 1.0
            for j in range(i + 1, n):
                a, b = cols[i], cols[j]
                value, reason = _pair_value(df, a, b, method)
                if reason:
                    skipped_pairs.append({"a": str(a), "b": str(b), "reason": reason})
                matrix[i][j] = value
                matrix[j][i] = value

        out.columns.extend(str(c) for c in cols)
        out.json = json.dumps(
            {"method": method, "matrix": matrix, "skipped_pairs": skipped_pairs},
            sort_keys=True,
        )
    except pk.ProfileError as e:
        ax.log.info("CorrelationMatrix rejected input", code=e.code)
        out.error.code, out.error.message = e.code, e.message
    except Exception as e:
        ax.log.error("CorrelationMatrix failed", detail=str(e))
        out.error.code, out.error.message = "COMPUTE_ERROR", str(e)[:500]
    return out


def _pair_value(df, a, b, method):
    """Returns (value_or_None, skip_reason_or_None) for one column pair."""
    a_numeric = pk.is_numeric_col(df[a])
    b_numeric = pk.is_numeric_col(df[b])
    if method in ("pearson", "spearman"):
        return _numeric_corr(df, a, b, method), None
    if method == "cramers_v":
        return pk.cramers_v(df, a, b), None
    # auto
    if a_numeric and b_numeric:
        return _numeric_corr(df, a, b, "pearson"), None
    if not a_numeric and not b_numeric:
        return pk.cramers_v(df, a, b), None
    return None, "mixed numeric/categorical pair not computed; use per-pair method"


def _numeric_corr(df, a, b, method):
    import pandas as pd

    sa = pd.to_numeric(df[a], errors="coerce")
    sb = pd.to_numeric(df[b], errors="coerce")
    joint = pd.concat([sa, sb], axis=1).dropna()
    if joint.shape[0] < 2:
        return None
    corr = joint.iloc[:, 0].corr(joint.iloc[:, 1], method=method)
    return pk.jnum(corr)
