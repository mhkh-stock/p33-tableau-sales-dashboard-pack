# P33 — Tableau build guide: Ravi Traders Sales Dashboard Pack (SAMPLE)

Build time: about 15 minutes of clicking, plus the dashboard layout.
You need Tableau Desktop (free trial, or a licence) and this repo.

## Honest note first

`tableau/sales_dashboard.twb` is a **generated template**, built by
`src/build_tableau.py` from this repo's own files — the data
connection, the 6 calculated fields, the 3 worksheets and the
dashboard are all in the file. It has **not been opened in Tableau
Desktop on the build machine** (no Tableau is installed there), so
the first open is yours. `src/checks.py` proves the file parses as
well-formed Tableau workbook XML, names the right worksheets and
dashboard, connects to the right file, defines every CSV column,
and carries the right KPI figures in its text zone — but the live
open-and-verify below is still the step that proves it on screen.
If any worksheet reads wrong on first open, rebuild that one sheet
from §3–§4 below — the guide gives the exact shelf layout, and the
verification table in §5 tells you what each number must read.

## 1. Get the data in (5 minutes)

1. Open Tableau Desktop → **Connect → To a File → Text file** →
   `data/raw/daily_sales.csv`.
   - Tableau will ask to locate the file: the .twb stores the
     repo-relative path `data/raw/daily_sales.csv`, so point it at
     the copy in this repo. After the first save on your machine,
     the path is yours.
   - Check the field types: `sale_date` → Date, `qty` → Whole
     Number, `unit_price_pkr` / `unit_cost_pkr` / `line_amount_pkr`
     → Number (decimal), `returned` → Whole Number. Name the data
     source `daily_sales`.
2. **Data → New Data Source → Text file** → `data/raw/monthly_channels.csv`.
   Set `sessions` to Whole Number. Name it `monthly_channels` —
   this is the table the conversion field reads (see
   `calculated_fields.md` for the blend).
3. `monthly_targets.csv` and `monthly_prior_year.csv` are reference
   tables for the verification step — connect them the same way if
   you want the target line on the trend sheet, or skip them: the
   three worksheets below need only `daily_sales.csv`.

## 2. The model (2 minutes)

The .twb already carries the model; this is what it is, so you can
check it in the Data Source tab:

- **Fact:** `daily_sales` — one row per sale line (681 rows).
  Grain: one line. The measures are `line_amount_pkr`, `qty`,
  `unit_price_pkr`, `unit_cost_pkr`.
- **Dimensions on the fact:** `sale_date` (date), `channel`,
  `region`, `category`, `product`, `customer_id`,
  `customer_type`, `returned` (0/1).
- **Calculated fields** (in the .twb, listed in
  `calculated_fields.md`): `Net Revenue`, `Gross Profit (kept)`,
  `Returns Amount`, `Gross Margin %`, `Orders`, `Avg Order Value`.
- **The rule that matters most:** net revenue excludes returned
  lines. `Net Revenue = IF [returned] = 0 THEN [line_amount_pkr]
  ELSE 0 END`. If a sheet sums `line_amount_pkr` directly, revenue
  reads PKR 8,803,864 instead of PKR 8,599,675 — fix it before
  building any visual.

## 3. The three worksheets (5 minutes)

### Worksheet 1 — Monthly Revenue Trend
- **Columns:** `MONTH([sale_date])` (continuous, month).
- **Rows:** `SUM([Net Revenue])` — bars.
- **Marks:** Bar. Colour the August bar red (the dip), October–
  December teal (the recovery).
- **What it must show:** December the tallest bar (PKR 960,199),
  August the shortest (PKR 440,896), a −39.1% fall from July.

### Worksheet 2 — Category Mix
- **Columns:** `SUM([Net Revenue])` — horizontal bars.
- **Rows:** `Category`, sorted by revenue descending.
- **Marks:** Bar + a second axis with `SUM([Gross Margin %])`
  as diamonds (dual axis, synchronised at 0–45%).
- **What it must show:** Electronics the longest bar (PKR
  5,731,992, 66.7%) with the lowest margin diamond (18.0%),
  Clothing the shortest bar with the highest margin (37.9%).

### Worksheet 3 — Channel & Region
- **Columns:** `Channel`, then `Region` (nested).
- **Rows:** `SUM([Net Revenue])` — bars, coloured by channel.
- **Filter:** none — all 12 months, all 5 regions.
- **What it must show:** Store the biggest channel overall but
  falling H1→H2; Online rising; Lahore the biggest region
  (PKR 4,131,793) at the lowest margin (21.6%); Islamabad the
  smallest region at the highest margin (24.8%).

## 4. The dashboard (3 minutes)

1. **New Dashboard → Sales Dashboard.** Drag the KPI text zone
   (already in the .twb) across the top, then the three worksheets
   side by side underneath.
2. **Size:** Automatic. Title the dashboard "Ravi Traders —
   Sales Dashboard (SAMPLE, Jan–Dec 2026)".
3. Check the KPI text zone reads: annual net revenue
   PKR 8,599,675 across 399 orders at 22.3% gross margin; best
   month December PKR 960,199; weakest August PKR 440,896; the dip
   August −39.1% MoM, Online conversion 1.6% with only 2 Online
   orders; recovery driver Online +57.4% H1→H2; finding Lahore
   48.0% of revenue at 21.6% margin.

## 5. Verification table — the dashboard must read these

| Check | Must read |
|---|---|
| Annual net revenue | PKR 8,599,675 |
| Annual gross sales (if you sum the raw amount) | PKR 8,803,864 |
| Annual gross margin % | 22.3% |
| December 2026 revenue | PKR 960,199 |
| August 2026 revenue | PKR 440,896 |
| August MoM | −39.1% |
| December YoY | +21.6% |
| Online H1 → H2 | PKR 960,056 → PKR 1,511,171 (+57.4%) |
| August Online conversion | 1.6% (2 orders, 125 sessions) |
| December Online conversion | 5.0% |
| Lahore share / margin | 48.0% / 21.6% |
| Islamabad share / margin | 11.0% / 24.8% |
| Electronics share / margin | 66.7% / 18.0% |
| Revenue RAG, 2026 | 8 GREEN / 2 AMBER / 2 RED |

If revenue reads PKR 8,803,864 instead of PKR 8,599,675, a field
is summing `line_amount_pkr` without excluding returned lines —
use `Net Revenue`, not the raw amount. If August does not show as
the weakest month, check the `returned` filter is not hiding kept
lines. If Lahore's margin reads above Islamabad's, the region
dimension is not the delivery region — check the `region` field.

## 6. Reuse it for a real client

Replace `data/raw/daily_sales.csv` with the client's export (same
column names, or update `data/schema.sql` and re-run
`src/load_data.py` + `src/build_tableau.py` — the .twb rebuilds
itself from the new lines, including the KPI text zone). Add their
channel sessions to `monthly_channels.csv` and their targets to
`monthly_targets.csv`. The six calculated fields and the three
worksheet layouts stay the same; only the numbers change — and the
verification table in §5 is rebuilt from `outputs/summary.json`,
so re-check the dashboard against the new numbers, not these.
