# P33 — Tableau calculated fields: Ravi Traders (SAMPLE)

The six calculated fields already in `sales_dashboard.twb`
(built by `src/build_tableau.py`), plus the conversion field,
which needs the sessions table joined in. Every field re-implements
the KPI definitions in `sql/01_monthly_kpi.sql` — the same
definitions the workbook's formulas and the PDF use, so all four
must agree (and `src/checks.py` proves they do).

## Fields in the .twb (run on daily_sales.csv alone)

| # | Field | Type | Formula |
|---|---|---|---|
| 1 | `Net Revenue` | Number (decimal) | `IF [returned] = 0 THEN [line_amount_pkr] ELSE 0 END` |
| 2 | `Gross Profit (kept)` | Number (decimal) | `IF [returned] = 0 THEN ([unit_price_pkr] - [unit_cost_pkr]) * [qty] ELSE 0 END` |
| 3 | `Returns Amount` | Number (decimal) | `IF [returned] = 1 THEN [line_amount_pkr] ELSE 0 END` |
| 4 | `Gross Margin %` | Number (percentage) | `SUM([Gross Profit (kept)]) / SUM([Net Revenue])` |
| 5 | `Orders` | Whole number | `COUNTD([order_id])` |
| 6 | `Avg Order Value` | Number (decimal) | `SUM([Net Revenue]) / COUNTD([order_id])` |

**The rule that matters most:** fields 1–3 are row-level `IF`s on
`[returned]`. A returned line earns nothing — it contributes 0 to
revenue and 0 to profit, and its full amount sits in `Returns
Amount`. Summing `line_amount_pkr` directly gives gross sales
(PKR 8,803,864), not net revenue (PKR 8,599,675).

## Field that needs a join (not in the .twb)

| Field | Type | Formula | Needs |
|---|---|---|---|
| `Conversion %` | Number (percentage) | `SUM([Orders]) / SUM([monthly_channels].[sessions])` | Blend `daily_sales` with `monthly_channels.csv` on `month` + `channel` (see `tableau/build_guide.md` §1 step 2). Sessions are not in the sale lines, so this field cannot live on the single-table connection. |

## Verification table — the fields must return these

| Field / check | Must return |
|---|---|
| `SUM([Net Revenue])`, 2026 | PKR 8,599,675 |
| `SUM([Net Revenue])`, December 2026 | PKR 960,199 |
| `SUM([Net Revenue])`, August 2026 | PKR 440,896 |
| `SUM([Gross Profit (kept)])`, 2026 | PKR 1,915,359 |
| `SUM([Returns Amount])`, 2026 | PKR 204,189 |
| `SUM([Returns Amount])`, December 2026 | PKR 0 |
| `Gross Margin %`, 2026 | 22.3% |
| `Gross Margin %`, December 2026 | 20.6% (the year's lowest) |
| `Gross Margin %`, March 2026 | 24.1% (the year's highest) |
| `Orders`, 2026 | 399 |
| `Orders`, August 2026 | 23 (the year's fewest) |
| `Avg Order Value`, 2026 | PKR 21,553 |
| `Avg Order Value`, December 2026 | PKR 30,006 |
| `Conversion %`, Online, August 2026 | 1.6% (2 orders / 125 sessions) |
| `Conversion %`, Online, December 2026 | 5.0% (14 orders / 280 sessions) |

## What each worksheet uses

- **Monthly Revenue Trend:** `MONTH([sale_date])` ×
  `SUM([Net Revenue])`.
- **Category Mix:** `Category` × `SUM([Net Revenue])` +
  `SUM([Gross Margin %])` (dual axis).
- **Channel & Region:** `Channel` × `Region` ×
  `SUM([Net Revenue])`; `Conversion %` (blended) is the
  annotation on the August bar.
