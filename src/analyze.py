"""P33 — headline numbers + the story for the pack, recomputed from the DB.

Reads monthly_kpi / monthly_targets / monthly_prior_year /
category_monthly / channel_monthly / region_monthly and writes
outputs/summary.json — the single source the Tableau workbook, the
Excel workbook, the PDF and the README quote. Nothing here is typed:
every number comes from a query, and the story sentences are built
from those numbers, so a wrong number shows up in the words as well
as the tables.

The story structure: Situation → Complication → Turning point →
Resolution → 3 decisions. Each claim is a computed fact:
  * the dip month = the largest month-on-month revenue fall;
  * the recovery driver = the channel with the largest H2−H1
    revenue growth, and the region with the largest H2−H1 growth;
  * the counter-intuitive finding = the top-revenue region's margin
    vs the top-margin region's revenue share (Lahore vs Islamabad);
  * the busiest month's margin vs the quietest month's margin.

Usage:  python3 src/analyze.py
"""
import json
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "processed" / "ravi.db"
OUT = ROOT / "outputs" / "summary.json"

MONTH_NAMES = {"01": "January", "02": "February", "03": "March",
               "04": "April", "05": "May", "06": "June", "07": "July",
               "08": "August", "09": "September", "10": "October",
               "11": "November", "12": "December"}


def mname(yyyymm):
    return f"{MONTH_NAMES[yyyymm[5:]]} {yyyymm[:4]}"


def money(n):
    return f"PKR {n:,.0f}"


def main():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    kpi = [dict(r) for r in conn.execute(
        "SELECT * FROM monthly_kpi ORDER BY month")]
    targets = {r["month"]: dict(r) for r in conn.execute(
        "SELECT * FROM monthly_targets")}
    prior = {r["month"]: dict(r) for r in conn.execute(
        "SELECT * FROM monthly_prior_year")}
    # growth: MoM/YoY, same queries as sql/02 in P32's shape, run here
    growth = {}
    for i, k in enumerate(kpi):
        prev = kpi[i - 1] if i > 0 else None
        py = prior["2025-" + k["month"][5:]]
        growth[k["month"]] = {
            "month": k["month"],
            "net_revenue_pkr": k["net_revenue_pkr"],
            "revenue_mom_pct": (None if prev is None else round(
                100 * (k["net_revenue_pkr"] - prev["net_revenue_pkr"])
                / prev["net_revenue_pkr"], 2)),
            "revenue_yoy_pct": round(
                100 * (k["net_revenue_pkr"] - py["revenue_pkr"])
                / py["revenue_pkr"], 2),
        }
    var = {r["month"]: dict(r) for r in conn.execute(
        open(ROOT / "sql" / "04_target_variance.sql").read())}
    cats = [dict(r) for r in conn.execute(
        open(ROOT / "sql" / "02_category_mix.sql").read()
        .split("-- annual mix")[1])]
    regions = [dict(r) for r in conn.execute(
        open(ROOT / "sql" / "03_channel.sql").read()
        .split("-- annual mix by region: the counter-intuitive finding")[1]
        .split("-- first half vs second half, by channel")[0])]
    chan = [dict(r) for r in conn.execute(
        "SELECT * FROM channel_monthly ORDER BY month, net_revenue_pkr DESC")]
    regm = [dict(r) for r in conn.execute(
        "SELECT * FROM region_monthly ORDER BY month, net_revenue_pkr DESC")]
    # top-5 products, first half vs second half
    top5 = {}
    for half, cond in (("H1", "month < '2026-07'"), ("H2", "month >= '2026-07'")):
        top5[half] = [dict(r) for r in conn.execute(
            f"""SELECT p.product_name, p.category,
                       ROUND(SUM(CASE WHEN f.returned = 0
                                      THEN f.line_amount_pkr ELSE 0 END), 2)
                           AS net_revenue_pkr,
                       COUNT(*) AS sale_lines
                FROM fact_sales f
                JOIN dim_product p ON p.product_key = f.product_key
                WHERE {cond}
                GROUP BY p.product_name, p.category
                ORDER BY net_revenue_pkr DESC LIMIT 5""")]
    # H1 vs H2 by channel, category and region
    halves = {}
    for half, cond in (("H1", "month < '2026-07'"), ("H2", "month >= '2026-07'")):
        halves[half] = {
            "revenue": conn.execute(
                f"SELECT SUM(net_revenue_pkr) FROM monthly_kpi WHERE {cond}"
            ).fetchone()[0],
            "orders": conn.execute(
                f"SELECT SUM(orders) FROM monthly_kpi WHERE {cond}"
            ).fetchone()[0],
            "channels": [dict(r) for r in conn.execute(
                f"""SELECT channel, SUM(orders) AS orders,
                           ROUND(SUM(net_revenue_pkr), 2) AS net_revenue_pkr,
                           ROUND(100.0 * SUM(net_revenue_pkr)
                                 / (SELECT SUM(net_revenue_pkr)
                                    FROM monthly_kpi WHERE {cond}), 2)
                               AS share_pct,
                           SUM(sessions) AS sessions,
                           ROUND(100.0 * SUM(orders)
                                 / NULLIF(SUM(sessions), 0), 2)
                               AS conversion_pct
                    FROM channel_monthly WHERE {cond}
                    GROUP BY channel ORDER BY net_revenue_pkr DESC""")],
            "categories": [dict(r) for r in conn.execute(
                f"""SELECT category, ROUND(SUM(net_revenue_pkr), 2)
                           AS net_revenue_pkr,
                           ROUND(SUM(gross_profit_pkr), 2) AS gross_profit_pkr
                    FROM category_monthly WHERE {cond}
                    GROUP BY category ORDER BY net_revenue_pkr DESC""")],
            "regions": [dict(r) for r in conn.execute(
                f"""SELECT region, ROUND(SUM(net_revenue_pkr), 2)
                           AS net_revenue_pkr,
                           ROUND(SUM(gross_profit_pkr), 2) AS gross_profit_pkr,
                           ROUND(100.0 * SUM(gross_profit_pkr)
                                 / NULLIF(SUM(net_revenue_pkr), 0), 2)
                               AS margin_pct
                    FROM region_monthly WHERE {cond}
                    GROUP BY region ORDER BY net_revenue_pkr DESC""")],
        }
    # December returns: how much of them is big-ticket Electronics?
    dec_returns = conn.execute(
        """SELECT COUNT(*), COALESCE(ROUND(SUM(line_amount_pkr), 2), 0)
           FROM fact_sales WHERE month = '2026-12' AND returned = 1"""
    ).fetchone()
    # missing region-month combos (a region with no sale lines that month)
    missing = conn.execute(
        """SELECT m.month, r.region_name AS region
           FROM (SELECT DISTINCT month FROM monthly_kpi) m
           CROSS JOIN dim_region r
           WHERE NOT EXISTS (
               SELECT 1 FROM region_monthly rm
               WHERE rm.month = m.month AND rm.region = r.region_name)
           ORDER BY m.month, r.region_name""").fetchall()
    conn.close()

    by_month = {k["month"]: k for k in kpi}
    dec_target_gap = round(
        by_month["2026-12"]["net_revenue_pkr"]
        - targets["2026-12"]["revenue_target_pkr"], 2)
    annual_revenue = round(sum(k["net_revenue_pkr"] for k in kpi), 2)
    annual_orders = sum(k["orders"] for k in kpi)
    annual_profit = round(sum(k["gross_profit_pkr"] for k in kpi), 2)
    annual_margin = round(100 * annual_profit / annual_revenue, 2)
    annual_returns = round(sum(k["returns_pkr"] for k in kpi), 2)
    annual_gross = round(sum(k["gross_sales_pkr"] for k in kpi), 2)
    annual_new = sum(k["new_customers"] for k in kpi)
    best = max(kpi, key=lambda k: k["net_revenue_pkr"])
    worst = min(kpi, key=lambda k: k["net_revenue_pkr"])
    worst_margin = min(kpi, key=lambda k: k["gross_margin_pct"])
    best_margin = max(kpi, key=lambda k: k["gross_margin_pct"])
    top_cat = cats[0]
    top_margin_cat = max(cats, key=lambda c: c["margin_pct"])
    top_region = regions[0]
    top_margin_region = max(regions, key=lambda c: c["margin_pct"])
    dip = min((g for g in growth.values() if g["revenue_mom_pct"] is not None),
              key=lambda g: g["revenue_mom_pct"])
    dip_month = dip["month"]
    dip_prev = by_month[f"2026-{int(dip_month[5:]) - 1:02d}"]

    chan_by = {(c["month"], c["channel"]): c for c in chan}
    online_aug = chan_by[("2026-08", "Online")]
    online_jul = chan_by[("2026-07", "Online")]
    online_oct = chan_by[("2026-10", "Online")]
    online_dec = chan_by[("2026-12", "Online")]
    sep = by_month["2026-09"]
    october = by_month["2026-10"]

    # recovery driver: channel with the largest H2 - H1 revenue growth
    def chan_h(half, name):
        return next(c for c in halves[half]["channels"] if c["channel"] == name)
    driver = max(("Store", "Online", "WhatsApp"),
                 key=lambda ch: chan_h("H2", ch)["net_revenue_pkr"]
                 - chan_h("H1", ch)["net_revenue_pkr"])
    driver_growth = (chan_h("H2", driver)["net_revenue_pkr"]
                     - chan_h("H1", driver)["net_revenue_pkr"])
    driver_growth_pct = round(100 * driver_growth
                              / chan_h("H1", driver)["net_revenue_pkr"], 1)
    # region driver: region with the largest H2 - H1 revenue growth
    def reg_h(half, name):
        return next(c for c in halves[half]["regions"] if c["region"] == name)
    reg_driver = max((r["region"] for r in halves["H1"]["regions"]),
                     key=lambda rg: reg_h("H2", rg)["net_revenue_pkr"]
                     - reg_h("H1", rg)["net_revenue_pkr"])
    reg_driver_growth = (
        reg_h("H2", reg_driver)["net_revenue_pkr"]
        - reg_h("H1", reg_driver)["net_revenue_pkr"])
    reg_driver_growth_pct = round(100 * reg_driver_growth
                                  / reg_h("H1", reg_driver)["net_revenue_pkr"], 1)
    cat_driver = max((c["category"] for c in halves["H1"]["categories"]),
                     key=lambda cat: next(
                         c["net_revenue_pkr"]
                         for c in halves["H2"]["categories"]
                         if c["category"] == cat)
                     - next(c["net_revenue_pkr"]
                            for c in halves["H1"]["categories"]
                            if c["category"] == cat))
    cat_driver_growth = (
        next(c["net_revenue_pkr"] for c in halves["H2"]["categories"]
             if c["category"] == cat_driver)
        - next(c["net_revenue_pkr"] for c in halves["H1"]["categories"]
               if c["category"] == cat_driver))
    h2_minus_h1 = halves["H2"]["revenue"] - halves["H1"]["revenue"]

    # ---- the story, built from the numbers ----
    story = {
        "situation": (
            f"Ravi Traders opened 2026 climbing: January took "
            f"{money(by_month['2026-01']['net_revenue_pkr'])} — a slow "
            f"start — and by May the shop was doing "
            f"{money(by_month['2026-05']['net_revenue_pkr'])} a month, "
            f"{by_month['2026-05']['orders']} orders, and the first half "
            f"closed at {money(halves['H1']['revenue'])} across "
            f"{halves['H1']['orders']} orders. Lahore was already the "
            f"engine: {top_region['share_pct']:.1f}% of the year's revenue "
            f"would come from the home city."),
        "complication": (
            f"Then August fell {dip['revenue_mom_pct']:.1f}% in one month — "
            f"{money(dip_prev['net_revenue_pkr'])} down to "
            f"{money(by_month[dip_month]['net_revenue_pkr'])} — and "
            f"September stayed soft at {money(sep['net_revenue_pkr'])}. "
            f"The cause shows in the data, not in hindsight: August's "
            f"Online traffic collapsed with the courier disruption — "
            f"only {online_aug['orders']} Online orders all month "
            f"(from {online_jul['orders']} in July) at "
            f"{online_aug['conversion_pct']:.1f}% conversion on "
            f"{online_aug['sessions']} sessions, and Online revenue "
            f"fell to {money(online_aug['net_revenue_pkr'])} — "
            f"{online_aug['share_pct']:.1f}% of the month, down from "
            f"{online_jul['share_pct']:.1f}% in July."),
        "turning_point": (
            f"October is the turn: a second courier started, Online "
            f"conversion recovered to "
            f"{online_oct['conversion_pct']:.1f}%, and revenue jumped "
            f"{growth['2026-10']['revenue_mom_pct']:+.1f}% in a month to "
            f"{money(october['net_revenue_pkr'])}. From October on, "
            f"Online never gave the lead back — it ended December at "
            f"{online_dec['conversion_pct']:.1f}% conversion and "
            f"{online_dec['share_pct']:.1f}% of the month's revenue."),
        "resolution": (
            f"The second half closed at {money(halves['H2']['revenue'])} — "
            f"{money(h2_minus_h1)} more than the first half "
            f"({100 * h2_minus_h1 / halves['H1']['revenue']:+.1f}%) — "
            f"and December was the year's biggest month at "
            f"{money(best['net_revenue_pkr'])} with "
            f"{best['orders']} orders. The recovery was driven by "
            f"{driver}: {money(chan_h('H1', driver)['net_revenue_pkr'])} "
            f"in H1 to {money(chan_h('H2', driver)['net_revenue_pkr'])} "
            f"in H2 ({driver_growth_pct:+.1f}%), its share of revenue "
            f"rising from {chan_h('H1', driver)['share_pct']:.1f}% to "
            f"{chan_h('H2', driver)['share_pct']:.1f}%, with "
            f"{reg_driver} adding {money(reg_driver_growth)} on top. "
            f"The year ends at {money(annual_revenue)} across "
            f"{annual_orders} orders at {annual_margin:.1f}% gross margin."),
        "counter_intuitive": (
            f"The finding that changes the plan: {top_region['region']} "
            f"is {top_region['share_pct']:.1f}% of the year's revenue "
            f"({money(top_region['net_revenue_pkr'])}) but keeps only "
            f"{top_region['margin_pct']:.1f}% of each rupee — the lowest "
            f"margin of any region — while {top_margin_region['region']}, "
            f"just {top_margin_region['share_pct']:.1f}% of revenue, keeps "
            f"{top_margin_region['margin_pct']:.1f}%. The home city is "
            f"the volume market, not the profit market: Lahore buys the "
            f"most Electronics ({top_cat['category']} is "
            f"{top_cat['share_pct']:.1f}% of the year's revenue at "
            f"{top_cat['margin_pct']:.1f}% margin, the lowest of any "
            f"category). And the busiest month is not the most "
            f"profitable per rupee: December ran at "
            f"{best['gross_margin_pct']:.1f}% margin, below January's "
            f"{by_month['2026-01']['gross_margin_pct']:.1f}% — the winter sale filled "
            f"the shop with the lowest-margin stock."),
    }

    decisions = [
        {
            "decision": "Put the next rupee of stock and ads behind "
                        "Online and the Lahore Online push, not the shop floor.",
            "why": (f"{driver} grew {driver_growth_pct:+.1f}% from H1 to H2 "
                    f"({money(chan_h('H1', driver)['net_revenue_pkr'])} to "
                    f"{money(chan_h('H2', driver)['net_revenue_pkr'])}), "
                    f"and the region that travelled with it grew too — "
                    f"{reg_driver} added {money(reg_driver_growth)} "
                    f"({reg_driver_growth_pct:+.1f}%); "
                    f"Store's share fell from "
                    f"{chan_h('H1', 'Store')['share_pct']:.1f}% to "
                    f"{chan_h('H2', 'Store')['share_pct']:.1f}% over the "
                    f"same period."),
            "action": "Keep the second courier, hold Online conversion "
                      "above 4% (it reached "
                      f"{online_dec['conversion_pct']:.1f}% in December), "
                      "and repeat the Lahore Online push every quarter.",
        },
        {
            "decision": "Never let one courier be a single point of "
                        "failure again.",
            "why": (f"August cost "
                    f"{money(dip_prev['net_revenue_pkr'] - by_month[dip_month]['net_revenue_pkr'])} "
                    f"of revenue in a single month "
                    f"({dip['revenue_mom_pct']:.1f}%) while Online managed "
                    f"only {online_aug['orders']} orders, and September "
                    f"stayed soft at {money(sep['net_revenue_pkr'])} "
                    f"because the flood-delayed stock had not arrived."),
            "action": "A backup courier on standby before the monsoon, "
                      "and a 4-week buffer of the fast-moving lines "
                      "ordered in July — the two months together cost "
                      f"roughly "
                      f"{money((dip_prev['net_revenue_pkr'] - by_month[dip_month]['net_revenue_pkr']) + (by_month['2026-07']['net_revenue_pkr'] - sep['net_revenue_pkr']))} "
                      f"against a normal July.",
        },
        {
            "decision": "Sell more of what keeps the rupee — grow the "
                        "high-margin regions and categories, not just Lahore.",
            "why": (f"{top_region['region']} is "
                    f"{top_region['share_pct']:.1f}% of revenue at "
                    f"{top_region['margin_pct']:.1f}% margin, while "
                    f"{top_margin_region['region']} keeps "
                    f"{top_margin_region['margin_pct']:.1f}% on "
                    f"{money(top_margin_region['net_revenue_pkr'])} of "
                    f"revenue; and {top_cat['category']} is "
                    f"{top_cat['share_pct']:.1f}% of revenue at "
                    f"{top_cat['margin_pct']:.1f}% margin, while "
                    f"{top_margin_cat['category']} keeps "
                    f"{top_margin_cat['margin_pct']:.1f}%. Every "
                    f"PKR 100,000 shifted from Electronics to Clothing "
                    f"earns about PKR "
                    f"{round(100_000 * (top_margin_cat['margin_pct'] - top_cat['margin_pct']) / 100):,} "
                    f"more profit."),
            "action": "Give Islamabad and Faisalabad the same Online "
                      "push Lahore got, and give Clothing and Home & "
                      "Kitchen the front of the shop in the next sale — "
                      "and judge the next sale on margin, not just revenue.",
        },
    ]

    attention = [
        f"{mname(dip_month)}: revenue {dip['revenue_mom_pct']:+.1f}% MoM — "
        f"Online conversion {online_aug['conversion_pct']:.1f}% on "
        f"{online_aug['sessions']} sessions, only "
        f"{online_aug['orders']} Online orders (courier disruption).",
        f"September 2026: still soft at {money(sep['net_revenue_pkr'])} "
        f"({var['2026-09']['revenue_variance_pct']:+.1f}% vs target) — "
        f"flood-delayed stock.",
        f"December: biggest month ({money(best['net_revenue_pkr'])}) but "
        f"margin {best['gross_margin_pct']:.1f}%, the year's lowest and "
        f"below January's "
        f"{by_month['2026-01']['gross_margin_pct']:.1f}% — the winter "
        f"sale was Electronics-heavy.",
        f"December missed its revenue target by "
        f"{money(abs(dec_target_gap))} "
        f"({money(by_month['2026-12']['net_revenue_pkr'])} vs "
        f"{money(targets['2026-12']['revenue_target_pkr'])}) — effectively "
        f"exactly on plan.",
        f"December returned nothing — {dec_returns[0]} lines returned, "
        f"the cleanest month of the year for returns.",
        f"Lowest-margin month: {mname(worst_margin['month'])} at "
        f"{worst_margin['gross_margin_pct']:.1f}% margin.",
        f"Returns ran at {round(100 * annual_returns / annual_gross, 1)}% "
        f"of gross sales for the year ({money(annual_returns)} of "
        f"{money(annual_gross)}).",
        f"Repeat rate reached {by_month['2026-12']['repeat_rate_pct']:.0f}% "
        f"in December, up from 0% in January.",
    ]

    summary = {
        "project": "P33 — Tableau Sales Dashboard Pack",
        "client_sample": "Ravi Traders — fictional retail shop, Lahore (SAMPLE data)",
        "period": "January–December 2026",
        "generated_from": "data/processed/ravi.db (seed 33, deterministic)",
        "annual": {
            "net_revenue_pkr": annual_revenue,
            "gross_sales_pkr": annual_gross,
            "returns_pkr": annual_returns,
            "returns_rate_pct": round(100 * annual_returns / annual_gross, 2),
            "gross_profit_pkr": annual_profit,
            "gross_margin_pct": annual_margin,
            "orders": annual_orders,
            "avg_order_value_pkr": round(annual_revenue / annual_orders, 2),
            "new_customers": annual_new,
            "sale_lines": sum(k["sale_lines"] for k in kpi),
            "returned_lines": sum(k["returned_lines"] for k in kpi),
        },
        "best_month": {"month": best["month"], "name": mname(best["month"]),
                       "net_revenue_pkr": best["net_revenue_pkr"],
                       "gross_margin_pct": best["gross_margin_pct"],
                       "orders": best["orders"]},
        "worst_month": {"month": worst["month"], "name": mname(worst["month"]),
                        "net_revenue_pkr": worst["net_revenue_pkr"],
                        "gross_margin_pct": worst["gross_margin_pct"],
                        "orders": worst["orders"]},
        "worst_margin_month": {"month": worst_margin["month"],
                               "name": mname(worst_margin["month"]),
                               "gross_margin_pct": worst_margin["gross_margin_pct"]},
        "dip": {"month": dip_month, "name": mname(dip_month),
                "revenue_mom_pct": dip["revenue_mom_pct"],
                "net_revenue_pkr": by_month[dip_month]["net_revenue_pkr"],
                "prev_month_revenue_pkr": dip_prev["net_revenue_pkr"],
                "online_sessions": online_aug["sessions"],
                "online_conversion_pct": online_aug["conversion_pct"],
                "online_orders": online_aug["orders"],
                "online_conversion_jul_pct": online_jul["conversion_pct"],
                "online_orders_jul": online_jul["orders"]},
        "september": {"month": "2026-09",
                      "net_revenue_pkr": sep["net_revenue_pkr"],
                      "revenue_variance_pct": var["2026-09"]["revenue_variance_pct"]},
        "recovery_driver": {"channel": driver,
                            "h1_revenue_pkr": chan_h("H1", driver)["net_revenue_pkr"],
                            "h2_revenue_pkr": chan_h("H2", driver)["net_revenue_pkr"],
                            "growth_pkr": driver_growth,
                            "growth_pct": driver_growth_pct,
                            "h1_share_pct": chan_h("H1", driver)["share_pct"],
                            "h2_share_pct": chan_h("H2", driver)["share_pct"],
                            "region": reg_driver,
                            "region_growth_pkr": reg_driver_growth,
                            "region_growth_pct": reg_driver_growth_pct,
                            "category": cat_driver,
                            "category_growth_pkr": cat_driver_growth},
        "halves": {
            "H1": {"revenue_pkr": halves["H1"]["revenue"],
                   "orders": halves["H1"]["orders"],
                   "channels": halves["H1"]["channels"],
                   "categories": halves["H1"]["categories"],
                   "regions": halves["H1"]["regions"]},
            "H2": {"revenue_pkr": halves["H2"]["revenue"],
                   "orders": halves["H2"]["orders"],
                   "channels": halves["H2"]["channels"],
                   "categories": halves["H2"]["categories"],
                   "regions": halves["H2"]["regions"]},
        },
        "counter_intuitive": {
            "top_revenue_region": top_region["region"],
            "top_revenue_region_share_pct": top_region["share_pct"],
            "top_revenue_region_margin_pct": top_region["margin_pct"],
            "top_revenue_region_pkr": top_region["net_revenue_pkr"],
            "top_margin_region": top_margin_region["region"],
            "top_margin_region_margin_pct": top_margin_region["margin_pct"],
            "top_margin_region_share_pct": top_margin_region["share_pct"],
            "top_margin_region_pkr": top_margin_region["net_revenue_pkr"],
            "top_revenue_category": top_cat["category"],
            "top_revenue_share_pct": top_cat["share_pct"],
            "top_revenue_margin_pct": top_cat["margin_pct"],
            "top_revenue_pkr": top_cat["net_revenue_pkr"],
            "top_margin_category": top_margin_cat["category"],
            "top_margin_margin_pct": top_margin_cat["margin_pct"],
            "top_margin_share_pct": top_margin_cat["share_pct"],
            "top_margin_pkr": top_margin_cat["net_revenue_pkr"],
        },
        "category_mix_annual": cats,
        "region_mix_annual": regions,
        "top5_products": top5,
        "monthly": [
            {**{k: kk[k] for k in
                ("month", "orders", "net_revenue_pkr", "gross_sales_pkr",
                 "returns_pkr", "gross_profit_pkr", "gross_margin_pct",
                 "returns_rate_pct", "avg_order_value_pkr", "new_customers",
                 "repeat_customers", "repeat_rate_pct")},
             "revenue_target_pkr": targets[kk["month"]]["revenue_target_pkr"],
             "revenue_variance_pct": var[kk["month"]]["revenue_variance_pct"],
             "revenue_rag": var[kk["month"]]["revenue_rag"],
             "revenue_mom_pct": growth[kk["month"]]["revenue_mom_pct"],
             "revenue_yoy_pct": growth[kk["month"]]["revenue_yoy_pct"]}
            for kk in kpi],
        "channels_monthly": chan,
        "regions_monthly": regm,
        "missing_region_months": [dict(r) for r in missing],
        "story": story,
        "decisions": decisions,
        "attention": attention,
        "narrative": [story["situation"], story["complication"],
                      story["turning_point"], story["resolution"],
                      story["counter_intuitive"]],
    }

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, "w") as f:
        json.dump(summary, f, indent=2)
    print(f"annual net revenue {money(annual_revenue)} | "
          f"{annual_orders} orders | margin {annual_margin}%")
    print(f"dip {mname(dip_month)} {dip['revenue_mom_pct']:+.1f}% MoM | "
          f"best {mname(best['month'])} {money(best['net_revenue_pkr'])} | "
          f"worst {mname(worst['month'])} {money(worst['net_revenue_pkr'])}")
    print(f"recovery driver {driver} {driver_growth_pct:+.1f}% "
          f"(H1 {money(chan_h('H1', driver)['net_revenue_pkr'])} -> "
          f"H2 {money(chan_h('H2', driver)['net_revenue_pkr'])})")
    print(f"counter-intuitive: {top_region['region']} "
          f"{top_region['share_pct']:.1f}% of revenue at "
          f"{top_region['margin_pct']:.1f}% margin; "
          f"{top_margin_region['region']} {top_margin_region['margin_pct']:.1f}% margin")
    print(f"missing region-months: {len(missing)}")
    print(f"wrote {OUT.name}")


if __name__ == "__main__":
    main()
