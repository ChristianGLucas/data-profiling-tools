# data-profiling-tools

Automated data-quality profiling for tabular data — per-column type inference,
null/cardinality/distribution statistics, outlier and duplicate detection,
missing-value-pattern analysis, and a pairwise correlation matrix — wrapping
[pandas](https://pandas.pydata.org/) (BSD-3-Clause). Built for the
[Axiom](https://axiomide.com) marketplace.

## Use it from your agent or app

Every node in this package is a **live, auto-scaling API endpoint** on the
[Axiom](https://axiomide.com) marketplace — call it from an AI agent or your
own code, with nothing to self-host.

**📦 See it on the marketplace:**
https://dev.axiomide.com/marketplace/christiangeorgelucas/data-profiling-tools@0.1.0

**Hook it up to an AI agent (MCP).** Add Axiom's hosted MCP server to any MCP
client and every node becomes a typed tool your agent can call — search the
catalog, inspect a schema, and invoke it directly.

```bash
# Claude Code
claude mcp add --transport http axiom https://api.axiomide.com/mcp \
  --header "Authorization: Bearer $AXIOM_API_KEY"
```

Claude Desktop, Cursor, or any config-based client:

```json
{
  "mcpServers": {
    "axiom": {
      "type": "http",
      "url": "https://api.axiomide.com/mcp",
      "headers": { "Authorization": "Bearer YOUR_AXIOM_API_KEY" }
    }
  }
}
```

**Call it from the CLI.**

```bash
axiom invoke christiangeorgelucas/data-profiling-tools/ProfileTable --input '{"csv":"a,b\n1,x\n2,y\n3,y\n"}'
```

**Call it over HTTP.**

```bash
curl -X POST https://api.axiomide.com/invocations/v1/nodes/christiangeorgelucas/data-profiling-tools/0.1.0/ProfileTable \
  -H "Authorization: Bearer $AXIOM_API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"csv":"a,b\n1,x\n2,y\n3,y\n"}'
```

### Get started free

Install the CLI:

```bash
# macOS / Linux — Homebrew
brew install axiomide/tap/axiom

# macOS / Linux — install script
curl -fsSL https://raw.githubusercontent.com/AxiomIDE/axiom-releases/main/install.sh | sh
```

**Windows:** download the `windows/amd64` `.zip` from the
[releases page](https://github.com/AxiomIDE/axiom-releases/releases), unzip
it, and put `axiom.exe` on your `PATH`.

Then `axiom version` to verify, `axiom login` (GitHub or Google) to
authenticate, and create an API key under **Console → API Keys**. Docs and
sign-up at **[axiomide.com](https://axiomide.com)**.

## What this package is for

Every node consumes a table the same way
[`table-tools`](https://github.com/ChristianGLucas/table-tools) does — a
`csv` field plus a `format` selector (`"csv"` default, `"tsv"`, or `"json"`
array-of-records) — so a `table-tools` output feeds directly into any node
here. Every node emits a profiling **report** (table shape fields plus a
`json` field carrying the structured payload), not a transformed table.

**Distinct from its neighbors, by design:**
- [`table-tools`](https://github.com/ChristianGLucas/table-tools) transforms
  tables (filter/sort/join/pivot/dedupe) and its `Describe` node gives a
  basic per-column summary (dtype/count/nunique/min/max/mean/std). This
  package adds inferred semantic type, quantiles, top values, outlier
  detection, schema inference, duplicate-row *reporting* (vs. removal), and
  missingness-pattern analysis — the combined one-pass data-quality profile
  neither `table-tools` nor a basic describe provides.
- [`stats-tools`](https://github.com/ChristianGLucas/stats-tools) runs
  targeted inferential hypothesis tests (t-tests, ANOVA, chi-square,
  regression) with p-values on named samples. `CorrelationMatrix` here
  reports coefficients only, across a whole table, for exploratory
  profiling — for a hypothesis test with a p-value on one named pair, use
  `stats-tools` instead.

## Nodes

| Node | What it does |
|---|---|
| `ProfileTable` | Full one-pass per-column report: type, nulls, cardinality, top values, quantiles, outliers, plus table-level duplicate/complete-row counts. |
| `InferSchema` | Infers each column's semantic type (integer/float/boolean/datetime/categorical/string) and suggested constraints, using pandas' own coercions. |
| `ColumnProfile` | The `ProfileTable` report for a single named column, in depth. |
| `DetectDuplicates` | Reports duplicate-row groups (over the whole row or a column subset) without removing them. |
| `DetectAnomalies` | Flags numeric outliers per column via IQR or z-score. |
| `CorrelationMatrix` | Pairwise Pearson/Spearman correlation (numeric) or bias-corrected Cramer's V (categorical) across a table, coefficients only. |
| `MissingValuePatterns` | Per-column null rates plus how missingness co-occurs across columns. |
| `CardinalityReport` | Distinct-value counts, cardinality ratio, and high-cardinality/constant-column flags for every column. |

Every node is a pure, deterministic input → output function: no state,
filesystem, network access, or secrets. Malformed or empty input returns a
structured `{code, message}` error, never a crash or a raw traceback.

## License

MIT © 2026 Christian George Lucas
