"""Shared table parsing, type inference, and profiling operations for
data-profiling-tools.

Every node wraps pandas (BSD-3-Clause), the same library table-tools and
stats-tools use. This module owns the single input surface: it parses
csv/tsv/json into a pandas DataFrame (identical rules to table-tools'
_tablekit.parse, so the two packages compose cleanly across a flow edge) and
provides the profiling primitives every node calls. Untrusted input is
handled by up-front validation and structured errors, never a crash; there is
no eval/query path and no byte-size/row-count cap here (the platform owns
payload limits).
"""

import io
import json
import math

import pandas as pd

_SEP = {"csv": ",", "tsv": "\t"}


class ProfileError(Exception):
    """A structured, deterministic failure carrying a stable code + message."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


def parse(text: str, fmt: str) -> pd.DataFrame:
    """Parse table `text` in `fmt` (csv|tsv|json) into a DataFrame."""
    fmt = (fmt or "csv").strip().lower()
    if text is None or text == "":
        raise ProfileError("INVALID_INPUT", "input table is empty")
    try:
        if fmt in ("csv", "tsv"):
            df = pd.read_csv(io.StringIO(text), sep=_SEP[fmt])
        elif fmt == "json":
            data = json.loads(text)
            if not isinstance(data, list):
                raise ProfileError(
                    "INVALID_INPUT", "json input must be an array of record objects"
                )
            df = pd.DataFrame.from_records(data)
        else:
            raise ProfileError(
                "INVALID_ARGUMENT",
                f"unknown format '{fmt}'; expected csv, tsv, or json",
            )
    except ProfileError:
        raise
    except Exception as e:  # pandas/json parse failure -> structured error, no crash
        raise ProfileError("PARSE_ERROR", f"could not parse {fmt} input: {e}")
    if df.shape[1] == 0:
        raise ProfileError("INVALID_INPUT", "input table has no columns")
    return df


def require_column(df: pd.DataFrame, column: str) -> None:
    if not column:
        raise ProfileError("INVALID_ARGUMENT", "a column name is required")
    have = set(map(str, df.columns))
    if column not in have:
        raise ProfileError(
            "UNKNOWN_COLUMN",
            f"column not found: {column}; available: {', '.join(map(str, df.columns))}",
        )


def require_columns(df: pd.DataFrame, cols, what: str = "column") -> None:
    have = set(map(str, df.columns))
    missing = [c for c in cols if c not in have]
    if missing:
        raise ProfileError(
            "UNKNOWN_COLUMN",
            f"{what}(s) not found: {', '.join(missing)}; "
            f"available: {', '.join(map(str, df.columns))}",
        )


def jnum(x):
    """JSON-safe number: NaN/inf/None -> None, numpy scalar -> python float."""
    try:
        if x is None:
            return None
        f = float(x)
        if math.isnan(f) or math.isinf(f):
            return None
        return f
    except (TypeError, ValueError):
        return None


def jval(x):
    """JSON-safe scalar for a cell value of unknown dtype (numpy scalar,
    Timestamp, NaN, str, bool, ...)."""
    if x is None:
        return None
    try:
        if pd.isna(x):
            return None
    except (TypeError, ValueError):
        pass
    if isinstance(x, (bool,)):
        return bool(x)
    if hasattr(x, "isoformat"):
        return x.isoformat()
    if isinstance(x, (int, float)):
        return jnum(x) if isinstance(x, float) else int(x)
    # numpy scalar types
    if hasattr(x, "item"):
        return jval(x.item())
    return str(x)


# ── Type inference ───────────────────────────────────────────────────────────

_BOOL_TOKENS = {"true", "false"}


def infer_column_type(s: pd.Series, categorical_max_unique: int = 20) -> str:
    """Infer the most specific semantic type of a column's non-null values:
    "integer", "float", "boolean", "datetime", "categorical", or "string".
    Uses pandas' own coercions (pd.to_numeric / pd.to_datetime) so date/number
    parsing is library-owned, not reimplemented. Returns "string" for an
    entirely-null (or empty) column.
    """
    non_null = s.dropna()
    if non_null.empty:
        return "string"

    if pd.api.types.is_bool_dtype(s):
        return "boolean"

    if pd.api.types.is_datetime64_any_dtype(s):
        return "datetime"

    if pd.api.types.is_numeric_dtype(s):
        return "integer" if _all_integral(non_null) else "float"

    # Object/string dtype: try boolean, then numeric, then datetime, then
    # categorical-or-string, in that order.
    as_str = non_null.astype("string").str.strip()
    lowered = as_str.str.lower()
    if lowered.isin(_BOOL_TOKENS).all():
        return "boolean"

    numeric = pd.to_numeric(as_str, errors="coerce")
    if numeric.notna().all():
        return "integer" if _all_integral(numeric) else "float"

    try:
        parsed = pd.to_datetime(as_str, errors="coerce", utc=False, format="mixed")
    except (ValueError, TypeError):
        parsed = pd.to_datetime(as_str, errors="coerce", utc=False)
    if parsed.notna().all():
        return "datetime"

    nunique = int(non_null.nunique())
    if 0 < nunique <= categorical_max_unique:
        return "categorical"
    return "string"


def _all_integral(numeric: pd.Series) -> bool:
    try:
        return bool(((numeric.dropna() % 1) == 0).all())
    except TypeError:
        return False


def suggested_constraints(s: pd.Series, inferred_type: str, categorical_max_unique: int) -> dict:
    non_null = s.dropna()
    if non_null.empty:
        return {}
    if inferred_type in ("integer", "float"):
        numeric = pd.to_numeric(non_null.astype("string"), errors="coerce") \
            if not pd.api.types.is_numeric_dtype(s) else non_null
        numeric = numeric.dropna()
        if numeric.empty:
            return {}
        return {"min": jnum(numeric.min()), "max": jnum(numeric.max())}
    if inferred_type == "datetime":
        if pd.api.types.is_datetime64_any_dtype(s):
            parsed = non_null
        else:
            try:
                parsed = pd.to_datetime(non_null.astype("string").str.strip(), format="mixed")
            except (ValueError, TypeError):
                parsed = pd.to_datetime(non_null.astype("string").str.strip())
        return {"min": jval(parsed.min()), "max": jval(parsed.max())}
    if inferred_type == "categorical":
        values = sorted(set(str(v) for v in non_null.unique()))
        return {"allowed_values": values}
    return {}


# ── Cardinality / top values ────────────────────────────────────────────────

def top_values(s: pd.Series, top_n: int) -> list:
    top_n = top_n if top_n and top_n > 0 else 10
    non_null = s.dropna()
    counts = non_null.astype("string").value_counts().head(top_n)
    return [{"value": str(v), "count": int(c)} for v, c in counts.items()]


def cardinality_stats(s: pd.Series, high_cardinality_threshold: float) -> dict:
    threshold = high_cardinality_threshold if 0 < high_cardinality_threshold <= 1 else 0.9
    count = int(s.count())
    nunique = int(s.nunique(dropna=True))
    ratio = (nunique / count) if count > 0 else 0.0
    return {
        "nunique": nunique,
        "cardinality_ratio": ratio,
        "is_high_cardinality": count > 0 and ratio > threshold,
        "is_constant": nunique <= 1,
    }


# ── Numeric summary / outliers ──────────────────────────────────────────────

def numeric_summary(s: pd.Series) -> dict:
    numeric = pd.to_numeric(s, errors="coerce").dropna()
    if numeric.empty:
        return {"min": None, "max": None, "mean": None, "std": None,
                "q1": None, "median": None, "q3": None}
    q1, med, q3 = numeric.quantile([0.25, 0.5, 0.75])
    std = numeric.std(ddof=1) if len(numeric) > 1 else 0.0
    return {
        "min": jnum(numeric.min()),
        "max": jnum(numeric.max()),
        "mean": jnum(numeric.mean()),
        "std": jnum(std),
        "q1": jnum(q1),
        "median": jnum(med),
        "q3": jnum(q3),
    }


def detect_outliers(numeric: pd.Series, method: str, threshold: float):
    """Returns (outlier_boolean_series_aligned_to_numeric, bounds_dict, method_used, threshold_used)."""
    method = (method or "iqr").strip().lower()
    if method not in ("iqr", "zscore"):
        raise ProfileError(
            "INVALID_ARGUMENT", f"unknown outlier method '{method}'; expected iqr or zscore"
        )
    if method == "iqr":
        k = threshold if threshold and threshold > 0 else 1.5
        if numeric.empty:
            return numeric.iloc[0:0].astype(bool), {"lower": None, "upper": None}, method, k
        q1 = numeric.quantile(0.25)
        q3 = numeric.quantile(0.75)
        iqr = q3 - q1
        lower, upper = q1 - k * iqr, q3 + k * iqr
        mask = (numeric < lower) | (numeric > upper)
        return mask, {"lower": jnum(lower), "upper": jnum(upper)}, method, k
    else:
        z = threshold if threshold and threshold > 0 else 3.0
        if len(numeric) < 2:
            return numeric.iloc[0:0].astype(bool) if numeric.empty else (numeric != numeric), \
                {"mean": jnum(numeric.mean()) if not numeric.empty else None, "std": 0.0}, method, z
        mean = numeric.mean()
        std = numeric.std(ddof=1)
        if std == 0 or math.isnan(std):
            mask = pd.Series([False] * len(numeric), index=numeric.index)
        else:
            mask = ((numeric - mean).abs() / std) > z
        return mask, {"mean": jnum(mean), "std": jnum(std)}, method, z


# ── Duplicate rows ───────────────────────────────────────────────────────────

def duplicate_groups(df: pd.DataFrame, subset, max_examples: int) -> dict:
    max_examples = max_examples if max_examples and max_examples > 0 else 20
    cols = list(subset) if subset else list(df.columns)
    require_columns(df, cols, "subset column")
    dup_mask = df.duplicated(subset=cols, keep=False)
    duplicate_row_count = int(dup_mask.sum())
    if duplicate_row_count == 0:
        return {"duplicate_row_count": 0, "duplicate_group_count": 0, "groups": []}
    grouped = df.groupby(cols, dropna=False).indices
    groups = []
    for key, positions in grouped.items():
        if len(positions) < 2:
            continue
        key_tuple = key if isinstance(key, tuple) else (key,)
        key_map = {str(c): jval(v) for c, v in zip(cols, key_tuple)}
        groups.append({
            "key": key_map,
            "row_indices": sorted(int(p) for p in positions),
            "count": int(len(positions)),
        })
    groups.sort(key=lambda g: (-g["count"], g["row_indices"]))
    return {
        "duplicate_row_count": duplicate_row_count,
        "duplicate_group_count": len(groups),
        "groups": groups[:max_examples],
    }


# ── Missingness patterns ─────────────────────────────────────────────────────

def missing_patterns(df: pd.DataFrame, max_patterns: int) -> dict:
    max_patterns = max_patterns if max_patterns and max_patterns > 0 else 20
    num_rows = int(df.shape[0])
    per_column = {}
    for col in df.columns:
        null_count = int(df[col].isna().sum())
        per_column[str(col)] = {
            "null_count": null_count,
            "null_pct": (null_count / num_rows) if num_rows > 0 else 0.0,
        }
    null_df = df.isna()
    counts = {}
    for row in null_df.itertuples(index=False, name=None):
        counts[row] = counts.get(row, 0) + 1
    columns = list(map(str, df.columns))
    patterns = []
    complete_row_count = 0
    for key, count in counts.items():
        missing_cols = [c for c, flag in zip(columns, key) if flag]
        if not missing_cols:
            complete_row_count = count
        patterns.append({"missing_columns": missing_cols, "row_count": count})
    patterns.sort(key=lambda p: (-p["row_count"], p["missing_columns"]))
    return {
        "num_rows": num_rows,
        "complete_row_count": complete_row_count,
        "per_column": per_column,
        "patterns": patterns[:max_patterns],
    }


# ── Correlation / association ───────────────────────────────────────────────

def is_numeric_col(s: pd.Series) -> bool:
    return pd.api.types.is_numeric_dtype(s) and not pd.api.types.is_bool_dtype(s)


def cramers_v(df: pd.DataFrame, a: str, b: str):
    """Bias-corrected Cramer's V (Bergsma & Wicher, 2013) between two
    categorical columns, computed directly from a contingency table — a
    from-scratch closed-form formula over pandas' own crosstab, not a
    reimplementation of a hypothesis test. Returns None if undefined
    (fewer than 2 categories in either column, or fewer than 2 joint
    observations)."""
    pair = df[[a, b]].dropna()
    if pair.shape[0] < 2:
        return None
    contingency = pd.crosstab(pair[a], pair[b])
    r, k = contingency.shape
    if r < 2 or k < 2:
        return None
    n = contingency.values.sum()
    if n == 0:
        return None
    row_sums = contingency.sum(axis=1).to_numpy()
    col_sums = contingency.sum(axis=0).to_numpy()
    expected = pd.DataFrame(
        [[rs * cs / n for cs in col_sums] for rs in row_sums],
        index=contingency.index, columns=contingency.columns,
    )
    chi2 = 0.0
    obs = contingency.to_numpy(dtype=float)
    exp = expected.to_numpy(dtype=float)
    for i in range(r):
        for j in range(k):
            if exp[i][j] > 0:
                chi2 += (obs[i][j] - exp[i][j]) ** 2 / exp[i][j]
    phi2 = chi2 / n
    phi2corr = max(0.0, phi2 - ((k - 1) * (r - 1)) / (n - 1)) if n > 1 else 0.0
    kcorr = k - ((k - 1) ** 2) / (n - 1) if n > 1 else k
    rcorr = r - ((r - 1) ** 2) / (n - 1) if n > 1 else r
    denom = min(kcorr - 1, rcorr - 1)
    if denom <= 0:
        return None
    return jnum(math.sqrt(phi2corr / denom))
