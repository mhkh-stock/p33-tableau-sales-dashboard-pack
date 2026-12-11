"""P33 — build the Tableau workbook template (tableau/sales_dashboard.twb).

Generates a real, well-formed Tableau workbook (.twb, XML) from the
pack's own data: the column list is read from data/raw/daily_sales.csv
(never typed), the KPI text zone is filled from outputs/summary.json
(recomputed, never typed), and the calculated fields implement the
same KPI definitions as sql/01_monthly_kpi.sql.

What the .twb is — honestly: a Tableau Desktop TEMPLATE. It carries
the full data connection (a text-file connection to the packaged
daily_sales.csv), the six calculated fields, three worksheets
(Monthly Revenue Trend, Category Mix, Channel & Region) and one
dashboard (Sales Dashboard) with a KPI text zone. It was generated
here, not clicked together in Tableau Desktop, and no Tableau
Desktop is installed on this machine — so it has NOT been opened in
Tableau. tableau/build_guide.md says exactly that, gives the
open-and-verify steps (including re-pointing the file connection on
first open, which Tableau asks for on any machine that is not this
one), and lists the verification table the dashboard must show.
src/checks.py proves the file parses as well-formed XML, names the
right worksheets and dashboard, connects to the right file, defines
every CSV column, and carries the right KPI figures in its text zone.

Usage:  python3 src/build_tableau.py
"""
import csv
import json
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CSV = ROOT / "data" / "raw" / "daily_sales.csv"
SUMMARY = ROOT / "outputs" / "summary.json"
OUT = ROOT / "tableau" / "sales_dashboard.twb"

DS_NAME = "federated.ravi_traders_33"
TEXTSCAN_NAME = "textscan.ravi_traders_33"

# CSV column -> Tableau datatype / role / type
COL_TYPES = {
    "order_id": ("string", "dimension", "nominal"),
    "sale_date": ("date", "dimension", "ordinal"),
    "customer_id": ("string", "dimension", "nominal"),
    "customer_type": ("string", "dimension", "nominal"),
    "channel": ("string", "dimension", "nominal"),
    "region": ("string", "dimension", "nominal"),
    "product": ("string", "dimension", "nominal"),
    "category": ("string", "dimension", "nominal"),
    "qty": ("integer", "measure", "quantitative"),
    "unit_price_pkr": ("real", "measure", "quantitative"),
    "unit_cost_pkr": ("real", "measure", "quantitative"),
    "line_amount_pkr": ("real", "measure", "quantitative"),
    "returned": ("integer", "dimension", "ordinal"),
}

# Calculated fields: name -> (datatype, formula). All of them run on
# daily_sales.csv alone; the conversion % field lives in
# tableau/calculated_fields.md because it needs the monthly_channels
# table joined in (sessions are not in the sale lines).
CALCULATED_FIELDS = [
    ("Net Revenue", "real",
     "IF [returned] = 0 THEN [line_amount_pkr] ELSE 0 END"),
    ("Gross Profit (kept)", "real",
     "IF [returned] = 0 THEN ([unit_price_pkr] - [unit_cost_pkr]) * [qty] "
     "ELSE 0 END"),
    ("Returns Amount", "real",
     "IF [returned] = 1 THEN [line_amount_pkr] ELSE 0 END"),
    ("Gross Margin %", "real",
     "SUM([Gross Profit (kept)]) / SUM([Net Revenue])"),
    ("Orders", "integer",
     "COUNTD([order_id])"),
    ("Avg Order Value", "real",
     "SUM([Net Revenue]) / COUNTD([order_id])"),
]

# Worksheets: name -> (columns-shelf fields, rows-shelf fields)
# The shelf fields are the Tableau shelf layout the build guide
# reproduces step by step; column-instance elements in the .twb
# carry the same layout.
WORKSHEETS = [
    ("Monthly Revenue Trend",
     [("sale_date", "Month")],
     [("Net Revenue", None)]),
    ("Category Mix",
     [("category", None)],
     [("Net Revenue", None), ("Gross Margin %", None)]),
    ("Channel & Region",
     [("channel", None), ("region", None)],
     [("Net Revenue", None)]),
]


def money(n):
    return f"PKR {n:,.0f}"


def col_el(name, datatype, role, type_):
    return ET.Element("column", {
        "datatype": datatype, "name": f"[{name}]",
        "role": role, "type": type_,
    })


def calc_el(name, datatype, formula):
    el = ET.Element("column", {
        "caption": name, "datatype": datatype,
        "name": f"[Calculation_{name}]", "role": "measure",
        "type": "quantitative",
    })
    ET.SubElement(el, "calculation", {"class": "tableau", "formula": formula})
    return el


def instance_el(field, derivation=None):
    attrs = {"column": f"[{field}]",
             "name": f"[{field}:qk]",
             "type": "quantitative"}
    if derivation:
        attrs["derivation"] = derivation
    return ET.Element("column-instance", attrs)


def build_datasource(columns):
    ds = ET.Element("datasource", {
        "caption": "daily_sales", "inline": "true",
        "name": DS_NAME, "version": "18.1",
    })
    conn = ET.SubElement(ds, "connection", {"class": "federated"})
    named = ET.SubElement(conn, "named-connections")
    nc = ET.SubElement(named, "named-connection", {
        "caption": "daily_sales.csv", "name": TEXTSCAN_NAME,
    })
    # The connection points at the packaged CSV by repo-relative path.
    # Tableau Desktop stores absolute paths; on first open on the
    # client's machine it asks to locate the file — the build guide
    # covers that step. The relative path is the honest template
    # choice: no machine-specific path is baked in.
    ET.SubElement(nc, "connection", {
        "class": "textscan",
        "dbname": "data/raw/daily_sales.csv",
    })
    for name in columns:
        datatype, role, type_ = COL_TYPES.get(
            name, ("string", "dimension", "nominal"))
        ds.append(col_el(name, datatype, role, type_))
    for name, datatype, formula in CALCULATED_FIELDS:
        ds.append(calc_el(name, datatype, formula))
    # The datasource-dependencies block tells Tableau which fields
    # the worksheets below use; the columns are the same definitions
    # as above, referenced by name.
    deps = ET.SubElement(ds, "datasource-dependencies", {"datasource": DS_NAME})
    for name in columns:
        datatype, role, type_ = COL_TYPES.get(
            name, ("string", "dimension", "nominal"))
        deps.append(col_el(name, datatype, role, type_))
    return ds


def build_worksheet(name, cols_shelf, rows_shelf):
    ws = ET.Element("worksheet", {"name": name})
    table = ET.SubElement(ws, "table")
    view = ET.SubElement(table, "view")
    deps = ET.SubElement(view, "datasource-dependencies",
                         {"datasource": DS_NAME})
    seen = set()
    for field, derivation in cols_shelf + rows_shelf:
        if field in COL_TYPES:
            datatype, role, type_ = COL_TYPES[field]
        else:  # a calculated field
            datatype = next(d for n, d, _ in CALCULATED_FIELDS if n == field)
            role, type_ = "measure", "quantitative"
            field = f"Calculation_{field}"
        if field not in seen:
            seen.add(field)
            deps.append(col_el(field, datatype, role, type_))
    for field, derivation in cols_shelf + rows_shelf:
        if field not in COL_TYPES:
            field = f"Calculation_{field}"
        deps.append(instance_el(field, derivation))
    ET.SubElement(view, "datasource", {"name": DS_NAME})
    return ws


def build_dashboard(summary):
    ann = summary["annual"]
    dip = summary["dip"]
    drv = summary["recovery_driver"]
    ci = summary["counter_intuitive"]
    dash = ET.Element("dashboard", {"name": "Sales Dashboard"})
    ET.SubElement(dash, "layout-options")
    zones = ET.SubElement(dash, "zones")
    root = ET.SubElement(zones, "zone", {
        "h": "100000", "id": "1", "type": "layout-basic",
        "w": "100000", "x": "0", "y": "0",
    })
    # KPI text zone across the top of the dashboard.
    text_zone = ET.SubElement(root, "zone", {
        "h": "14000", "id": "2", "type": "text",
        "w": "100000", "x": "0", "y": "0",
    })
    ftext = ET.SubElement(text_zone, "formatted-text")
    kpi_lines = [
        (f"Ravi Traders — Sales Dashboard (SAMPLE, {summary['period']})", True),
        (f"Annual net revenue {money(ann['net_revenue_pkr'])} across "
         f"{ann['orders']:,} orders at {ann['gross_margin_pct']:.1f}% gross "
         f"margin.", False),
        (f"Best month: {summary['best_month']['name']} "
         f"{money(summary['best_month']['net_revenue_pkr'])}  ·  Weakest: "
         f"{summary['worst_month']['name']} "
         f"{money(summary['worst_month']['net_revenue_pkr'])}  ·  "
         f"The dip: {dip['name']} {dip['revenue_mom_pct']:+.1f}% MoM, "
         f"{dip['channel']} conversion "
         f"{dip['channel_conversion_pct']:.1f}% with only "
         f"{dip['channel_orders']} {dip['channel']} orders.", False),
        (f"Recovery driver: {drv['channel']} "
         f"{drv['growth_pct']:+.1f}% H1→H2 "
         f"({money(drv['h1_revenue_pkr'])} → {money(drv['h2_revenue_pkr'])})"
         f"  ·  Finding: "
         f"{ci['top_revenue_region']} is "
         f"{ci['top_revenue_region_share_pct']:.1f}% of revenue at "
         f"{ci['top_revenue_region_margin_pct']:.1f}% margin, while "
         f"{ci['top_margin_region']} keeps "
         f"{ci['top_margin_region_margin_pct']:.1f}%.", False),
        ("SAMPLE — Ravi Traders is fictional; every figure above is "
         "recomputed from the loaded sale lines. Open the workbook in "
         "Tableau Desktop and point the connection at data/raw/daily_sales.csv "
         "when asked.", False),
    ]
    for text, bold in kpi_lines:
        run = ET.SubElement(ftext, "run", {
            "fontcolor": "#1F3864" if bold else "#404040",
            "fontname": "Tableau",
            "fontsize": "14" if bold else "11",
        })
        if bold:
            run.set("fontbold", "true")
        run.text = text + "\n"
    # The three worksheets, side by side under the text zone.
    widths = [33334, 33333, 33333]
    x = 0
    for i, (name, _c, _r) in enumerate(WORKSHEETS):
        ET.SubElement(root, "zone", {
            "h": "86000", "id": str(3 + i), "name": name,
            "type": "worksheet", "w": str(widths[i]),
            "x": str(x), "y": "14000",
        })
        x += widths[i]
    return dash


def main():
    with open(CSV, newline="") as f:
        columns = next(csv.reader(f))
    summary = json.loads(SUMMARY.read_text())

    wb = ET.Element("workbook", {
        "source-build": "2023.3.0",
        "source-platform": "win",
        "version": "18.1",
        "xmlns:user": "http://www.tableausoftware.com/xml/user",
    })
    prefs = ET.SubElement(wb, "preferences")
    ET.SubElement(prefs, "preference", {
        "name": "ui.locale", "value": "en_GB",
    })
    datasources = ET.SubElement(wb, "datasources")
    datasources.append(build_datasource(columns))
    worksheets = ET.SubElement(wb, "worksheets")
    for name, cols_shelf, rows_shelf in WORKSHEETS:
        worksheets.append(build_worksheet(name, cols_shelf, rows_shelf))
    dashboards = ET.SubElement(wb, "dashboards")
    dashboards.append(build_dashboard(summary))
    windows = ET.SubElement(wb, "windows")
    ET.SubElement(windows, "window", {
        "class": "dashboard", "name": "Sales Dashboard",
    })
    for name, _c, _r in WORKSHEETS:
        ET.SubElement(windows, "window", {
            "class": "worksheet", "name": name,
        })

    tree = ET.ElementTree(wb)
    ET.indent(tree, space="  ")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    tree.write(OUT, encoding="utf-8", xml_declaration=True)
    # ElementTree writes the declaration as <?xml version='1.0'
    # encoding='utf-8'?> — Tableau accepts it; checks.py re-parses
    # the file to prove it is well-formed.
    print(f"wrote {OUT.name} — {len(columns)} data columns, "
          f"{len(CALCULATED_FIELDS)} calculated fields, "
          f"{len(WORKSHEETS)} worksheets + 1 dashboard")


if __name__ == "__main__":
    main()
