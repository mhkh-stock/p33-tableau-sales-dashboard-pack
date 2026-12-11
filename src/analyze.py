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
    vs the top-margin region's revenue share;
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
    months = [k["month"] for k in kpi]
    first_month, last_month = months[0], months[-1]
    split_month = months[len(months) // 2]
    # growth: MoM/YoY, same queries as sql/02 in P32's shape, run here
    growth = {}
    for i, k in enumerate(kpi):
        prev = kpi[i - 1] if i > 0 else None
        py = prior.get(f"{int(k['month'][:4]) - 1}-{k['month'][5:]}",
                       {"revenue_pkr": k["net_revenue_pkr"]})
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
    for half, cond in (("H1", f"month < '{split_month}'"), ("H2", f"month >= '{split_month}'")):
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
    for half, cond in (("H1", f"month < '{split_month}'"), ("H2", f"month >= '{split_month}'")):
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
    # last-month returns
    dec_returns = conn.execute(
        """SELECT COUNT(*), COALESCE(ROUND(SUM(line_amount_pkr), 2), 0)
           FROM fact_sales WHERE month = ? AND returned = 1""",
        (last_month,)).fetchone()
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
        by_month[last_month]["net_revenue_pkr"]
        - targets[last_month]["revenue_target_pkr"], 2)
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
    dip_i = months.index(dip_month)
    dip_prev = by_month[months[dip_i - 1]] if dip_i else by_month[dip_month]
    after_dip = by_month[months[min(dip_i + 1, len(months) - 1)]]
    turn_month = months[min(dip_i + 2, len(months) - 1)]
    turn = by_month[turn_month]

    chan_by = {(c["month"], c["channel"]): c for c in chan}
    all_channels = sorted({c["channel"] for c in chan})
    def chan_at(month, name):
        return chan_by.get((month, name),
                           {"month": month, "channel": name, "orders": 0,
                            "net_revenue_pkr": 0, "share_pct": 0,
                            "sessions": None, "conversion_pct": None})
    def conv_fall(ch):
        prev = chan_at(dip_prev["month"], ch)["conversion_pct"]
        cur = chan_at(dip_month, ch)["conversion_pct"]
        return (prev - cur) if prev is not None and cur is not None else -999
    dip_channel = max(all_channels, key=conv_fall)
    dip_chan = chan_at(dip_month, dip_channel)
    dip_chan_prev = chan_at(dip_prev["month"], dip_channel)
    driver_turn = chan_at(turn_month, dip_channel)
    # recovery driver: channel with the largest H2 - H1 revenue growth,
    # over every channel present in either half
    def chan_h(half, name):
        return next((c for c in halves[half]["channels"]
                     if c["channel"] == name),
                    {"channel": name, "orders": 0, "net_revenue_pkr": 0,
                     "share_pct": 0, "sessions": None,
                     "conversion_pct": None})
    driver = max(all_channels,
                 key=lambda ch: chan_h("H2", ch)["net_revenue_pkr"]
                 - chan_h("H1", ch)["net_revenue_pkr"])
    driver_growth = (chan_h("H2", driver)["net_revenue_pkr"]
                     - chan_h("H1", driver)["net_revenue_pkr"])
    driver_growth_pct = round(100 * driver_growth
                              / chan_h("H1", driver)["net_revenue_pkr"], 1) \
        if chan_h("H1", driver)["net_revenue_pkr"] else 0.0
    driver_last = chan_at(last_month, driver)
    # region driver: region with the largest H2 - H1 revenue growth
    all_regions = sorted({r["region"] for r in regm})
    def reg_h(half, name):
        return next((c for c in halves[half]["regions"]
                     if c["region"] == name),
                    {"region": name, "net_revenue_pkr": 0,
                     "gross_profit_pkr": 0, "margin_pct": 0})
    reg_driver = max(all_regions,
                     key=lambda rg: reg_h("H2", rg)["net_revenue_pkr"]
                     - reg_h("H1", rg)["net_revenue_pkr"])
    reg_driver_growth = (
        reg_h("H2", reg_driver)["net_revenue_pkr"]
        - reg_h("H1", reg_driver)["net_revenue_pkr"])
    reg_driver_growth_pct = round(100 * reg_driver_growth
                                  / reg_h("H1", reg_driver)["net_revenue_pkr"], 1) \
        if reg_h("H1", reg_driver)["net_revenue_pkr"] else 0.0
    all_cats = sorted({c["category"] for c in cats})
    def cat_h(half, name):
        return next((c for c in halves[half]["categories"]
                     if c["category"] == name),
                    {"category": name, "net_revenue_pkr": 0,
                     "gross_profit_pkr": 0})
    cat_driver = max(all_cats,
                     key=lambda cat: cat_h("H2", cat)["net_revenue_pkr"]
                     - cat_h("H1", cat)["net_revenue_pkr"])
    cat_driver_growth = (cat_h("H2", cat_driver)["net_revenue_pkr"]
                         - cat_h("H1", cat_driver)["net_revenue_pkr"])
    share_faller = min(all_channels,
                       key=lambda ch: chan_h("H2", ch)["share_pct"]
                       - chan_h("H1", ch)["share_pct"])
    h2_minus_h1 = halves["H2"]["revenue"] - halves["H1"]["revenue"]
    lowest_region_margin = min(r["margin_pct"] for r in regions)
    lowest_cat_margin = min(c["margin_pct"] for c in cats)

    # ---- the story, built from the numbers ----
    def conv(c):
        return (f"{c['conversion_pct']:.1f}%"
                if c.get("conversion_pct") is not None else "n/a")
    story = {
        "situation": (
            f"Ravi Traders opened {first_month[:4]} at "
            f"{money(by_month[first_month]['net_revenue_pkr'])} in "
            f"{mname(first_month).split()[0]}, and by "
            f"{mname(dip_prev['month']).split()[0]} the shop was doing "
            f"{money(dip_prev['net_revenue_pkr'])} a month, "
            f"{dip_prev['orders']} orders, and the first half "
            f"closed at {money(halves['H1']['revenue'])} across "
            f"{halves['H1']['orders']} orders. {top_region['region']} was "
            f"already the engine: {top_region['share_pct']:.1f}% of the "
            f"year's revenue would come from that region."),
        "complication": (
            f"Then {mname(dip_month).split()[0]} fell "
            f"{abs(dip['revenue_mom_pct']):.1f}% in one month — "
            f"{money(dip_prev['net_revenue_pkr'])} down to "
            f"{money(by_month[dip_month]['net_revenue_pkr'])} — and "
            f"{mname(after_dip['month']).split()[0]} stayed soft at "
            f"{money(after_dip['net_revenue_pkr'])}. The fall shows in "
            f"the data: {dip_channel} conversion fell to "
            f"{conv(dip_chan)} on {dip_chan['sessions']} sessions, only "
            f"{dip_chan['orders']} {dip_channel} orders all month (from "
            f"{dip_chan_prev['orders']} in "
            f"{mname(dip_prev['month']).split()[0]}), and {dip_channel} "
            f"revenue fell to {money(dip_chan['net_revenue_pkr'])} — "
            f"{dip_chan['share_pct']:.1f}% of the month, against "
            f"{dip_chan_prev['share_pct']:.1f}% before."),
        "turning_point": (
            f"{mname(turn_month).split()[0]} is the turn: {driver} "
            f"conversion was {conv(chan_at(turn_month, driver))}, and "
            f"revenue moved {growth[turn_month]['revenue_mom_pct']:+.1f}% "
            f"in a month to {money(turn['net_revenue_pkr'])}. From "
            f"{mname(turn_month).split()[0]} on, {driver} held its "
            f"second-half share — {chan_h('H2', driver)['share_pct']:.1f}% "
            f"of H2 revenue against "
            f"{chan_h('H1', driver)['share_pct']:.1f}% in H1 — ending "
            f"{mname(last_month).split()[0]} at {conv(driver_last)} "
            f"conversion and {driver_last['share_pct']:.1f}% of the "
            f"month's revenue."),
        "resolution": (
            f"The second half closed at {money(halves['H2']['revenue'])} — "
            f"{money(h2_minus_h1)} more than the first half "
            f"({100 * h2_minus_h1 / halves['H1']['revenue']:+.1f}%) — "
            f"and {mname(best['month']).split()[0]} was the year's "
            f"biggest month at {money(best['net_revenue_pkr'])} with "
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
            f"({money(top_region['net_revenue_pkr'])}) but keeps "
            f"{top_region['margin_pct']:.1f}% of each rupee"
            + (" — the lowest margin of any region —"
               if top_region["margin_pct"] == lowest_region_margin
               else " —")
            + f" while {top_margin_region['region']}, "
            f"just {top_margin_region['share_pct']:.1f}% of revenue, keeps "
            f"{top_margin_region['margin_pct']:.1f}%. "
            f"{top_cat['category']} is {top_cat['share_pct']:.1f}% of "
            f"the year's revenue at {top_cat['margin_pct']:.1f}% margin"
            + (", the lowest of any category"
               if top_cat["margin_pct"] == lowest_cat_margin else "")
            + f". And the busiest month is not the most profitable per "
            f"rupee: {mname(best['month']).split()[0]} ran at "
            f"{best['gross_margin_pct']:.1f}% margin, against "
            f"{mname(first_month).split()[0]}'s "
            f"{by_month[first_month]['gross_margin_pct']:.1f}%."),
    }

    decisions = [
        {
            "decision": f"Put the next rupee of stock and ads behind "
                        f"{driver} and the {reg_driver} push, not the "
                        f"shop floor alone.",
            "why": (f"{driver} grew {driver_growth_pct:+.1f}% from H1 to H2 "
                    f"({money(chan_h('H1', driver)['net_revenue_pkr'])} to "
                    f"{money(chan_h('H2', driver)['net_revenue_pkr'])}), "
                    f"and the region that travelled with it grew too — "
                    f"{reg_driver} added {money(reg_driver_growth)} "
                    f"({reg_driver_growth_pct:+.1f}%); "
                    f"{share_faller}'s share moved from "
                    f"{chan_h('H1', share_faller)['share_pct']:.1f}% to "
                    f"{chan_h('H2', share_faller)['share_pct']:.1f}% over "
                    f"the same period."),
            "action": f"Protect what {driver} depends on, hold {driver} "
                      f"conversion at its "
                      f"{mname(last_month).split()[0]} level "
                      f"({conv(driver_last)}), and repeat the "
                      f"{reg_driver} push every quarter.",
        },
        {
            "decision": "Never let one channel be a single point of "
                        "failure again.",
            "why": (f"{mname(dip_month).split()[0]} cost "
                    f"{money(dip_prev['net_revenue_pkr'] - by_month[dip_month]['net_revenue_pkr'])} "
                    f"of revenue in a single month "
                    f"({dip['revenue_mom_pct']:.1f}%) while {dip_channel} "
                    f"managed only {dip_chan['orders']} orders, and "
                    f"{mname(after_dip['month']).split()[0]} stayed soft "
                    f"at {money(after_dip['net_revenue_pkr'])}."),
            "action": f"A backup route for {dip_channel} on standby, and "
                      f"a buffer of {top_cat['category']} stock ordered "
                      f"before {mname(dip_month).split()[0]} — the two "
                      f"months together cost roughly "
                      f"{money((dip_prev['net_revenue_pkr'] - by_month[dip_month]['net_revenue_pkr']) + (dip_prev['net_revenue_pkr'] - after_dip['net_revenue_pkr']))} "
                      f"against a normal "
                      f"{mname(dip_prev['month']).split()[0]}.",
        },
        {
            "decision": "Sell more of what keeps the rupee — grow the "
                        "high-margin regions and categories, not just "
                        f"{top_region['region']}.",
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
                    f"PKR 100,000 shifted from {top_cat['category']} to "
                    f"{top_margin_cat['category']} earns about PKR "
                    f"{round(100_000 * (top_margin_cat['margin_pct'] - top_cat['margin_pct']) / 100):,} "
                    f"more profit."),
            "action": f"Give {top_margin_region['region']} the same "
                      f"{driver} push {top_region['region']} got, and "
                      f"give {top_margin_cat['category']} the front of "
                      f"the shop in the next sale — and judge the next "
                      f"sale on margin, not just revenue.",
        },
    ]

    attention = [
        f"{mname(dip_month)}: revenue {dip['revenue_mom_pct']:+.1f}% MoM — "
        f"{dip_channel} conversion {conv(dip_chan)} on "
        f"{dip_chan['sessions']} sessions, only {dip_chan['orders']} "
        f"{dip_channel} orders.",
        f"{mname(after_dip['month'])}: still soft at "
        f"{money(after_dip['net_revenue_pkr'])} "
        f"({var[after_dip['month']]['revenue_variance_pct']:+.1f}% vs "
        f"target).",
        f"{mname(best['month']).split()[0]}: biggest month "
        f"({money(best['net_revenue_pkr'])}) at "
        f"{best['gross_margin_pct']:.1f}% margin, against "
        f"{mname(first_month).split()[0]}'s "
        f"{by_month[first_month]['gross_margin_pct']:.1f}%.",
        f"{mname(last_month).split()[0]} vs its revenue target: "
        f"{money(by_month[last_month]['net_revenue_pkr'])} against "
        f"{money(targets[last_month]['revenue_target_pkr'])} "
        f"({money(abs(dec_target_gap))} "
        f"{'above' if dec_target_gap >= 0 else 'below'} plan).",
        f"{mname(last_month).split()[0]} returns: {dec_returns[0]} lines "
        f"returned ({money(dec_returns[1])}).",
        f"Lowest-margin month: {mname(worst_margin['month'])} at "
        f"{worst_margin['gross_margin_pct']:.1f}% margin.",
        f"Returns ran at {round(100 * annual_returns / annual_gross, 1)}% "
        f"of gross sales for the year ({money(annual_returns)} of "
        f"{money(annual_gross)}).",
        f"Repeat rate reached {by_month[last_month]['repeat_rate_pct']:.0f}% "
        f"in {mname(last_month).split()[0]}, from "
        f"{by_month[first_month]['repeat_rate_pct']:.0f}% in "
        f"{mname(first_month).split()[0]}.",
    ]

    summary = {
        "project": "P33 — Tableau Sales Dashboard Pack",
        "client_sample": "Ravi Traders — fictional retail shop, Lahore (SAMPLE data)",
        "period": f"{mname(first_month)}–{mname(last_month)}",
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
                "channel": dip_channel,
                "channel_sessions": dip_chan["sessions"],
                "channel_conversion_pct": dip_chan["conversion_pct"],
                "channel_orders": dip_chan["orders"],
                "channel_conversion_prev_pct": dip_chan_prev["conversion_pct"],
                "channel_orders_prev": dip_chan_prev["orders"]},
        "after_dip": {"month": after_dip["month"],
                      "name": mname(after_dip["month"]),
                      "net_revenue_pkr": after_dip["net_revenue_pkr"],
                      "revenue_variance_pct": var[after_dip["month"]]["revenue_variance_pct"]},
        "turning_point": {"month": turn_month, "name": mname(turn_month),
                          "net_revenue_pkr": turn["net_revenue_pkr"]},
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
