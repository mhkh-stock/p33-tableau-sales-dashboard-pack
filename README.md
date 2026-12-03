# P33 — Tableau Sales Dashboard Pack: my sales in Tableau, ready to present

**Client (SAMPLE):** Ravi Traders — fictional retail shop, Lahore
· **Period:** January–December 2026 · **Status: SAMPLE delivery on synthetic data**
**Tools:** Tableau Desktop (workbook template) · SQL (SQLite, star schema) · Python (data + checks) · Excel (live formulas, MAXIFS/MINIFS/AGGREGATE)
**Deliverable:** `tableau/sales_dashboard.twb` (3 worksheets + 1 dashboard) +
`outputs/sales_dashboard_SAMPLE.xlsx` + `outputs/sales_dashboard_SAMPLE.pdf` (3 pages)

> ⚠️ **What this is and is not.** Ravi Traders, the customers, the
> products and the 681 sale lines are synthetic SAMPLE data,
> generated in this repo with a fixed seed — not a real shop's
> books. What is real is the method: the same daily-lines →
> monthly-KPI → channel/region → dashboard pipeline, the same story
> rules (the dip is the largest month-on-month fall, the recovery
> driver is the channel with the largest H2−H1 growth, the finding
> is the top-revenue region's margin against the top-margin region's
> share), and the same Tableau workbook run unchanged on the
> client's real sales export, and every number in the pack is
> recomputed from the loaded lines, never typed. The story is not
> asserted — each beat is a computed fact.

**Why Tableau, why now:** the daily market watch (28 Nov 2026)
puts Tableau in the top 30 on all three IT Jobs Watch boards —
14.8% of London permanent ads, 18.6% of remote ads, 15.0% of
contract ads — and the library had no Tableau repo yet. This is
the first Tableau build in the library: the same proven pack shape
as P32, rebuilt around Tableau instead of Power BI, with a region
comparison the earlier packs never had.

## Business question it answers

> "My sales in Tableau, ready to present."

An owner does not want a spreadsheet to explore — they want a
dashboard they can open in a meeting and present: what happened,
why it happened, and what to do next, with the numbers behind each
claim. This delivery is that dashboard — a Tableau workbook with
three worksheets and one dashboard page — plus an Excel twin with
the same figures as live formulas and a 3-page report PDF, all
rebuilt from the same sale lines.

## The story in one paragraph

Ravi Traders started 2026 climbing (January PKR 547,001), fell
39.1% in August when the monsoon courier disruption cut Online
conversion to 1.6% with only 2 Online orders, and came back
through Online — 23.7% of revenue in H1 to 33.2% in H2 — to finish
at PKR 8,599,675 with December the biggest month at PKR 960,199.
The twist: Lahore is 48.0% of revenue at 21.6% margin, the lowest
of any region, while Islamabad keeps 24.8% — and the busiest month
is not the most profitable per rupee (December 20.6% margin, the
year's lowest).

## The method (plainly stated)

**Ingest:** 4 SAMPLE files — `daily_sales.csv` (681 sale lines,
Jan–Dec 2026, with a region on every order), `monthly_targets.csv`
(the management plan, 12 rows), `monthly_prior_year.csv` (2025
monthly totals, so YoY is computed, not typed), `monthly_channels.csv`
(sessions per channel per month, so conversion is computed, not
typed) — loaded verbatim into staging, then typed into the star
schema (`dim_product`, `dim_customer`, `dim_date`, `dim_region`,
`fact_sales`).

**Define:** every KPI is defined once, in `sql/01_monthly_kpi.sql` —
net revenue = gross sales − returns (a returned line earns
nothing), gross margin = profit on kept lines ÷ net revenue,
new customer = first order in that month, repeat customer =
ordered before that month, conversion = orders ÷ sessions. The
Tableau calculated fields, the workbook's formulas, the PDF and
`summary.json` all re-implement the same definitions, and
`src/checks.py` proves they agree.

**Story rules (written as code, not as prose):** the dip month is
the largest month-on-month revenue fall in the growth query; the
recovery driver is the channel with the largest H2−H1 revenue
growth in `sql/03_channel.sql`; the counter-intuitive finding is
the top-revenue region's margin against the top-margin region's
share in the same file. `src/analyze.py` computes all three from
the database and writes the sentences — so if the data changed,
the story would change with it.

**The Tableau workbook, honestly:** `tableau/sales_dashboard.twb`
is a generated Tableau Desktop template — the connection, the six
calculated fields, the three worksheets and the dashboard are all
built by `src/build_tableau.py` from the pack's own files. No
Tableau Desktop is installed on the build machine, so the workbook
has NOT been opened in Tableau yet; `tableau/build_guide.md` says
so plainly and gives the open-and-verify steps, including
re-pointing the file connection on first open. What `src/checks.py`
does prove is that the file parses as well-formed XML, names the
right worksheets and dashboard, connects to the right file, defines
every CSV column, and carries the right KPI figures in its text
zone.

**Limits, stated upfront:** this is SAMPLE data — a fictional
shop, one year only, 681 lines. A real pack has its own products,
its own targets and its own channels; the scripts take the client's
files as inputs. The pack never invents a sale, a session or a
customer — a missing month is shown as missing, not filled (August 2026, Multan: no sale lines that month, shown as 0) — and the
story rules are the set this sample was built to show.

## What is inside

| File | What it does |
|---|---|
| `tableau/sales_dashboard.twb` | The deliverable: Tableau Desktop workbook template — 3 worksheets (Monthly Revenue Trend, Category Mix, Channel & Region) + 1 dashboard (Sales Dashboard) with a KPI text zone |
| `tableau/build_guide.md` | Step-by-step: open in Tableau Desktop, re-point the connection, build/verify each worksheet, lay out the dashboard (15 min) |
| `tableau/calculated_fields.md` | The 6 calculated fields in the .twb + the conversion % field (needs the sessions table joined) + the verification table |
| `outputs/sales_dashboard_SAMPLE.pdf` | The deliverable: 3-page report — Situation → Complication → Turning point → Resolution → 3 decisions, with the 3 charts |
| `outputs/sales_dashboard_SAMPLE.xlsx` | The deliverable: Dashboard (KPIs + 2 embedded charts + story + decisions) + Monthly Story + Category & Margin + Channels & Regions + Data Dictionary, all live formulas |
| `outputs/summary.json` | Machine-readable headline numbers + the story + the 3 decisions |
| `outputs/monthly_revenue_trend.png` | Monthly net revenue vs target, dip + recovery annotated |
| `outputs/category_revenue_vs_margin.png` | Revenue bars + margin markers — the counter-intuitive finding |
| `outputs/channel_region_comparison.png` | Channel revenue share (stacked) + Online conversion + annual revenue by region with margins |
| `data/raw/daily_sales.csv` (681 lines) | The SAMPLE sale lines, Jan–Dec 2026, with region on every order |
| `data/raw/monthly_targets.csv` (12 rows) | The management plan (targets set before the year) |
| `data/raw/monthly_prior_year.csv` (12 rows) | 2025 monthly totals for YoY |
| `data/raw/monthly_channels.csv` (36 rows) | Sessions per channel per month for conversion |
| `data/raw/data_manifest.json` | Counts + the plan the checks verify against |
| `data/processed/ravi.db` | The built database: staging + star schema + monthly_kpi + category_monthly + channel_monthly + region_monthly (NOT committed; rebuilds from the scripts) |
| `data/README.md` | Data dictionary + the plan behind the numbers |
| `data/schema.sql` | Staging + star schema |
| `sql/01_monthly_kpi.sql` | The KPI table — the definition of every KPI in the pack |
| `sql/02_category_mix.sql` | Category mix by month + annual |
| `sql/03_channel.sql` | Channel + region story, H1 vs H2 (names the driver and the finding) |
| `sql/04_target_variance.sql` | Actual vs target, variance %, RAG |
| `sql/05_top_products.sql` | Top 10 products by annual revenue + top 5, H1 vs H2 |
| `src/generate_data.py` | Generates the 4 SAMPLE files (seed 33, deterministic) |
| `src/load_data.py` | Loads the files into SQLite, builds the star schema + KPI tables |
| `src/analyze.py` | Headline numbers + the story → outputs/summary.json |
| `src/build_charts.py` | The 3 charts (matplotlib renders) |
| `src/build_workbook.py` | Builds the workbook: 5 sheets, live formulas incl. _xlfn. MAXIFS/MINIFS/AGGREGATE |
| `src/build_report.py` | Builds the 3-page report PDF |
| `src/build_tableau.py` | Builds tableau/sales_dashboard.twb from the CSV + summary.json |
| `src/checks.py` | Verification suite — 853 automated checks, all passing (incl. LibreOffice recalc + .twb XML validation) |
| `requirements.txt` | Pinned: `openpyxl==3.1.2`, `reportlab==5.0.1`, `matplotlib==3.8.4` (Python 3.12) |

## How it fits together

```
data/raw/daily_sales.csv (681) ──▶ stg_daily_sales ──▶ fact_sales (681)
data/raw/monthly_targets.csv (12) ──▶ stg_monthly_targets ──▶ monthly_targets (12)
data/raw/monthly_prior_year.csv (12) ──▶ stg_prior_year ──▶ monthly_prior_year (12)
data/raw/monthly_channels.csv (36) ──▶ stg_monthly_channels ──▶ monthly_channels (36)
        (src/load_data.py: load -> type -> star schema, data/schema.sql)
                                  │
                                  ▼
               sql/01_monthly_kpi.sql ──▶ monthly_kpi (12 months)
               sql/02_category_mix.sql ──▶ category_monthly (60 rows)
               sql/03_channel.sql ──▶ channel_monthly (36) + region_monthly (59)
                                  │
                                  ▼
               src/analyze.py ──▶ outputs/summary.json (+ the story)
                                  │
                                  ▼
               src/build_charts.py ──▶ 3 charts -> outputs/
               src/build_workbook.py ──▶ sales_dashboard_SAMPLE.xlsx
               src/build_report.py   ──▶ sales_dashboard_SAMPLE.pdf (3 pages)
               src/build_tableau.py  ──▶ tableau/sales_dashboard.twb
                                  ▲ src/checks.py verifies all of it (incl. LibreOffice recalc + .twb XML)
```

## Headline numbers (SAMPLE — Ravi Traders, Jan–Dec 2026)

- **Net revenue PKR 8,599,675 · gross sales PKR 8,803,864 · returns PKR 204,189 (2.3%)**
- **399 orders · 681 sale lines · 110 customers · average order value PKR 21,553**
- **Gross profit PKR 1,915,359 · gross margin 22.27% (target 24.0%)**
- **Best month December PKR 960,199 · weakest August PKR 440,896 — a PKR 519,303 swing**
- **The dip: August −39.1% MoM (PKR 723,577 → PKR 440,896) · August: 2 Online orders, the year's fewest**
- **Recovery: H2 PKR 4,546,479 vs H1 PKR 4,053,196 (+12.2%) · Online +57.4% H1→H2**
- **Revenue RAG over the year: 8 GREEN · 2 AMBER · 2 RED**
- **Repeat rate climbed from 0% (January) to 66% (December)**

## Monthly revenue

| Month | Net revenue (PKR) | Margin | MoM | RAG |
|---|---|---|---|---|
| January | 547,001 | 21.9% | — | GREEN |
| February | 571,101 | 22.5% | +4.4% | GREEN |
| March | 672,743 | 24.1% | +17.8% | GREEN |
| April | 748,085 | 22.4% | +11.2% | GREEN |
| May | 778,820 | 23.1% | +4.1% | GREEN |
| June | 735,446 | 23.1% | −5.6% | GREEN |
| July | 723,577 | 22.8% | −1.6% | AMBER |
| August | 440,896 | 24.0% | −39.1% | RED |
| September | 689,714 | 21.1% | +56.4% | RED |
| October | 835,511 | 21.2% | +21.1% | GREEN |
| November | 896,582 | 22.0% | +7.3% | GREEN |
| December | 960,199 | 20.6% | +7.1% | AMBER |
| **2026 total** | **8,599,675** | **22.3%** | — | — |

## Category mix (annual)

| Category | Net revenue (PKR) | Share | Margin |
|---|---|---|---|
| Electronics | 5,731,992 | 66.7% | 18.0% |
| Home & Kitchen | 1,563,106 | 18.2% | 30.1% |
| Clothing | 611,171 | 7.1% | 37.9% |
| Groceries | 389,549 | 4.5% | 22.1% |
| Beauty & Care | 303,857 | 3.5% | 32.0% |

Electronics carries the shop — 66.7% of revenue at 18.0% margin —
which is why the blended margin caps at ~22% and why the old 24%
margin plan was missed honestly instead of quietly every month.

## Region mix (annual) — the finding

| Region | Net revenue (PKR) | Share | Margin |
|---|---|---|---|
| Lahore | 4,131,793 | 48.0% | 21.6% |
| Rawalpindi | 1,454,725 | 16.9% | 21.9% |
| Faisalabad | 1,095,863 | 12.7% | 23.3% |
| Multan | 973,420 | 11.3% | 22.2% |
| Islamabad | 943,874 | 11.0% | 24.8% |

Lahore is the biggest region and the lowest-margin one — it buys
the most Electronics and takes the deepest discounts — while
Islamabad, a much smaller region, keeps the highest margin. The
home city is the volume market, not the profit market. Rawalpindi
is the fastest-growing region: PKR 481,839 in H1 to PKR 972,886
in H2 (+101.9%).

## Channel mix (first half vs second half)

| Channel | H1 revenue (PKR) | H1 share | H2 revenue (PKR) | H2 share | H1→H2 |
|---|---|---|---|---|---|
| Online | 960,056 | 23.7% | 1,511,171 | 33.2% | +57.4% |
| Store | 2,460,985 | 60.7% | 2,187,564 | 48.1% | −11.1% |
| WhatsApp | 632,155 | 15.6% | 847,744 | 18.6% | +34.1% |

Online is the recovery driver: its share of revenue rose from
23.7% to 33.2%, and its conversion recovered from 1.6% in August
to 5.0% in December. Store is still the biggest single channel —
the story is a shift, not a collapse.

## Three decisions

1. **Put the next rupee of stock and ads behind Online and the
   Lahore Online push, not the shop floor.** Online grew +57.4%
   from H1 to H2 (PKR 960,056 to PKR 1,511,171), and the region
   that travelled with it grew too — Rawalpindi added PKR 491,047
   (+101.9%); Store's share fell from 60.7% to 48.1% over the same
   period.
2. **Never let one courier be a single point of failure again.**
   August cost PKR 282,681 of revenue in a single month (−39.1%)
   while Online managed only 2 orders, and September stayed soft
   at PKR 689,714 because the flood-delayed stock had not arrived.
3. **Sell more of what keeps the rupee — grow the high-margin
   regions and categories, not just Lahore.** Lahore is 48.0% of
   revenue at 21.6% margin, while Islamabad keeps 24.8% on
   PKR 943,874 of revenue; Electronics is 66.7% of revenue at
   18.0% margin, while Clothing keeps 37.9% — every PKR 100,000
   shifted from Electronics to Clothing earns about PKR 19,980
   more profit.

## What needs watching

- **August 2026: revenue −39.1% MoM** — Online conversion 1.6% on
  125 sessions, only 2 Online orders (courier disruption).
- **September 2026: still soft at PKR 689,714 (−7.0% vs target)** —
  flood-delayed stock.
- **December: biggest month (PKR 960,199) but margin 20.6%, the
  year's lowest** — the winter sale was Electronics-heavy.
- **December missed its revenue target by PKR 8,001** (PKR 960,199
  vs PKR 968,200) — effectively exactly on plan.
- **December returned nothing — 0 lines**, the cleanest month of
  the year for returns.
- **Lowest-margin month: December 2026 at 20.6% margin.**
- **Returns ran at 2.3% of gross sales for the year** (PKR 204,189
  of PKR 8,803,864).
- **Repeat rate reached 66% in December, up from 0% in January.**

## Same logic, four ways — and they must agree

The headline numbers exist in four forms: the sale-line CSVs, the
SQL database, the workbook's formulas, and the report PDF (plus a
fifth, the Tableau workbook's calculated fields). `src/checks.py`
recomputes all of them from the raw files independently and
compares them — a mistake in any one shows up as a failure —
including an independent re-implementation of the monthly KPIs,
the RAG rules, the channel conversion and the story rules (dip
month, recovery driver, counter-intuitive finding) that must
reproduce the database row for row. The workbook's formulas were
also recalculated in LibreOffice: every total matches the
recompute exactly, including the `_xlfn.`-prefixed MAXIFS/MINIFS/
AGGREGATE lookups, with zero error values. The .twb is validated
as well-formed XML with the right worksheets, dashboard, data
connection, columns and KPI figures — but it has not been opened
in Tableau Desktop on this machine, and the build guide says so.

## Reproduce it (2 minutes)

```bash
pip install -r requirements.txt
python3 src/generate_data.py   # 4 SAMPLE files -> data/raw/
python3 src/load_data.py       # staging -> star schema -> data/processed/ravi.db
python3 src/analyze.py         # headline numbers + the story -> outputs/summary.json
python3 src/build_charts.py    # 3 charts -> outputs/
python3 src/build_workbook.py  # outputs/sales_dashboard_SAMPLE.xlsx
python3 src/build_report.py    # outputs/sales_dashboard_SAMPLE.pdf (3 pages)
python3 src/build_tableau.py   # tableau/sales_dashboard.twb
python3 src/checks.py          # verification suite — expect all passing
```

The check suite shells out to LibreOffice (`soffice`) for the workbook
recalc and to `pdfinfo`/`pdftotext` for the PDF checks — install those
first, or those checks fail instead of passing.

To reuse it for a real client: put their daily sales export in
place of the demo file (same column names, or update
`data/schema.sql` to their names), add their channel sessions to
`monthly_channels.csv`, set their targets in
`monthly_targets.csv`, and re-run steps 2–8 — the story, the
workbook, the PDF and the Tableau workbook rebuild themselves from
the new lines, and the 6 calculated fields in
`tableau/calculated_fields.md` stay with the client for the
Tableau build. The `.db` file is never committed; it rebuilds
from the scripts.
