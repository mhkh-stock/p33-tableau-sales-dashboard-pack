# P33 — Package Note (Fiverr-ready)

**Gig title:** I will build your sales dashboard in Tableau — ready to present, with Excel twin and PDF report

**What the client gets:** a sales dashboard they can open in a
meeting and present — a Tableau workbook with three worksheets
(monthly revenue trend, category mix, channel & region comparison)
and one dashboard page with a KPI text zone, plus an Excel twin
with the same figures as live formulas and a 3-page report PDF
that tells the year's story in five beats (Situation, Complication,
Turning point, Resolution, the finding that changes the plan) with
three decisions, each with the figures that justify it. Under it:
a SQLite star-schema database built from their daily sales lines
(plus their channel sessions, so conversion is computed, not
typed, and a region on every order, so the region story is in the
model), the SQL that defines every KPI and every story rule
(monthly KPI table, category mix, channel + region story with
conversion, target variance with RAG, top products), a live-formula
Excel dashboard workbook (Dashboard with MAXIFS / MINIFS /
AGGREGATE lookups + embedded charts, monthly detail, category &
margin, channels & regions, data dictionary), the three charts, the
data-quality checks as code, and a Tableau build guide with the 6
calculated fields and a verification table so the dashboard
refreshes itself every month. Delivered as a GitHub repo they can
re-run themselves on the next month's sales.

**Honest note (in the repo, stated plainly):** this is a sample
delivery on synthetic data — a fictional retail shop in Lahore,
681 sale lines, 399 orders, 110 customers, Jan–Dec 2026, annual
net revenue PKR 8,599,675 at 22.3% gross margin. The skill and the
method are real, the business is not. The story is not asserted —
each beat is a computed fact: the dip is the largest month-on-month
fall (August, −39.1%), the recovery driver is the channel with the
largest H2−H1 growth (Online, +57.4%), and the finding is the
top-revenue region's margin against the top-margin region's share
(Lahore 48.0% of revenue at 21.6% margin vs Islamabad at 24.8%).
The pack never invents a sale, a session or a customer — a missing
month is shown as missing, not filled (August 2026, Multan: no sale
lines, shown as 0) — and the December figures are reported honestly
even when they are awkward (the biggest month missed its target by
PKR 8,001, and its margin was the year's lowest at 20.6%). The
Tableau workbook is a generated template: it parses as valid
Tableau workbook XML with the right worksheets, dashboard,
connection and figures, and the build guide gives the open-and-
verify steps — it has not been opened in Tableau Desktop on the
build machine, and the repo says so.

## Tiers (Hashir's band)

| Tier | Price | Delivery | Includes |
|---|---|---|---|
| Basic | $20 | 2 days | The dashboard as a live-formula Excel workbook + the 3-page report PDF, with the three charts |
| Standard | $65 | 4 days | Everything in Basic + the Tableau workbook (3 worksheets + 1 dashboard with KPI text, 6 calculated fields, build guide with verification table), the SQLite database built from their daily sales lines and channel sessions (star schema with region dimension), the SQL query pack (monthly KPI table, category mix, channel + region story, target variance with RAG, top products), the full workbook (Dashboard + monthly detail + category & margin + channels & regions + data dictionary), the data-quality checks as code |
| Premium | $140 | 6 days | Everything in Standard + a second month's dashboard pack after they send the next month's sales — to show the dashboard updating, a 30-minute walkthrough call on the Tableau build (or a recorded walkthrough), 1 revision round |

**What's NOT included:** the client's sales data itself (this
service builds the pack from the sales export and channel sessions
they share — a sample month's file is enough to start); a live
Tableau Server / Tableau Cloud publish or scheduled refresh setup
on their tenant (this service gives them the workbook, calculated
fields and guide — publishing under their own account is a separate
setup step); a Tableau Desktop licence (Tableau Desktop is the
client's own install — the workbook opens in the free Tableau
Public trial or their licensed Desktop); changing their targets
for them (this service shows actual vs the targets they set and
says plainly when a target does not fit the mix — setting new
targets is their call); accounting or tax advice (this service
reports revenue, margin and returns as the sales lines state
them — the books stay with their accountant).

**Delivery time note:** counts from the day the client shares the
sales export (or a sample of it), their channel sessions and their
monthly targets, not from order placement.

**Proof this service works:** this repo's SAMPLE — 681 sale lines,
399 orders, 110 customers, Jan–Dec 2026, net revenue
PKR 8,599,675 (gross PKR 8,803,864 − returns PKR 204,189),
gross profit PKR 1,915,359 at 22.27% margin, December
PKR 960,199 (the year's biggest month, +7.1% MoM, +21.6% YoY,
missed its target by PKR 8,001), weakest August PKR 440,896,
August dip −39.1% MoM with Online conversion at 1.6% on 125
sessions and only 2 Online orders, H2 PKR 4,546,479 vs
H1 PKR 4,053,196 (+12.2%), Online PKR 960,056 → PKR 1,511,171
(+57.4%, share 23.7% → 33.2%), Lahore 48.0% of revenue at 21.6%
margin against Islamabad at 24.8%, Rawalpindi the fastest-growing
region (+101.9% H1→H2), Electronics 66.7% of revenue at 18.0%
margin against Clothing at 37.9%, revenue RAG 8 green / 2 amber /
2 red over the year, repeat rate climbed from 0% to 66%, a verified
3-page report PDF, a workbook whose formulas were recalculated in
LibreOffice with zero error values (including the
MAXIFS/MINIFS/AGGREGATE lookups), a Tableau workbook validated as
well-formed XML with the right worksheets, dashboard, connection
and KPI figures, and a full verification suite passing — plus
three decisions the owner can act on, each with its numbers.
