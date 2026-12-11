"""P33 — build the sales dashboard pack PDF (reportlab).

A 2–3 page report the owner can print or forward: the year's story
in five beats — Situation → Complication → Turning point →
Resolution → 3 decisions — with the three charts as proof. Every
number comes from outputs/summary.json (which comes from the DB) —
nothing is typed here.

Usage:  python3 src/build_report.py
"""
import json
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (Image, Paragraph, SimpleDocTemplate,
                                Spacer, Table, TableStyle)

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "outputs" / "sales_dashboard_SAMPLE.pdf"

NAVY = colors.HexColor("#1F3864")
TEAL = colors.HexColor("#2E7D6F")
GREEN = colors.HexColor("#1F7A3A")
AMBER = colors.HexColor("#C77D00")
RED = colors.HexColor("#B3261E")
GREY = colors.HexColor("#404040")
LIGHT = colors.HexColor("#E8EDF3")
GREEN_BG = colors.HexColor("#D9EAD3")
AMBER_BG = colors.HexColor("#FCE5CD")
RED_BG = colors.HexColor("#F4CCCC")

RAG_FILL = {"GREEN": GREEN_BG, "AMBER": AMBER_BG, "RED": RED_BG}
RAG_FONT = {"GREEN": GREEN, "AMBER": AMBER, "RED": RED}


def money(n):
    return f"PKR {n:,.0f}"


def pct(x):
    return f"{x:+.1f}%"


def main():
    s = json.loads((ROOT / "outputs" / "summary.json").read_text())
    ann = s["annual"]
    story = s["story"]
    dip = s["dip"]
    drv = s["recovery_driver"]
    ci = s["counter_intuitive"]

    styles = {
        "title": ParagraphStyle("title", fontName="Helvetica-Bold",
                                fontSize=17, leading=20, textColor=NAVY),
        "sub": ParagraphStyle("sub", fontName="Helvetica", fontSize=9.5,
                              leading=12, textColor=GREY),
        "h": ParagraphStyle("h", fontName="Helvetica-Bold", fontSize=11,
                            leading=13, textColor=NAVY, spaceBefore=8,
                            spaceAfter=3),
        "body": ParagraphStyle("body", fontName="Helvetica", fontSize=9.5,
                               leading=13.5, textColor=colors.black,
                               spaceAfter=4),
        "cell": ParagraphStyle("cell", fontName="Helvetica", fontSize=9,
                               leading=11),
        "cellb": ParagraphStyle("cellb", fontName="Helvetica-Bold",
                                 fontSize=9, leading=11),
        "cellc": ParagraphStyle("cellc", fontName="Helvetica", fontSize=9,
                                leading=11, alignment=1),
        "cellcb": ParagraphStyle("cellcb", fontName="Helvetica-Bold",
                                 fontSize=9, leading=11, alignment=1),
        "foot": ParagraphStyle("foot", fontName="Helvetica", fontSize=8,
                               leading=10, textColor=GREY),
    }

    kpi_rows = [
        ("Annual net revenue", money(ann["net_revenue_pkr"]),
         f"{ann['orders']:,} orders", f"{ann['gross_margin_pct']:.1f}% margin"),
        (f"Best month — {s['best_month']['name']}",
         money(s["best_month"]["net_revenue_pkr"]),
         f"{s['best_month']['orders']} orders",
         f"{s['best_month']['gross_margin_pct']:.1f}% margin"),
        (f"Weakest month — {s['worst_month']['name']}",
         money(s["worst_month"]["net_revenue_pkr"]),
         f"{s['worst_month']['orders']} orders",
         f"{s['worst_month']['gross_margin_pct']:.1f}% margin"),
        (f"The dip — {dip['name']}", money(dip["net_revenue_pkr"]),
         f"{dip['revenue_mom_pct']:+.1f}% MoM",
         f"{dip['channel']} conversion {dip['channel_conversion_pct']:.1f}%"),
        (f"Recovery driver — {drv['channel']}", money(drv["h2_revenue_pkr"]),
         f"H1 {money(drv['h1_revenue_pkr'])} → H2",
         f"{drv['growth_pct']:+.1f}% H1→H2"),
        (f"Biggest region — {ci['top_revenue_region']}",
         money(ci["top_revenue_region_pkr"]),
         f"{ci['top_revenue_region_share_pct']:.1f}% of revenue",
         f"{ci['top_revenue_region_margin_pct']:.1f}% margin"),
    ]
    header = [Paragraph("<b>Headline</b>", styles["cellc"]),
              Paragraph("<b>Figure</b>", styles["cellc"]),
              Paragraph("<b>Scale</b>", styles["cellc"]),
              Paragraph("<b>What it means</b>", styles["cellc"])]
    table_data = [header]
    for label, fig, scale, mean in kpi_rows:
        table_data.append([
            Paragraph(label, styles["cell"]),
            Paragraph(f"<b>{fig}</b>", styles["cellc"]),
            Paragraph(scale, styles["cellc"]),
            Paragraph(mean, styles["cellc"]),
        ])
    kpi_table = Table(table_data, colWidths=[150, 110, 105, 125])
    kpi_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#BFBFBF")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT]),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))

    def section(heading, text):
        return [Paragraph(heading, styles["h"]),
                Paragraph(text, styles["body"])]

    story_flow = [
        Paragraph("Ravi Traders — the year in numbers", styles["title"]),
        Paragraph(f"Tableau Sales Dashboard Pack  ·  {s['period']}  ·  "
                  "SAMPLE data — fictional retail shop, Lahore",
                  styles["sub"]),
        Paragraph(f"The year in one line: Ravi Traders took "
                  f"{money(ann['net_revenue_pkr'])} across "
                  f"{ann['orders']:,} orders at "
                  f"{ann['gross_margin_pct']:.1f}% gross margin — but the "
                  f"year was not a straight line. It started climbing, fell "
                  f"{dip['revenue_mom_pct']:.1f}% in {dip['name'].split()[0]}, "
                  f"and came back through {drv['channel']} to finish with "
                  f"{s['best_month']['name'].split()[0]}, "
                  f"the biggest month, at "
                  f"{money(s['best_month']['net_revenue_pkr'])}.",
                  styles["body"]),
        kpi_table,
        Image(str(ROOT / "outputs" / "monthly_revenue_trend.png"),
              width=490, height=215),
    ]
    story_flow += section("1 · Situation — a climbing start",
                          story["situation"])
    story_flow += section(f"2 · Complication — the {dip['name'].split()[0]} dip",
                          story["complication"])
    story_flow += [
        Image(str(ROOT / "outputs" / "channel_region_comparison.png"),
              width=490, height=353),
    ]
    story_flow += section(f"3 · Turning point — {s['turning_point']['name'].split()[0]}",
                          story["turning_point"])
    story_flow += section("4 · Resolution — the second half",
                          story["resolution"])
    story_flow += [
        Image(str(ROOT / "outputs" / "category_revenue_vs_margin.png"),
              width=490, height=215),
    ]
    story_flow += section("5 · The finding that changes the plan",
                          story["counter_intuitive"])
    story_flow += [
        Paragraph("Three decisions", styles["h"]),
    ]
    for j, d in enumerate(s["decisions"], start=1):
        story_flow.append(Paragraph(
            f"<b>{j}. {d['decision']}</b><br/>{d['why']}<br/>"
            f"<i>Do this: {d['action']}</i>", styles["body"]))
    story_flow.append(Paragraph("What needs watching", styles["h"]))
    for item in s["attention"]:
        story_flow.append(Paragraph("•  " + item, styles["body"]))
    story_flow.append(Spacer(1, 4 * mm))
    story_flow.append(Paragraph(
        f"SAMPLE — Ravi Traders is fictional; the {ann['sale_lines']} sale lines, the "
        "targets, the 2025 history and the channel sessions are generated "
        "with seed 33. What is real is the method: every number above is "
        "recomputed from the loaded lines (monthly_kpi in the SQLite "
        "database), the same figures appear as live formulas in the "
        "Excel dashboard, and the Tableau workbook in tableau/ shows "
        "the same three worksheets. The story is not asserted — each "
        "beat is a computed fact: the dip is the largest month-on-month "
        "fall, the recovery driver is the channel with the largest "
        "H2−H1 growth, and the counter-intuitive finding is the "
        "top-revenue region's margin against the top-margin region's "
        "share.",
        styles["foot"]))

    doc = SimpleDocTemplate(str(OUT), pagesize=A4,
                            leftMargin=18 * mm, rightMargin=18 * mm,
                            topMargin=14 * mm, bottomMargin=12 * mm,
                            title="Ravi Traders — Tableau Sales Dashboard Pack (SAMPLE)",
                            author="Muhammad Hashir")
    doc.build(story_flow)
    print(f"wrote {OUT.name}")


if __name__ == "__main__":
    main()
