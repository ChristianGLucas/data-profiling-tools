"""Shared test fixtures and independent oracle helpers.

Not a node — a test-only helper module (never registered in axiom.yaml,
compiled only under `axiom test`). Values here are chosen so every derived
statistic is hand-verifiable or checkable against Python's stdlib
`statistics` module — a computation path independent of pandas, the library
under test.

Canonical table (8 rows), by hand:
  id,category,score,name
  1,A,10,Alice
  2,B,20,Bob
  3,A,30,José
  4,B,40,François
  5,A,50,北京
  6,B,1000,Müller
  7,A,,Alice
  8,B,20,Bob      <- id overwritten to 2 below: an exact whole-row duplicate of row 2

- category: A,B,A,B,A,B,A,B -> 4/4 split, nunique=2, ratio=0.25.
- score (non-null, 7 of 8 rows; row 7/index 6 is null): [10,20,30,40,50,1000,20].
  Sorted: [10,20,20,30,40,50,1000] (n=7). Linear-interpolation quantiles:
    q1  @ pos 0.25*6=1.5 -> between sorted[1]=20 and sorted[2]=20 -> 20.0
    med @ pos 0.5*6=3.0  -> sorted[3] -> 30.0
    q3  @ pos 0.75*6=4.5 -> between sorted[4]=40 and sorted[5]=50 -> 45.0
  IQR = 25.0; iqr bounds = [20 - 1.5*25, 45 + 1.5*25] = [-17.5, 82.5] -> only
  1000 (row index 5) is outside -> exactly one outlier.
  mean = 1170/7 = 167.142857...; std/zscore cross-checked live against
  Python's statistics.stdev (an independent implementation) in the tests.
- name: Alice(x2, indices 0 and 6), Bob(x2, indices 1 and 7), plus 4 unique
  non-ASCII names (José, François, 北京, Müller) -> nunique=6, ratio=6/8=0.75.
- Whole-row duplicates (id,category,score,name all equal): row index 1
  (2,B,20,Bob) and row index 7 (2,B,20,Bob) -> exactly one duplicate group,
  2 rows. Duplicates on subset=["name"] only: {Alice: idx 0,6}, {Bob: idx 1,7}
  -> 2 groups, 4 rows.
- Missingness: only "score" has a null (row index 6) -> complete_row_count=7,
  one pattern {"missing_columns": ["score"], "row_count": 1}.
"""

CANONICAL_CSV = (
    "id,category,score,name\n"
    "1,A,10,Alice\n"
    "2,B,20,Bob\n"
    "3,A,30,José\n"
    "4,B,40,François\n"
    "5,A,50,北京\n"
    "6,B,1000,Müller\n"
    "7,A,,Alice\n"
    "2,B,20,Bob\n"
)


class _TestContext:
    """Minimal AxiomContext implementation for unit tests."""

    class _Logger:
        def debug(self, msg: str, **attrs) -> None: pass
        def info(self, msg: str, **attrs) -> None: pass
        def warn(self, msg: str, **attrs) -> None: pass
        def error(self, msg: str, **attrs) -> None: pass

    class _Secrets:
        def __init__(self, m: dict, revoked: set) -> None:
            self._m = m or {}
            self._revoked = revoked or set()

        def get(self, name: str):
            v = self._m.get(name)
            return (v, True) if v is not None else ("", False)

        def status(self, name: str):
            from gen.axiom_context import SecretStatus
            if name in self._m:
                return SecretStatus.AVAILABLE
            if name in self._revoked:
                return SecretStatus.REVOKED
            return SecretStatus.UNSET

    def __init__(self, secrets_map: dict | None = None, revoked_names: set | None = None) -> None:
        self.log = self._Logger()
        self.secrets = self._Secrets(secrets_map or {}, revoked_names)
        self.execution_id = "test-execution-id"
        self.flow_id = "test-flow-id"
        self.tenant_id = "test-tenant-id"


def ax() -> _TestContext:
    return _TestContext()
