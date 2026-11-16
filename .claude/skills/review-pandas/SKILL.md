---
name: review-pandas
description: pandas and data-processing specialist subagent for the Python review challenge — silent dtype changes, NaN handling, chained assignment, joins that duplicate or drop rows, groupby mistakes, and memory blow-ups in fraud scoring and payout reports. Invoked by subagents spawned from review-challenge; not for direct use.
user-invocable: false
---

# review-pandas

Follow `.claude/skills/review-challenge/references/finder-protocol.md` first. Area code: `PD`.

pandas bugs rarely crash; they produce a plausible-looking wrong number. For every
finding, show a tiny DataFrame (3–5 rows) and the wrong output. Run it with
`python3` if pandas is installed.

## Checklist

**dtypes**
- int columns becoming float when a NaN appears (ids `12345` → `12345.0`, then string-matched)
- object columns from mixed types; `astype(int)` on NaN; `astype(str)` turning NaN into `"nan"`
- Money read as float from CSV/SQL (`read_csv` without `dtype`/`converters`)
- Datetimes parsed without `utc=True`; `dayfirst` ambiguity

**Missing values**
- `NaN != NaN` in comparisons and filters; `df[df.x == None]`
- `sum()` skipping NaN silently; `mean()` over partially missing data
- `fillna(0)` where 0 is meaningful (fraud score 0 = "clean")
- `dropna()` dropping more rows than intended (any column)

**Mutation**
- Chained assignment `df[mask]["col"] = ...` (no effect, or `SettingWithCopyWarning` ignored)
- `inplace=True` returning `None` assigned back
- Functions mutating the caller's DataFrame

**Joins and grouping**
- `merge` on non-unique keys multiplying rows (amounts double-counted)
- Default `how="inner"` silently dropping unmatched claims
- Join keys with different dtypes (int vs str) matching nothing
- `groupby` dropping NaN keys by default (`dropna=True`)
- `groupby().apply` with side effects; `transform` vs `agg` confusion
- Index alignment when assigning a Series from another frame

**Scale**
- Loading full tables into memory; `iterrows`/`apply` row loops on millions of rows
- Building DataFrames in a loop with `append`/`concat`
