import json

from gen.messages_pb2 import InferSchemaInput, SchemaReport
from gen.axiom_context import AxiomContext

from nodes import _profkit as pk


def infer_schema(ax: AxiomContext, input: InferSchemaInput) -> SchemaReport:
    """Infer each column's most specific semantic type (integer, float,
    boolean, datetime, categorical, or string) by attempting pandas' own
    coercions over every non-null value, plus nullability and suggested
    constraints (numeric/datetime min-max, or the allowed-value set for a
    low-cardinality categorical column). Returns a structured error, never a
    crash, on malformed or empty input.
    """
    out = SchemaReport()
    try:
        df = pk.parse(input.csv, input.format)
        cat_max_unique = (
            input.categorical_max_unique if input.categorical_max_unique > 0 else 20
        )

        schema = {}
        for col in df.columns:
            s = df[col]
            inferred = pk.infer_column_type(s, cat_max_unique)
            schema[str(col)] = {
                "inferred_type": inferred,
                "nullable": bool(s.isna().any()),
                "suggested_constraints": pk.suggested_constraints(s, inferred, cat_max_unique),
            }

        out.num_rows = int(df.shape[0])
        out.num_cols = int(df.shape[1])
        for c in df.columns:
            out.columns.append(str(c))
        out.json = json.dumps(schema, sort_keys=True)
    except pk.ProfileError as e:
        ax.log.info("InferSchema rejected input", code=e.code)
        out.error.code, out.error.message = e.code, e.message
    except Exception as e:
        ax.log.error("InferSchema failed", detail=str(e))
        out.error.code, out.error.message = "COMPUTE_ERROR", str(e)[:500]
    return out
