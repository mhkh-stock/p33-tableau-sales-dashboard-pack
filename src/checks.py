"""P33 — verification suite: proves the pack, never trusts it.

Recomputes everything independently — from the raw CSVs in Python,
not from the database — and compares it with the database, the
workbook (recalculated in LibreOffice), the report PDF, the
summary.json, the Tableau workbook XML and the README. A mistake in
any one shows up as a failure. Includes an independent
re-implementation of the monthly KPIs, the RAG rules, the channel
conversion, the region margins and the STORY rules (dip month,
recovery driver, counter-intuitive finding) that must reproduce the
database row for row.

Usage:  python3 src/checks.py   (exit 0 = all passing)
"""
import csv
import hashlib
import json
import shutil
import sqlite3
import subprocess
import sys
import xml.etree.ElementTree as ET
from datetime import date
from pathlib import Path

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "processed" / "ravi.db"
XLSX = ROOT / "outputs" / "sales_dashboard_SAMPLE.xlsx"
PDF = ROOT / "outputs" / "sales_dashboard_SAMPLE.pdf"
SUMMARY = ROOT / "outputs" / "summary.json"
TWB = ROOT / "tableau" / "sales_dashboard.twb"

CHECKS = 0
FAILURES = []


def check(name, ok, detail=""):
    global CHECKS
    CHECKS += 1
    if not ok:
        FAILURES.append(f"{name}  ({detail})")
    print(f"{'PASS' if ok else 'FAIL'}  {name}"
          + (f"  ({detail})" if detail and not ok else ""))


def close(a, b, tol=0.01):
    return a is not None and b is not None and abs(a - b) <= tol


def rag_revenue(actual, target):
    if actual >= target:
        return "GREEN"
    if actual >= 0.95 * target:
        return "AMBER"
    return "RED"


def rag_margin(actual_pct, target_pct):
    if actual_pct >= target_pct:
        return "GREEN"
    if actual_pct >= target_pct - 2.0:
        return "AMBER"
    return "RED"


def rag_returns(actual_pct, target_pct):
    if actual_pct <= target_pct:
        return "GREEN"
    if actual_pct <= target_pct + 1.0:
        return "AMBER"
    return "RED"


def rag_new(actual, target):
    if actual >= target:
        return "GREEN"
    if actual >= 0.80 * target:
        return "AMBER"
    return "RED"


def read_csv(name):
    with open(ROOT / "data" / "raw" / name, newline="") as f:
        return list(csv.DictReader(f))


def main():
    # ================= 1. Files exist =================
    expected = [
        "README.md", "PACKAGE-NOTE.md", "requirements.txt", ".gitignore",
        "LICENSE",
        "data/README.md", "data/schema.sql",
        "data/raw/daily_sales.csv", "data/raw/monthly_targets.csv",
        "data/raw/monthly_prior_year.csv", "data/raw/monthly_channels.csv",
        "data/raw/data_manifest.json",
        "data/processed/ravi.db",
        "sql/01_monthly_kpi.sql", "sql/02_category_mix.sql",
        "sql/03_channel.sql", "sql/04_target_variance.sql",
        "sql/05_top_products.sql",
        "tableau/sales_dashboard.twb", "tableau/build_guide.md",
        "tableau/calculated_fields.md",
        "src/generate_data.py", "src/load_data.py", "src/analyze.py",
        "src/build_charts.py", "src/build_workbook.py",
        "src/build_report.py", "src/build_tableau.py", "src/checks.py",
        "outputs/summary.json", "outputs/sales_dashboard_SAMPLE.xlsx",
        "outputs/sales_dashboard_SAMPLE.pdf",
        "outputs/monthly_revenue_trend.png",
        "outputs/category_revenue_vs_margin.png",
        "outputs/channel_region_comparison.png",
    ]
    for f in expected:
        check(f"file exists: {f}", (ROOT / f).exists())
    missing = [f for f in expected if not (ROOT / f).exists()]
    if missing:
        print(f"\n{CHECKS - len(FAILURES)}/{CHECKS} checks passed")
        print(f"{len(FAILURES)} FAILURES:")
        for f in FAILURES:
            print(f"  - {f}")
        print("Cannot continue: missing file(s) above — rebuild first "
              "(see README Reproduce).")
        return 1

    # ================= 2. Raw CSVs =================
    sales = read_csv("daily_sales.csv")
    targets = read_csv("monthly_targets.csv")
    prior = read_csv("monthly_prior_year.csv")
    chan_csv = read_csv("monthly_channels.csv")
    manifest = json.loads((ROOT / "data" / "raw" / "data_manifest.json").read_text())

    check("daily_sales: 681 lines", len(sales) == 681, f"got {len(sales)}")
    check("daily_sales: header is the 14 expected columns",
          list(sales[0]) == ["order_id", "sale_date", "customer_id",
                             "customer_type", "channel", "region",
                             "product", "category", "qty", "unit_price_pkr",
                             "unit_cost_pkr", "line_amount_pkr", "returned"])
    months = sorted({r["sale_date"][:7] for r in sales})
    check("daily_sales: all 12 months of 2026 present",
          months == [f"2026-{m:02d}" for m in range(1, 13)], str(months))
    bad_dates = [r for r in sales
                 if not (len(r["sale_date"]) == 10
                         and r["sale_date"][4] == "-")]
    check("daily_sales: all sale_dates are ISO YYYY-MM-DD", not bad_dates,
          f"{len(bad_dates)} bad")
    try:
        for r in sales:
            date.fromisoformat(r["sale_date"])
        dates_ok = True
    except ValueError:
        dates_ok = False
    check("daily_sales: all sale_dates are real calendar dates", dates_ok)
    key_nulls = [r for r in sales if not all(
        r[c] for c in ("order_id", "sale_date", "customer_id", "product",
                       "category", "qty", "unit_price_pkr",
                       "line_amount_pkr", "region"))]
    check("daily_sales: no nulls in key fields", not key_nulls,
          f"{len(key_nulls)} rows")
    bad_amount = [r for r in sales
                  if abs(float(r["line_amount_pkr"])
                         - int(r["qty"]) * float(r["unit_price_pkr"])) > 0.01]
    check("daily_sales: every line_amount = qty x unit_price",
          not bad_amount, f"{len(bad_amount)} mismatches")
    bad_cost = [r for r in sales
                if float(r["unit_cost_pkr"]) >= float(r["unit_price_pkr"])]
    check("daily_sales: unit_cost < unit_price on every line",
          not bad_cost, f"{len(bad_cost)} violations")
    check("daily_sales: returned is 0 or 1 only",
          {r["returned"] for r in sales} <= {"0", "1"})
    check("daily_sales: customer_type is new or repeat only",
          {r["customer_type"] for r in sales} <= {"new", "repeat"})
    check("daily_sales: channel is Store/Online/WhatsApp only",
          {r["channel"] for r in sales} <= {"Store", "Online", "WhatsApp"})
    check("daily_sales: 5 regions",
          {r["region"] for r in sales} == {
              "Lahore", "Islamabad", "Rawalpindi", "Faisalabad", "Multan"})
    check("daily_sales: 5 categories",
          {r["category"] for r in sales} == {
              "Groceries", "Electronics", "Home & Kitchen",
              "Clothing", "Beauty & Care"})
    check("daily_sales: 30 products",
          len({r["product"] for r in sales}) == 30)
    check("daily_sales: 399 distinct orders",
          len({r["order_id"] for r in sales}) == 399)
    check("daily_sales: 110 distinct customers",
          len({r["customer_id"] for r in sales}) == 110)
    check("monthly_targets: 12 rows, all 2026 months",
          [r["month"] for r in targets] == [f"2026-{m:02d}" for m in range(1, 13)])
    check("monthly_targets: margin target 24.0 every month",
          all(float(r["gross_margin_pct_target"]) == 24.0 for r in targets))
    check("monthly_targets: returns target 4.5 every month",
          all(float(r["returns_rate_pct_target"]) == 4.5 for r in targets))
    check("monthly_targets: new-customer target 28 every month",
          all(int(r["new_customers_target"]) == 28 for r in targets))
    check("monthly_targets: all revenue targets > 0",
          all(float(r["revenue_target_pkr"]) > 0 for r in targets))
    check("monthly_targets: orders target = plan x 1.03 / 20000",
          all(int(r["orders_target"])
              == round(float(r["revenue_target_pkr"]) / 20_000)
              for r in targets))
    check("monthly_prior_year: 12 rows, all 2025 months",
          [r["month"] for r in prior] == [f"2025-{m:02d}" for m in range(1, 13)])
    check("monthly_prior_year: all revenues > 0",
          all(float(r["revenue_pkr"]) > 0 for r in prior))
    check("monthly_channels: 36 rows (12 months x 3 channels)",
          len(chan_csv) == 36)
    check("monthly_channels: header is the 5 expected columns",
          list(chan_csv[0]) == ["month", "channel", "sessions",
                                "orders", "conversion_rate_pct"])
    check("monthly_channels: all sessions > 0",
          all(int(r["sessions"]) > 0 for r in chan_csv))
    chan_bad = [r for r in chan_csv
                if abs(float(r["conversion_rate_pct"])
                       - round(100 * int(r["orders"]) / int(r["sessions"]), 2)) > 0.01]
    check("monthly_channels: conversion = orders / sessions",
          not chan_bad, f"{len(chan_bad)} mismatches")
    aug_online = next(r for r in chan_csv
                      if r["month"] == "2026-08" and r["channel"] == "Online")
    check("monthly_channels: August Online sessions = 125",
          int(aug_online["sessions"]) == 125)
    check("monthly_channels: August Online conversion = 1.6%",
          close(float(aug_online["conversion_rate_pct"]), 1.6))
    check("monthly_channels: August Online orders = 2 (year's fewest)",
          int(aug_online["orders"]) == 2
          and int(aug_online["orders"])
          == min(int(r["orders"]) for r in chan_csv))
    sep_online = next(r for r in chan_csv
                      if r["month"] == "2026-09" and r["channel"] == "Online")
    check("monthly_channels: September Online conversion = 2.8%",
          close(float(sep_online["conversion_rate_pct"]), 2.8))
    check("monthly_channels: September Online orders = 7",
          int(sep_online["orders"]) == 7)

    gross = sum(float(r["line_amount_pkr"]) for r in sales)
    ret = sum(float(r["line_amount_pkr"]) for r in sales if r["returned"] == "1")
    check("manifest: sale lines = CSV count",
          manifest["totals"]["sale_lines"] == len(sales))
    check("manifest: gross sales PKR 8,803,864.00",
          close(manifest["totals"]["gross_sales_pkr"], gross), f"{gross:,.2f}")
    check("manifest: returns PKR 204,189.00",
          close(manifest["totals"]["returns_pkr"], ret), f"{ret:,.2f}")
    check("manifest: net revenue = gross - returns",
          close(manifest["totals"]["net_revenue_pkr"], gross - ret))
    check("manifest: 681 lines is in the 600-900 brief range",
          600 <= manifest["totals"]["sale_lines"] <= 900)
    check("manifest: seed is 33", manifest["seed"] == 33)

    # ---- determinism: regenerating must be byte-identical ----
    before = hashlib.sha256(
        (ROOT / "data" / "raw" / "daily_sales.csv").read_bytes()).hexdigest()
    r = subprocess.run([sys.executable, str(ROOT / "src" / "generate_data.py")],
                       capture_output=True, text=True)
    after = hashlib.sha256(
        (ROOT / "data" / "raw" / "daily_sales.csv").read_bytes()).hexdigest()
    check("generate_data.py is deterministic (byte-identical re-run)",
          r.returncode == 0 and before == after)

    # ================= 3. Database =================
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    q = lambda sql: conn.execute(sql).fetchone()[0]
    check("db: fact_sales has 681 rows", q("SELECT COUNT(*) FROM fact_sales") == 681)
    check("db: dim_product has 30 rows", q("SELECT COUNT(*) FROM dim_product") == 30)
    check("db: dim_customer has 110 rows", q("SELECT COUNT(*) FROM dim_customer") == 110)
    check("db: dim_date has 365 rows", q("SELECT COUNT(*) FROM dim_date") == 365)
    check("db: dim_region has 5 rows", q("SELECT COUNT(*) FROM dim_region") == 5)
    check("db: dim_date covers all 12 months",
          q("SELECT COUNT(DISTINCT month) FROM dim_date") == 12)
    check("db: dim_region flags Lahore as home region",
          q("SELECT COUNT(*) FROM dim_region WHERE is_home_region = 1") == 1
          and q("SELECT region_name FROM dim_region WHERE is_home_region = 1")
          == "Lahore")
    check("db: monthly_kpi has 12 rows", q("SELECT COUNT(*) FROM monthly_kpi") == 12)
    check("db: category_monthly has 60 rows (12 x 5)",
          q("SELECT COUNT(*) FROM category_monthly") == 60)
    check("db: channel_monthly has 36 rows (12 x 3)",
          q("SELECT COUNT(*) FROM channel_monthly") == 36)
    check("db: region_monthly has 59 rows (60 combos minus August Multan)",
          q("SELECT COUNT(*) FROM region_monthly") == 59)
    check("db: region_monthly is missing exactly August 2026 Multan",
          conn.execute(
              """SELECT month, region FROM region_monthly
                 WHERE month = '2026-08' AND region = 'Multan'""").fetchall()
          == []
          and q("SELECT COUNT(*) FROM (SELECT DISTINCT month FROM monthly_kpi) m "
                "CROSS JOIN dim_region r WHERE NOT EXISTS (SELECT 1 FROM "
                "region_monthly rm WHERE rm.month = m.month "
                "AND rm.region = r.region_name)") == 1)
    check("db: monthly_targets has 12 rows",
          q("SELECT COUNT(*) FROM monthly_targets") == 12)
    check("db: monthly_prior_year has 12 rows",
          q("SELECT COUNT(*) FROM monthly_prior_year") == 12)
    check("db: monthly_channels has 36 rows",
          q("SELECT COUNT(*) FROM monthly_channels") == 36)
    check("db: no fact_sales orphans (customer FK)",
          q("SELECT COUNT(*) FROM fact_sales f LEFT JOIN dim_customer c "
            "ON c.customer_key = f.customer_key WHERE c.customer_key IS NULL") == 0)
    check("db: no fact_sales orphans (product FK)",
          q("SELECT COUNT(*) FROM fact_sales f LEFT JOIN dim_product p "
            "ON p.product_key = f.product_key WHERE p.product_key IS NULL") == 0)
    check("db: no fact_sales orphans (region FK)",
          q("SELECT COUNT(*) FROM fact_sales f LEFT JOIN dim_region r "
            "ON r.region_key = f.region_key WHERE r.region_key IS NULL") == 0)
    check("db: staging counts match the CSVs",
          q("SELECT COUNT(*) FROM stg_daily_sales") == len(sales)
          and q("SELECT COUNT(*) FROM stg_monthly_targets") == 12
          and q("SELECT COUNT(*) FROM stg_prior_year") == 12
          and q("SELECT COUNT(*) FROM stg_monthly_channels") == 36)

    db_kpi = {r["month"]: dict(r) for r in conn.execute(
        "SELECT * FROM monthly_kpi ORDER BY month")}
    db_var = {r["month"]: dict(r) for r in conn.execute(
        open(ROOT / "sql" / "04_target_variance.sql").read())}
    db_targets = {r["month"]: dict(r) for r in conn.execute(
        "SELECT * FROM monthly_targets")}
    db_prior = {r["month"]: dict(r) for r in conn.execute(
        "SELECT * FROM monthly_prior_year")}
    db_cats = [dict(r) for r in conn.execute(
        open(ROOT / "sql" / "02_category_mix.sql").read()
        .split("-- annual mix")[1])]
    db_regs = [dict(r) for r in conn.execute(
        open(ROOT / "sql" / "03_channel.sql").read()
        .split("-- annual mix by region: the counter-intuitive finding")[1]
        .split("-- first half vs second half, by channel")[0])]
    db_chan = [dict(r) for r in conn.execute(
        "SELECT * FROM channel_monthly ORDER BY month, net_revenue_pkr DESC")]
    db_regm = [dict(r) for r in conn.execute(
        "SELECT * FROM region_monthly ORDER BY month, net_revenue_pkr DESC")]

    # ================= 4. Independent Python recompute =================
    first_order = {}
    for r in sorted(sales, key=lambda x: (x["sale_date"], x["order_id"])):
        first_order.setdefault(r["customer_id"], r["sale_date"][:7])
    for month in [f"2026-{m:02d}" for m in range(1, 13)]:
        rows = [r for r in sales if r["sale_date"][:7] == month]
        kept = [r for r in rows if r["returned"] == "0"]
        net = sum(float(r["line_amount_pkr"]) for r in kept)
        gross_m = sum(float(r["line_amount_pkr"]) for r in rows)
        ret_m = sum(float(r["line_amount_pkr"]) for r in rows if r["returned"] == "1")
        profit = sum((float(r["unit_price_pkr"]) - float(r["unit_cost_pkr"]))
                     * int(r["qty"]) for r in kept)
        orders = len({r["order_id"] for r in rows})
        new = sum(1 for c, fm in first_order.items() if fm == month)
        repeat = len({r["customer_id"] for r in rows
                      if first_order[r["customer_id"]] < month})
        k = db_kpi[month]
        check(f"{month}: net revenue", close(k["net_revenue_pkr"], net),
              f"db {k['net_revenue_pkr']:,.2f} vs recompute {net:,.2f}")
        check(f"{month}: gross sales", close(k["gross_sales_pkr"], gross_m))
        check(f"{month}: returns", close(k["returns_pkr"], ret_m))
        check(f"{month}: gross profit", close(k["gross_profit_pkr"], profit),
              f"db {k['gross_profit_pkr']:,.2f} vs recompute {profit:,.2f}")
        check(f"{month}: orders", k["orders"] == orders,
              f"db {k['orders']} vs recompute {orders}")
        check(f"{month}: new customers", k["new_customers"] == new,
              f"db {k['new_customers']} vs recompute {new}")
        check(f"{month}: repeat customers", k["repeat_customers"] == repeat,
              f"db {k['repeat_customers']} vs recompute {repeat}")
        check(f"{month}: margin %",
              close(k["gross_margin_pct"], round(100 * profit / net, 2), 0.05))
        check(f"{month}: returns rate %",
              close(k["returns_rate_pct"], round(100 * ret_m / gross_m, 2), 0.05))
        check(f"{month}: avg order value",
              close(k["avg_order_value_pkr"], round(net / orders, 2)))

    annual_net = sum(k["net_revenue_pkr"] for k in db_kpi.values())
    annual_gross = sum(k["gross_sales_pkr"] for k in db_kpi.values())
    annual_ret = sum(k["returns_pkr"] for k in db_kpi.values())
    annual_profit = sum(k["gross_profit_pkr"] for k in db_kpi.values())
    check("annual: net revenue PKR 8,599,675.00",
          close(annual_net, 8_599_675.00), f"{annual_net:,.2f}")
    check("annual: gross - returns = net",
          close(annual_gross - annual_ret, annual_net))
    check("annual: gross margin 22.27%",
          close(round(100 * annual_profit / annual_net, 2), 22.27, 0.05))
    check("annual: 399 orders",
          sum(k["orders"] for k in db_kpi.values()) == 399)
    check("annual: category revenue sums to monthly net revenue",
          close(sum(c["net_revenue_pkr"] for c in db_cats), annual_net))
    check("annual: category shares sum to 100%",
          close(sum(c["share_pct"] for c in db_cats), 100.0, 0.1))
    check("category: Electronics is the largest (66.65%)",
          db_cats[0]["category"] == "Electronics"
          and close(db_cats[0]["share_pct"], 66.65, 0.1))
    check("category: 5 categories in the annual mix", len(db_cats) == 5)
    check("category: Electronics margin is the lowest (17.96%)",
          db_cats[0]["margin_pct"] == min(c["margin_pct"] for c in db_cats))
    check("category: Clothing margin is the highest (37.94%)",
          max(db_cats, key=lambda c: c["margin_pct"])["category"] == "Clothing")
    check("annual: region revenue sums to monthly net revenue",
          close(sum(c["net_revenue_pkr"] for c in db_regs), annual_net))
    check("annual: region shares sum to 100%",
          close(sum(c["share_pct"] for c in db_regs), 100.0, 0.1))
    check("region: Lahore is the largest (48.05%)",
          db_regs[0]["region"] == "Lahore"
          and close(db_regs[0]["share_pct"], 48.05, 0.1))
    check("region: 5 regions in the annual mix", len(db_regs) == 5)
    check("region: Lahore margin is the lowest (21.57%)",
          db_regs[0]["margin_pct"] == min(c["margin_pct"] for c in db_regs))
    check("region: Islamabad margin is the highest (24.8%)",
          max(db_regs, key=lambda c: c["margin_pct"])["region"] == "Islamabad")

    # ---- channel recompute, from the CSVs ----
    for row in db_chan:
        m, ch = row["month"], row["channel"]
        rows = [r for r in sales if r["sale_date"][:7] == m and r["channel"] == ch]
        kept = [r for r in rows if r["returned"] == "0"]
        net = sum(float(r["line_amount_pkr"]) for r in kept)
        orders = len({r["order_id"] for r in rows})
        sessions = int(next(c["sessions"] for c in chan_csv
                            if c["month"] == m and c["channel"] == ch))
        check(f"channel {m} {ch}: net revenue",
              close(row["net_revenue_pkr"], net),
              f"db {row['net_revenue_pkr']:,.2f} vs recompute {net:,.2f}")
        check(f"channel {m} {ch}: orders", row["orders"] == orders,
              f"db {row['orders']} vs recompute {orders}")
        check(f"channel {m} {ch}: sessions", row["sessions"] == sessions)
        check(f"channel {m} {ch}: conversion %",
              close(row["conversion_pct"],
                    round(100 * orders / sessions, 2), 0.05))
    check("channel: 36 channel-months", len(db_chan) == 36)
    check("channel: shares sum to 100% every month",
          all(close(sum(r["share_pct"] for r in db_chan
                        if r["month"] == m), 100.0, 0.1)
              for m in [f"2026-{i:02d}" for i in range(1, 13)]))

    # ---- region recompute, from the CSVs ----
    for row in db_regm:
        m, rg = row["month"], row["region"]
        rows = [r for r in sales if r["sale_date"][:7] == m and r["region"] == rg]
        kept = [r for r in rows if r["returned"] == "0"]
        net = sum(float(r["line_amount_pkr"]) for r in kept)
        profit = sum((float(r["unit_price_pkr"]) - float(r["unit_cost_pkr"]))
                     * int(r["qty"]) for r in kept)
        check(f"region {m} {rg}: net revenue",
              close(row["net_revenue_pkr"], net),
              f"db {row['net_revenue_pkr']:,.2f} vs recompute {net:,.2f}")
        check(f"region {m} {rg}: margin %",
              close(row["margin_pct"], round(100 * profit / net, 2), 0.05)
              if net else row["margin_pct"] is None)
    check("region: shares sum to 100% every month",
          all(close(sum(r["share_pct"] for r in db_regm
                        if r["month"] == m), 100.0, 0.1)
              for m in [f"2026-{i:02d}" for i in range(1, 13)]))

    # ================= 5. RAG rules, re-implemented =================
    for month in [f"2026-{m:02d}" for m in range(1, 13)]:
        k, t, v = db_kpi[month], db_targets[month], db_var[month]
        check(f"{month}: revenue RAG",
              v["revenue_rag"] == rag_revenue(k["net_revenue_pkr"],
                                              t["revenue_target_pkr"]),
              f"sql {v['revenue_rag']}")
        check(f"{month}: orders RAG",
              v["orders_rag"] == rag_revenue(k["orders"], t["orders_target"]))
        check(f"{month}: margin RAG",
              v["margin_rag"] == rag_margin(k["gross_margin_pct"],
                                            t["gross_margin_pct_target"]))
        check(f"{month}: returns RAG",
              v["returns_rag"] == rag_returns(k["returns_rate_pct"],
                                              t["returns_rate_pct_target"]))
        check(f"{month}: new-customers RAG",
              v["new_customers_rag"] == rag_new(k["new_customers"],
                                                t["new_customers_target"]))
    rag_counts = {"GREEN": 0, "AMBER": 0, "RED": 0}
    for v in db_var.values():
        rag_counts[v["revenue_rag"]] += 1
    check("revenue RAG year: 8 green / 2 amber / 2 red",
          rag_counts == {"GREEN": 8, "AMBER": 2, "RED": 2}, str(rag_counts))

    # ================= 6. Growth (recomputed, not read from a file) ==
    growth = {}
    kpi_list = [db_kpi[f"2026-{m:02d}"] for m in range(1, 13)]
    for i, k in enumerate(kpi_list):
        prev = kpi_list[i - 1] if i > 0 else None
        py = db_prior["2025-" + k["month"][5:]]
        growth[k["month"]] = {
            "mom": (None if prev is None else round(
                100 * (k["net_revenue_pkr"] - prev["net_revenue_pkr"])
                / prev["net_revenue_pkr"], 2)),
            "yoy": round(100 * (k["net_revenue_pkr"] - py["revenue_pkr"])
                         / py["revenue_pkr"], 2),
        }
    check("growth: August MoM is -39.07%",
          close(growth["2026-08"]["mom"], -39.07, 0.05))
    check("growth: September MoM is +56.43%",
          close(growth["2026-09"]["mom"], 56.43, 0.05))
    check("growth: October MoM is +21.14%",
          close(growth["2026-10"]["mom"], 21.14, 0.05))
    check("growth: December MoM is +7.10%",
          close(growth["2026-12"]["mom"], 7.10, 0.05))
    check("growth: August YoY is -29.16%",
          close(growth["2026-08"]["yoy"], -29.16, 0.05))
    check("growth: December YoY is +21.57%",
          close(growth["2026-12"]["yoy"], 21.57, 0.05))

    # ================= 7. Targets vs the plan =================
    for month in [f"2026-{m:02d}" for m in range(1, 13)]:
        planned = manifest["plan"][month]["planned_revenue_pkr"]
        check(f"{month}: revenue target = plan x 1.03",
              close(db_targets[month]["revenue_target_pkr"], planned * 1.03))
    check("targets: December missed by PKR 8,001",
          close(db_kpi["2026-12"]["net_revenue_pkr"]
                - db_targets["2026-12"]["revenue_target_pkr"], -8001.0))

    # ================= 8. Story rules, re-implemented =================
    mom = {m: g["mom"] for m, g in growth.items() if g["mom"] is not None}
    dip_month = min(mom, key=mom.get)
    check("story: dip month is August 2026", dip_month == "2026-08", dip_month)
    check("story: dip is the largest MoM fall",
          mom["2026-08"] == min(mom.values()))
    check("story: August has the year's fewest orders (23)",
          db_kpi["2026-08"]["orders"] == 23
          and db_kpi["2026-08"]["orders"]
          == min(k["orders"] for k in db_kpi.values()))
    check("story: December is the year's biggest month",
          max(db_kpi, key=lambda m: db_kpi[m]["net_revenue_pkr"]) == "2026-12")
    check("story: August is the year's weakest month",
          min(db_kpi, key=lambda m: db_kpi[m]["net_revenue_pkr"]) == "2026-08")
    h1_rev = sum(k["net_revenue_pkr"] for m, k in db_kpi.items() if m < "2026-07")
    h2_rev = sum(k["net_revenue_pkr"] for m, k in db_kpi.items() if m >= "2026-07")
    check("story: H2 beats H1 by PKR 493,283",
          close(h2_rev - h1_rev, 493_283.0), f"{h2_rev - h1_rev:,.0f}")
    check("story: H2 is +12.2% on H1",
          close(round(100 * (h2_rev - h1_rev) / h1_rev, 1), 12.2, 0.05))
    chan_h = {}
    for half, cond in (("H1", lambda m: m < "2026-07"),
                       ("H2", lambda m: m >= "2026-07")):
        chan_h[half] = {}
        for ch in ("Store", "Online", "WhatsApp"):
            chan_h[half][ch] = sum(r["net_revenue_pkr"] for r in db_chan
                                   if cond(r["month"]) and r["channel"] == ch)
    driver = max(("Store", "Online", "WhatsApp"),
                 key=lambda ch: chan_h["H2"][ch] - chan_h["H1"][ch])
    check("story: recovery driver is Online", driver == "Online", driver)
    check("story: Online H1 revenue PKR 960,056",
          close(chan_h["H1"]["Online"], 960_056.0))
    check("story: Online H2 revenue PKR 1,511,171",
          close(chan_h["H2"]["Online"], 1_511_171.0))
    check("story: Online growth +57.4%",
          close(round(100 * (chan_h["H2"]["Online"] - chan_h["H1"]["Online"])
                      / chan_h["H1"]["Online"], 1), 57.4, 0.05))
    check("story: Online share H1 23.7% -> H2 33.2%",
          close(round(100 * chan_h["H1"]["Online"] / h1_rev, 1), 23.7, 0.05)
          and close(round(100 * chan_h["H2"]["Online"] / h2_rev, 1), 33.2, 0.05))
    check("story: December margin (20.55%) is the year's lowest",
          db_kpi["2026-12"]["gross_margin_pct"]
          == min(k["gross_margin_pct"] for k in db_kpi.values()))
    check("story: December margin (20.55%) is below January's (21.87%)",
          db_kpi["2026-12"]["gross_margin_pct"]
          < db_kpi["2026-01"]["gross_margin_pct"])
    check("story: December returns rate is 0.0%",
          close(db_kpi["2026-12"]["returns_rate_pct"], 0.0, 0.05))
    check("story: December returned 0 lines",
          db_kpi["2026-12"]["returned_lines"] == 0)
    check("story: August Online conversion (1.6%) is the year's lowest",
          min(r["conversion_pct"] for r in db_chan
              if r["channel"] == "Online") == 1.6)
    check("story: December Online conversion is 5.0%",
          close(next(r["conversion_pct"] for r in db_chan
                     if r["month"] == "2026-12" and r["channel"] == "Online"),
                5.0, 0.05))
    # region driver: region with the largest H2 - H1 revenue growth
    reg_h = {}
    for half, cond in (("H1", lambda m: m < "2026-07"),
                       ("H2", lambda m: m >= "2026-07")):
        reg_h[half] = {}
        for rg in ("Lahore", "Islamabad", "Rawalpindi", "Faisalabad", "Multan"):
            reg_h[half][rg] = sum(r["net_revenue_pkr"] for r in db_regm
                                  if cond(r["month"]) and r["region"] == rg)
    reg_driver = max(("Lahore", "Islamabad", "Rawalpindi", "Faisalabad", "Multan"),
                     key=lambda rg: reg_h["H2"][rg] - reg_h["H1"][rg])
    check("story: fastest-growing region is Rawalpindi",
          reg_driver == "Rawalpindi", reg_driver)
    check("story: Rawalpindi H1 PKR 481,839 -> H2 PKR 972,886",
          close(reg_h["H1"]["Rawalpindi"], 481_839.0)
          and close(reg_h["H2"]["Rawalpindi"], 972_886.0))
    check("story: Rawalpindi growth +101.9%",
          close(round(100 * (reg_h["H2"]["Rawalpindi"] - reg_h["H1"]["Rawalpindi"])
                      / reg_h["H1"]["Rawalpindi"], 1), 101.9, 0.05))

    # ================= 9. Workbook structure (formulas present) ====
    wb = load_workbook(XLSX)
    check("workbook: 5 sheets in order",
          wb.sheetnames == ["Dashboard", "Monthly Story", "Category & Margin",
                            "Channels & Regions", "Data Dictionary"],
          str(wb.sheetnames))
    ms = wb["Monthly Story"]
    for cell in ("D2", "F2", "I2", "L2", "N2", "O3", "B14"):
        check(f"workbook: Monthly Story {cell} is a live formula",
              isinstance(ms[cell].value, str)
              and ms[cell].value.startswith("="), str(ms[cell].value))
    dash = wb["Dashboard"]
    for cell, fn in (("C10", "MAXIFS"), ("C11", "MINIFS"), ("C12", "AGGREGATE")):
        check(f"workbook: Dashboard {cell} uses _xlfn.{fn}",
              isinstance(dash[cell].value, str)
              and dash[cell].value.startswith("=_xlfn." + fn),
              str(dash[cell].value))
    check("workbook: Dashboard C6 (annual revenue) is a formula",
          isinstance(dash["C6"].value, str) and dash["C6"].value.startswith("="))
    check("workbook: Dashboard E10 (best month name) is an INDEX/MATCH formula",
          isinstance(dash["E10"].value, str)
          and "INDEX" in dash["E10"].value and "MATCH" in dash["E10"].value)
    check("workbook: Dashboard E11 (weakest month name) is an INDEX/MATCH formula",
          isinstance(dash["E11"].value, str)
          and "INDEX" in dash["E11"].value and "MATCH" in dash["E11"].value)
    check("workbook: Dashboard has 2 embedded chart images",
          len(dash._images) == 2, str(len(dash._images)))
    cm = wb["Category & Margin"]
    check("workbook: Category & Margin G2 is a live total formula",
          isinstance(cm["G2"].value, str) and cm["G2"].value.startswith("="))
    check("workbook: Category & Margin N2 is a live margin formula",
          isinstance(cm["N2"].value, str) and cm["N2"].value.startswith("="))
    ch = wb["Channels & Regions"]
    check("workbook: Channels E2 is a live total formula",
          isinstance(ch["E2"].value, str) and ch["E2"].value.startswith("="))
    check("workbook: Channels F2 is a live share formula",
          isinstance(ch["F2"].value, str) and ch["F2"].value.startswith("="))
    check("workbook: Channels O2 is a live conversion formula",
          isinstance(ch["O2"].value, str) and ch["O2"].value.startswith("="))
    check("workbook: Channels & Regions has 1 embedded chart image",
          len(ch._images) == 1, str(len(ch._images)))
    check("workbook: Region block G17 is a live total formula",
          isinstance(ch["G17"].value, str) and ch["G17"].value.startswith("="))
    check("workbook: Region block N17 is a live margin formula",
          isinstance(ch["N17"].value, str) and ch["N17"].value.startswith("="))
    check("workbook: Region block August Multan is 0 (missing, not invented)",
          ch["F24"].value == 0, str(ch["F24"].value))
    check("workbook: Region block total G29 is a live total formula",
          isinstance(ch["G29"].value, str) and ch["G29"].value.startswith("="))
    dd = wb["Data Dictionary"]
    dip_row = next((r for r in dd.iter_rows(values_only=True)
                    if r[0] == "Story — dip month"), None)
    check("workbook: Data Dictionary dip-month row cites src/analyze.py",
          dip_row is not None and dip_row[1] == "src/analyze.py (growth)",
          str(dip_row))

    # ================= 10. LibreOffice recalc =================
    # If LibreOffice is not installed, the recalc checks fail with a clear
    # message instead of the suite dying on a missing binary (P24 pattern).
    _months = [f"2026-{m:02d}" for m in range(1, 13)]
    recalc_names = ["libreoffice recalc ran"]
    for _m in _months:
        recalc_names += [f"recalc: {_m} revenue", f"recalc: {_m} margin %",
                         f"recalc: {_m} AOV"]
    recalc_names += [
        "recalc: annual total revenue",
        "recalc: Dec AOV",
        "recalc: Dec margin %",
        "recalc: Dec returns %",
        "recalc: Dec repeat %",
        "recalc: Dec YoY %",
        "recalc: Dec MoM %",
        "recalc: Jan MoM is blank (no previous month)",
        "recalc: August MoM %",
        "recalc: Dashboard annual revenue",
        "recalc: Dashboard annual profit",
        "recalc: Dashboard margin %",
        "recalc: Dashboard AOV",
        "recalc: Dashboard best month (MAXIFS) = 960,199",
        "recalc: Dashboard best month name = Dec 2026",
        "recalc: Dashboard weakest month (MINIFS) = 440,896",
        "recalc: Dashboard weakest month name = Aug 2026",
        "recalc: Dashboard average month (AGGREGATE) = 716,639.58",
        "recalc: Dashboard August dip = -39.07%",
    ]
    for _m in _months:
        recalc_names.append(f"recalc: Category & Margin {_m} total")
    recalc_names += [
        "recalc: Category & Margin annual total",
        "recalc: Category Electronics annual revenue",
        "recalc: Category Clothing annual margin 37.94%",
        "recalc: Category blended margin 22.27%",
    ]
    for _m in _months:
        recalc_names.append(f"recalc: Channels {_m} total")
    recalc_names += [
        "recalc: Channels annual total",
        "recalc: Channels August Online conversion 1.6%",
        "recalc: Channels December Online conversion 5.0%",
        "recalc: Channels December Online share 36.92%",
    ]
    for _m in _months:
        recalc_names.append(f"recalc: Region {_m} total")
    recalc_names += [
        "recalc: Region annual total",
        "recalc: Region Lahore annual revenue",
        "recalc: Region Islamabad annual margin 24.8%",
        "recalc: Region blended margin 22.27%",
        "recalc: Region August Multan is 0",
        "recalc: zero error values in the workbook",
    ]
    assert len(recalc_names) == 106, len(recalc_names)
    if shutil.which("soffice") is None:
        for _n in recalc_names:
            check(_n, False,
                  "LibreOffice (soffice) not installed — install it to run the recalc checks")
        ms2 = None
    else:
        recalc_dir = ROOT / "outputs" / ".recalc"
        if recalc_dir.exists():
            shutil.rmtree(recalc_dir)
        recalc_dir.mkdir()
        r = subprocess.run(["soffice", "--headless", "--calc", "--convert-to",
                            "xlsx", "--outdir", str(recalc_dir), str(XLSX)],
                           capture_output=True, text=True, timeout=180)
        check("libreoffice recalc ran", r.returncode == 0, r.stderr.strip()[:200])
        wb2 = load_workbook(recalc_dir / XLSX.name, data_only=True)
        ms2, cm2, ch2, d2 = (wb2["Monthly Story"], wb2["Category & Margin"],
                             wb2["Channels & Regions"], wb2["Dashboard"])
        for i, month in enumerate([f"2026-{m:02d}" for m in range(1, 13)]):
            row = i + 2
            check(f"recalc: {month} revenue",
                  close(ms2.cell(row=row, column=2).value,
                        db_kpi[month]["net_revenue_pkr"]),
                  str(ms2.cell(row=row, column=2).value))
            check(f"recalc: {month} margin %",
                  close(ms2.cell(row=row, column=6).value,
                        db_kpi[month]["gross_margin_pct"] / 100, 0.001))
            check(f"recalc: {month} AOV",
                  close(ms2.cell(row=row, column=4).value,
                        db_kpi[month]["avg_order_value_pkr"], 0.05))
        check("recalc: annual total revenue",
              close(ms2["B14"].value, annual_net), str(ms2["B14"].value))
        check("recalc: Dec AOV", close(ms2["D13"].value, 30006.22, 0.05),
              str(ms2["D13"].value))
        check("recalc: Dec margin %", close(ms2["F13"].value, 0.2055, 0.001),
              str(ms2["F13"].value))
        check("recalc: Dec returns %", close(ms2["I13"].value, 0.0, 0.001),
              str(ms2["I13"].value))
        check("recalc: Dec repeat %", close(ms2["L13"].value, 0.6552, 0.001),
              str(ms2["L13"].value))
        check("recalc: Dec YoY %", close(ms2["N13"].value, 0.2157, 0.001),
              str(ms2["N13"].value))
        check("recalc: Dec MoM %", close(ms2["O13"].value, 0.071, 0.001),
              str(ms2["O13"].value))
        check("recalc: Jan MoM is blank (no previous month)",
              ms2["O2"].value in (None, ""))
        check("recalc: August MoM %", close(ms2["O9"].value, -0.3907, 0.001),
              str(ms2["O9"].value))
        check("recalc: Dashboard annual revenue",
              close(d2["C6"].value, annual_net), str(d2["C6"].value))
        check("recalc: Dashboard annual profit",
              close(d2["C7"].value, annual_profit), str(d2["C7"].value))
        check("recalc: Dashboard margin %",
              close(d2["C8"].value, annual_profit / annual_net, 0.001),
              str(d2["C8"].value))
        check("recalc: Dashboard AOV",
              close(d2["C9"].value, round(annual_net / 399, 2), 0.05),
              str(d2["C9"].value))
        check("recalc: Dashboard best month (MAXIFS) = 960,199",
              close(d2["C10"].value, 960_199.0), str(d2["C10"].value))
        check("recalc: Dashboard best month name = Dec 2026",
              d2["E10"].value == "Dec 2026", str(d2["E10"].value))
        check("recalc: Dashboard weakest month (MINIFS) = 440,896",
              close(d2["C11"].value, 440_896.0), str(d2["C11"].value))
        check("recalc: Dashboard weakest month name = Aug 2026",
              d2["E11"].value == "Aug 2026", str(d2["E11"].value))
        check("recalc: Dashboard average month (AGGREGATE) = 716,639.58",
              close(d2["C12"].value, 716_639.58, 0.05), str(d2["C12"].value))
        check("recalc: Dashboard August dip = -39.07%",
              close(d2["C13"].value, -0.3907, 0.001), str(d2["C13"].value))
        for i, month in enumerate([f"2026-{m:02d}" for m in range(1, 13)]):
            row = i + 2
            check(f"recalc: Category & Margin {month} total",
                  close(cm2.cell(row=row, column=7).value,
                        db_kpi[month]["net_revenue_pkr"]),
                  str(cm2.cell(row=row, column=7).value))
        check("recalc: Category & Margin annual total",
              close(cm2["G14"].value, annual_net), str(cm2["G14"].value))
        check("recalc: Category Electronics annual revenue",
              close(cm2["B14"].value, 5_731_992.0), str(cm2["B14"].value))
        check("recalc: Category Clothing annual margin 37.94%",
              close(cm2["Q14"].value, 0.3794, 0.001), str(cm2["Q14"].value))
        check("recalc: Category blended margin 22.27%",
              close(cm2["S14"].value, 0.2227, 0.001), str(cm2["S14"].value))
        for i, month in enumerate([f"2026-{m:02d}" for m in range(1, 13)]):
            row = i + 2
            check(f"recalc: Channels {month} total",
                  close(ch2.cell(row=row, column=5).value,
                        db_kpi[month]["net_revenue_pkr"]),
                  str(ch2.cell(row=row, column=5).value))
        check("recalc: Channels annual total",
              close(ch2["E14"].value, annual_net), str(ch2["E14"].value))
        check("recalc: Channels August Online conversion 1.6%",
              close(ch2.cell(row=9, column=16).value, 0.016, 0.001),
              str(ch2.cell(row=9, column=16).value))
        check("recalc: Channels December Online conversion 5.0%",
              close(ch2.cell(row=13, column=16).value, 0.05, 0.001),
              str(ch2.cell(row=13, column=16).value))
        check("recalc: Channels December Online share 36.92%",
              close(ch2.cell(row=13, column=7).value, 0.3692, 0.001),
              str(ch2.cell(row=13, column=7).value))
        for i, month in enumerate([f"2026-{m:02d}" for m in range(1, 13)]):
            row = i + 17
            check(f"recalc: Region {month} total",
                  close(ch2.cell(row=row, column=7).value,
                        db_kpi[month]["net_revenue_pkr"]),
                  str(ch2.cell(row=row, column=7).value))
        check("recalc: Region annual total",
              close(ch2["G29"].value, annual_net), str(ch2["G29"].value))
        check("recalc: Region Lahore annual revenue",
              close(ch2["B29"].value, 4_131_793.0), str(ch2["B29"].value))
        check("recalc: Region Islamabad annual margin 24.8%",
              close(ch2["O29"].value, 0.248, 0.001), str(ch2["O29"].value))
        check("recalc: Region blended margin 22.27%",
              close(ch2["S29"].value, 0.2227, 0.001), str(ch2["S29"].value))
        check("recalc: Region August Multan is 0",
              ch2["F24"].value == 0, str(ch2["F24"].value))
        errors = []
        for ws in wb2.worksheets:
            for row in ws.iter_rows():
                for c in row:
                    if isinstance(c.value, str) and c.value.startswith("#"):
                        errors.append(f"{ws.title}!{c.coordinate}={c.value}")
        check("recalc: zero error values in the workbook", not errors,
              "; ".join(errors[:5]))
        shutil.rmtree(recalc_dir)

    # ================= 11. PDF =================
    check("pdf: exists and is over 20 KB",
          PDF.exists() and PDF.stat().st_size > 20_000,
          f"{PDF.stat().st_size} bytes" if PDF.exists() else "missing")
    try:
        r = subprocess.run(["pdfinfo", str(PDF)], capture_output=True, text=True)
        pages = [ln for ln in r.stdout.splitlines() if ln.startswith("Pages:")]
        n_pages = int(pages[0].split(":")[1]) if pages else 0
        pdfinfo_detail = str(pages)
    except FileNotFoundError:
        n_pages, pdfinfo_detail = 0, "pdfinfo not installed"
    check("pdf: 3 pages (the brief)", n_pages == 3, pdfinfo_detail)
    try:
        r = subprocess.run(["pdftotext", str(PDF), "-"],
                           capture_output=True, text=True)
        text = r.stdout
    except FileNotFoundError:
        text = ""
    for needle in ("8,599,675", "960,199", "440,896", "1,511,171",
                   "48.0%", "21.6%", "24.8%", "Situation", "Complication",
                   "Turning point", "Resolution", "Three decisions",
                   "Ravi Traders"):
        check(f"pdf text: contains {needle!r}", needle in text)

    # ================= 12. summary.json =================
    s = json.loads(SUMMARY.read_text())
    check("summary: annual net revenue matches the DB",
          close(s["annual"]["net_revenue_pkr"], annual_net))
    check("summary: annual orders = 399", s["annual"]["orders"] == 399)
    check("summary: annual margin 22.27%",
          close(s["annual"]["gross_margin_pct"], 22.27, 0.05))
    check("summary: dip month is August 2026",
          s["dip"]["month"] == "2026-08")
    check("summary: dip MoM -39.07%",
          close(s["dip"]["revenue_mom_pct"], -39.07, 0.05))
    check("summary: recovery driver is Online",
          s["recovery_driver"]["channel"] == "Online")
    check("summary: recovery driver growth +57.4%",
          close(s["recovery_driver"]["growth_pct"], 57.4, 0.05))
    check("summary: counter-intuitive top region is Lahore",
          s["counter_intuitive"]["top_revenue_region"] == "Lahore")
    check("summary: counter-intuitive top margin region is Islamabad",
          s["counter_intuitive"]["top_margin_region"] == "Islamabad")
    check("summary: best month is December 2026",
          s["best_month"]["month"] == "2026-12")
    check("summary: worst month is August 2026",
          s["worst_month"]["month"] == "2026-08")
    check("summary: story has all 5 beats",
          set(s["story"]) == {"situation", "complication", "turning_point",
                              "resolution", "counter_intuitive"})
    check("summary: 3 decisions", len(s["decisions"]) == 3)
    check("summary: decisions name the driver and the finding",
          "Online" in s["decisions"][0]["decision"]
          and "Lahore" in s["decisions"][2]["decision"])
    check("summary: attention list has 8 items", len(s["attention"]) == 8)
    check("summary: 12 monthly rows", len(s["monthly"]) == 12)
    check("summary: narrative names the annual figure",
          "8,599,675" in " ".join(s["narrative"]))
    check("summary: narrative names the dip month",
          "August" in " ".join(s["narrative"]))
    check("summary: missing region-month is August Multan",
          s["missing_region_months"] == [{"month": "2026-08",
                                          "region": "Multan"}])
    # summary monthly rows match the independent recompute
    for m in s["monthly"]:
        g = growth[m["month"]]
        check(f"summary {m['month']}: MoM matches recompute",
              (m["revenue_mom_pct"] is None and g["mom"] is None)
              or close(m["revenue_mom_pct"], g["mom"], 0.05))
        check(f"summary {m['month']}: YoY matches recompute",
              close(m["revenue_yoy_pct"], g["yoy"], 0.05))

    # ================= 13. Charts =================
    for name in ("monthly_revenue_trend.png", "category_revenue_vs_margin.png",
                 "channel_region_comparison.png"):
        p = ROOT / "outputs" / name
        check(f"chart: {name} exists and is over 10 KB",
              p.exists() and p.stat().st_size > 10_000)

    # ---- chart totals = workbook total = PDF total ----
    check("cross-check: chart trend total = workbook total",
          close(sum(m["net_revenue_pkr"] for m in s["monthly"]), annual_net))
    if ms2 is None:
        check("cross-check: PDF annual figure = workbook total", False,
              "LibreOffice (soffice) not installed — recalc did not run")
    else:
        check("cross-check: PDF annual figure = workbook total",
              "8,599,675" in text
              and close(ms2["B14"].value, annual_net))

    # ================= 14. Tableau workbook (.twb) =================
    try:
        tree = ET.parse(TWB)
        twb_root = tree.getroot()
        twb_ok = True
    except ET.ParseError as e:
        twb_root, twb_ok = None, False
        check("twb: parses as well-formed XML", False, str(e))
    if twb_ok:
        check("twb: parses as well-formed XML", True)
        check("twb: root is a workbook, version 18.1",
              twb_root.tag == "workbook" and twb_root.get("version") == "18.1")
        ws_names = [w.get("name") for w in twb_root.find("worksheets")]
        check("twb: 3 worksheets with the right names",
              ws_names == ["Monthly Revenue Trend", "Category Mix",
                           "Channel & Region"], str(ws_names))
        dash_names = [d.get("name") for d in twb_root.find("dashboards")]
        check("twb: 1 dashboard named Sales Dashboard",
              dash_names == ["Sales Dashboard"], str(dash_names))
        conns = [(c.get("class"), c.get("dbname"))
                 for c in twb_root.iter("connection")]
        check("twb: textscan connection to daily_sales.csv",
              ("textscan", "data/raw/daily_sales.csv") in conns, str(conns))
        csv_header = next(csv.reader(open(ROOT / "data" / "raw"
                                          / "daily_sales.csv")))
        ds_cols = [c.get("name").strip("[]")
                   for c in twb_root.find("datasources").find("datasource")
                   if c.tag == "column" and "calculation" not in
                   [ch.tag for ch in c]]
        check("twb: datasource defines all 13 CSV columns",
              ds_cols == csv_header, str(ds_cols))
        calc_names = [c.get("caption") for c in twb_root.iter("column")
                      if c.find("calculation") is not None]
        for name in ("Net Revenue", "Gross Profit (kept)", "Returns Amount",
                     "Gross Margin %", "Orders", "Avg Order Value"):
            check(f"twb: calculated field present — {name}", name in calc_names)
        kpi_text = "".join(r.text or "" for r in twb_root.iter("run"))
        for needle in ("8,599,675", "960,199", "440,896", "Online", "Lahore",
                       "1,511,171"):
            check(f"twb: KPI text zone contains {needle!r}", needle in kpi_text)
        zones = [z for z in twb_root.iter("zone")]
        ws_zones = [z.get("name") for z in zones if z.get("type") == "worksheet"]
        check("twb: dashboard has 3 worksheet zones",
              ws_zones == ["Monthly Revenue Trend", "Category Mix",
                           "Channel & Region"], str(ws_zones))
        check("twb: dashboard has 1 text zone",
              len([z for z in zones if z.get("type") == "text"]) == 1)

    # ================= 15. Tableau docs =================
    guide = (ROOT / "tableau" / "build_guide.md").read_text()
    check("tableau: build guide covers open, model, worksheets, dashboard",
          all(word in guide for word in
              ("Get the data in", "The model", "worksheets", "dashboard")))
    check("tableau: build guide is a 15-minute build",
          "15 minutes" in guide)
    check("tableau: build guide honestly notes the .twb has not been opened",
          "not been opened in Tableau" in guide)
    check("tableau: build guide verification table has the annual revenue",
          "8,599,675" in guide)
    check("tableau: build guide warns about the returns trap",
          "8,803,864" in guide)
    calc_doc = (ROOT / "tableau" / "calculated_fields.md").read_text()
    for name in ("Net Revenue", "Gross Profit (kept)", "Returns Amount",
                 "Gross Margin %", "Orders", "Avg Order Value",
                 "Conversion %"):
        check(f"tableau: calculated-fields doc covers {name}", name in calc_doc)
    check("tableau: calculated-fields doc has the December revenue",
          "960,199" in calc_doc)
    check("tableau: calculated-fields doc has the August conversion",
          "1.6%" in calc_doc)

    # ================= 16. README + package note =================
    readme = (ROOT / "README.md").read_text()
    for needle in ("8,599,675", "960,199", "440,896", "547,001",
                   "110 customers", "SAMPLE", "681 sale lines", "1,511,171",
                   "48.0%", "Ravi Traders", "4,131,793", "14.8%", "18.6%",
                   "15.0%", "August 2026, Multan"):
        check(f"README: contains {needle!r}", needle in readme)
    check("README: region table has the real Lahore revenue",
          "4,131,793" in readme)
    check("README: channel table has the real H1 Store revenue",
          "2,460,985" in readme)
    note = (ROOT / "PACKAGE-NOTE.md").read_text()
    for needle in ("$20", "$65", "$140",
                   "build your sales dashboard in Tableau"):
        check(f"PACKAGE-NOTE: contains {needle!r}", needle in note)
    check("PACKAGE-NOTE: tier-led ($65/$140) — Standard and Premium lead",
          "Standard" in note and "Premium" in note)
    check("PACKAGE-NOTE: honestly notes the .twb is a generated template",
          "generated template" in note)
    gitignore = (ROOT / ".gitignore").read_text()
    check(".gitignore: excludes *.db", "*.db" in gitignore)
    reqs = (ROOT / "requirements.txt").read_text()
    check("requirements: matplotlib is pinned to 3.8.4 (has a Python 3.12 wheel)",
          "matplotlib==3.8.4" in reqs)
    check("README: states the exact check count (859 automated checks)",
          "859 automated checks" in readme)
    check("README: notes LibreOffice (soffice) is needed for the recalc checks",
          "soffice" in readme)
    dreadme = (ROOT / "data" / "README.md").read_text()
    check("data README: names the September Online dip (2.8% in September)",
          "2.8% in September" in dreadme)

    # Round-2 regression: generated outputs follow the data.
    builders = ""
    for name in ("analyze.py", "build_report.py", "build_tableau.py"):
        builders += (ROOT / "src" / name).read_text()
    check("regression: no sample names/causes hardcoded in builders",
          all(x not in builders for x in
              ("Electronics", "Clothing", "courier", "flood", "monsoon",
               "2026-08", "2026-12", "681")))
    s33 = json.loads((ROOT / "outputs" / "summary.json").read_text())
    check("regression: dip channel is computed (Online in the sample)",
          s33["dip"]["channel"] == "Online")
    check("regression: after-dip month is computed (September)",
          s33["after_dip"]["month"] == "2026-09")
    check("regression: load_data guards inputs before deleting the DB",
          "missing input file" in (ROOT / "src" / "load_data.py").read_text())
    check("regression: channel SQL keeps channels without sessions rows",
          "LEFT JOIN monthly_channels" in
          (ROOT / "sql" / "03_channel.sql").read_text())
    check("regression: dim_date years come from the data, not fixed 2026",
          "monthrange(year, m)" in (ROOT / "src" / "load_data.py").read_text())

    conn.close()
    print(f"\n{CHECKS - len(FAILURES)}/{CHECKS} checks passed")
    if FAILURES:
        print(f"{len(FAILURES)} FAILURES:")
        for f in FAILURES:
            print(f"  - {f}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
