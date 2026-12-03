"""P33 — build the Sales Dashboard workbook (openpyxl, live formulas).

Sheets:
  Dashboard         — the year on one page: KPI cards, best/worst
                      month via _xlfn.MAXIFS / _xlfn.MINIFS, average
                      month via _xlfn.AGGREGATE, the two headline
                      charts embedded, the story in one paragraph,
                      the 3 decisions
  Monthly Story     — 12 months; values from the DB, derived columns
                      as LIVE formulas (AOV, margin %, returns %,
                      repeat %, MoM %, YoY %)
  Category & Margin — monthly net revenue + gross profit by category,
                      totals + share % + margin % as formulas
  Channels & Regions — monthly revenue, share %, sessions, orders
                      and conversion % by channel (formulas where
                      derived) + the same by region, with margins
  Data Dictionary   — every column, every KPI definition, the story
                      rules, the _xlfn. note

The Dashboard's best/worst/average lookups use the post-2007
functions MAXIFS, MINIFS and AGGREGATE, written with the _xlfn.
prefix so LibreOffice recalculates them (openpyxl writes the
prefix verbatim; Excel reads the same form). src/checks.py
recalculates the workbook in LibreOffice and compares every one
of those values with an independent recompute.
Usage:  python3 src/build_workbook.py
"""
import json
import math
import sqlite3
from pathlib import Path

from openpyxl import Workbook
from openpyxl.drawing.image import Image as XLImage
from openpyxl.formatting.rule import CellIsRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "processed" / "ravi.db"
OUT = ROOT / "outputs" / "sales_dashboard_SAMPLE.xlsx"

NAVY = "1F3864"
TEAL = "2E7D6F"
NAVY_FILL = PatternFill("solid", fgColor=NAVY)
TEAL_FILL = PatternFill("solid", fgColor=TEAL)
LIGHT_FILL = PatternFill("solid", fgColor="E8EDF3")
GREEN_FILL = PatternFill("solid", fgColor="D9EAD3")
AMBER_FILL = PatternFill("solid", fgColor="FCE5CD")
RED_FILL = PatternFill("solid", fgColor="F4CCCC")
WHITE_FONT = Font(color="FFFFFF", bold=True, size=12)
TITLE_FONT = Font(color=NAVY, bold=True, size=18)
SUB_FONT = Font(color="404040", size=11)
HEAD_FONT = Font(color="FFFFFF", bold=True, size=11)
BODY_FONT = Font(size=11)
SMALL_FONT = Font(size=10, color="404040")
THIN = Side(style="thin", color="BFBFBF")
BOX = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
PKR_FMT = '#,##0'
PCT_FMT = '0.0%'
PCT2_FMT = '0.00%'

MONTH_NAMES = {"01": "Jan", "02": "Feb", "03": "Mar", "04": "Apr",
               "05": "May", "06": "Jun", "07": "Jul", "08": "Aug",
               "09": "Sep", "10": "Oct", "11": "Nov", "12": "Dec"}
CATEGORIES = ["Electronics", "Home & Kitchen", "Groceries",
              "Clothing", "Beauty & Care"]
CHANNELS = ["Store", "Online", "WhatsApp"]
REGIONS = ["Lahore", "Islamabad", "Rawalpindi", "Faisalabad", "Multan"]


def money(n):
    return f"PKR {n:,.0f}"


def rag_rules(ws, cell_range):
    ws.conditional_formatting.add(
        cell_range, CellIsRule(operator="equal", formula=['"GREEN"'],
                               fill=GREEN_FILL))
    ws.conditional_formatting.add(
        cell_range, CellIsRule(operator="equal", formula=['"AMBER"'],
                               fill=AMBER_FILL))
    ws.conditional_formatting.add(
        cell_range, CellIsRule(operator="equal", formula=['"RED"'],
                               fill=RED_FILL))


def style_header(ws, row, ncols):
    for c in range(1, ncols + 1):
        cell = ws.cell(row=row, column=c)
        cell.fill = NAVY_FILL
        cell.font = HEAD_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center",
                                   wrap_text=True)
        cell.border = BOX


def main():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    kpi = [dict(r) for r in conn.execute(
        "SELECT * FROM monthly_kpi ORDER BY month")]
    targets = [dict(r) for r in conn.execute(
        "SELECT * FROM monthly_targets ORDER BY month")]
    prior = {r["month"]: dict(r) for r in conn.execute(
        "SELECT * FROM monthly_prior_year")}
    cat = [dict(r) for r in conn.execute(
        "SELECT * FROM category_monthly ORDER BY month, net_revenue_pkr DESC")]
    chan = [dict(r) for r in conn.execute(
        "SELECT * FROM channel_monthly ORDER BY month, net_revenue_pkr DESC")]
    regm = [dict(r) for r in conn.execute(
        "SELECT * FROM region_monthly ORDER BY month, net_revenue_pkr DESC")]
    conn.close()
    summary = json.loads((ROOT / "outputs" / "summary.json").read_text())
    dip_row = 2 + int(summary["dip"]["month"][5:]) - 1  # August -> 9
    dip_name = summary["dip"]["name"].split()[0]  # "August"

    wb = Workbook()

    # ================= Monthly Story =================
    ws = wb.active
    ws.title = "Monthly Story"
    headers = ["Month", "Net revenue (PKR)", "Orders", "Avg order value (PKR)",
               "Gross profit (PKR)", "Gross margin %", "Gross sales (PKR)",
               "Returns (PKR)", "Returns rate %", "New customers",
               "Repeat customers", "Repeat rate %",
               "Prior-year revenue (PKR)", "YoY revenue %", "MoM revenue %"]
    ws.append(headers)
    style_header(ws, 1, len(headers))
    for i, k in enumerate(kpi):
        r = i + 2
        ws.cell(row=r, column=1,
               value=f"{MONTH_NAMES[k['month'][5:]]} {k['month'][:4]}")
        ws.cell(row=r, column=2, value=k["net_revenue_pkr"])
        ws.cell(row=r, column=3, value=k["orders"])
        ws.cell(row=r, column=4, value=f"=IF(C{r}=0,\"\",B{r}/C{r})")
        ws.cell(row=r, column=5, value=k["gross_profit_pkr"])
        ws.cell(row=r, column=6, value=f"=IF(B{r}=0,\"\",E{r}/B{r})")
        ws.cell(row=r, column=7, value=k["gross_sales_pkr"])
        ws.cell(row=r, column=8, value=k["returns_pkr"])
        ws.cell(row=r, column=9, value=f"=IF(G{r}=0,\"\",H{r}/G{r})")
        ws.cell(row=r, column=10, value=k["new_customers"])
        ws.cell(row=r, column=11, value=k["repeat_customers"])
        ws.cell(row=r, column=12, value=f"=IF((J{r}+K{r})=0,\"\",K{r}/(J{r}+K{r}))")
        ws.cell(row=r, column=13, value=prior["2025-" + k["month"][5:]]["revenue_pkr"])
        ws.cell(row=r, column=14, value=f"=IF(M{r}=0,\"\",(B{r}-M{r})/M{r})")
        ws.cell(row=r, column=15,
               value=None if i == 0 else f"=IF(B{r-1}=0,\"\",(B{r}-B{r-1})/B{r-1})")
        for c in (2, 5, 7, 8, 13):
            ws.cell(row=r, column=c).number_format = PKR_FMT
        ws.cell(row=r, column=4).number_format = PKR_FMT
        for c in (6, 9, 12, 14, 15):
            ws.cell(row=r, column=c).number_format = PCT_FMT
        for c in range(1, len(headers) + 1):
            ws.cell(row=r, column=c).border = BOX
            ws.cell(row=r, column=c).font = BODY_FONT
    r = 14
    ws.cell(row=r, column=1, value="2026 TOTAL").font = Font(bold=True, size=11)
    for c, f in ((2, "=SUM(B2:B13)"), (3, "=SUM(C2:C13)"),
                 (5, "=SUM(E2:E13)"), (7, "=SUM(G2:G13)"),
                 (8, "=SUM(H2:H13)"), (10, "=SUM(J2:J13)"),
                 (13, "=SUM(M2:M13)")):
        ws.cell(row=r, column=c, value=f).font = Font(bold=True, size=11)
        ws.cell(row=r, column=c).number_format = PKR_FMT
    ws.cell(row=r, column=4, value="=IF(C14=0,\"\",B14/C14)").number_format = PKR_FMT
    ws.cell(row=r, column=6, value="=IF(B14=0,\"\",E14/B14)").number_format = PCT_FMT
    ws.cell(row=r, column=9, value="=IF(G14=0,\"\",H14/G14)").number_format = PCT_FMT
    ws.cell(row=r, column=14, value="=IF(M14=0,\"\",(B14-M14)/M14)").number_format = PCT_FMT
    for c in range(1, len(headers) + 1):
        ws.cell(row=r, column=c).border = BOX
        ws.cell(row=r, column=c).fill = LIGHT_FILL
    widths = [14, 18, 10, 18, 18, 13, 18, 15, 13, 14, 15, 12, 20, 12, 12]
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = "A2"
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 1

    # ================= Category & Margin =================
    wc = wb.create_sheet("Category & Margin")
    cheaders = (["Month"] + [f"{c} revenue (PKR)" for c in CATEGORIES]
                + ["Total (PKR)"]
                + [f"{c} profit (PKR)" for c in CATEGORIES]
                + ["Total profit (PKR)"]
                + [f"{c} margin" for c in CATEGORIES]
                + ["Blended margin"])
    wc.append(cheaders)
    style_header(wc, 1, len(cheaders))
    cat_map = {(c["month"], c["category"]): c for c in cat}
    for i, k in enumerate(kpi):
        r = i + 2
        wc.cell(row=r, column=1,
               value=f"{MONTH_NAMES[k['month'][5:]]} {k['month'][:4]}")
        for j, cname in enumerate(CATEGORIES):
            row = cat_map.get((k["month"], cname))
            wc.cell(row=r, column=2 + j, value=row["net_revenue_pkr"] if row else 0)
            wc.cell(row=r, column=8 + j, value=row["gross_profit_pkr"] if row else 0)
        wc.cell(row=r, column=7, value=f"=SUM(B{r}:F{r})")
        wc.cell(row=r, column=13, value=f"=SUM(H{r}:L{r})")
        for j in range(5):
            rev_col = get_column_letter(2 + j)
            prof_col = get_column_letter(8 + j)
            wc.cell(row=r, column=14 + j,
                   value=f"=IF({rev_col}{r}=0,\"\",{prof_col}{r}/{rev_col}{r})")
        wc.cell(row=r, column=19, value=f"=IF(G{r}=0,\"\",M{r}/G{r})")
        for c in range(1, len(cheaders) + 1):
            cell = wc.cell(row=r, column=c)
            cell.border = BOX
            cell.font = BODY_FONT
            if 2 <= c <= 13:
                cell.number_format = PKR_FMT
            if c >= 14:
                cell.number_format = PCT_FMT
    r = 14
    wc.cell(row=r, column=1, value="2026 TOTAL").font = Font(bold=True, size=11)
    for j in range(5):
        rev_col = get_column_letter(2 + j)
        prof_col = get_column_letter(8 + j)
        wc.cell(row=r, column=2 + j, value=f"=SUM({rev_col}2:{rev_col}13)")
        wc.cell(row=r, column=8 + j, value=f"=SUM({prof_col}2:{prof_col}13)")
        wc.cell(row=r, column=14 + j,
               value=f"=IF({rev_col}14=0,\"\",{prof_col}14/{rev_col}14)")
    wc.cell(row=r, column=7, value="=SUM(G2:G13)")
    wc.cell(row=r, column=13, value="=SUM(M2:M13)")
    wc.cell(row=r, column=19, value="=IF(G14=0,\"\",M14/G14)")
    for c in range(1, len(cheaders) + 1):
        cell = wc.cell(row=r, column=c)
        cell.border = BOX
        cell.fill = LIGHT_FILL
        cell.font = Font(bold=True, size=11)
        if 2 <= c <= 13:
            cell.number_format = PKR_FMT
        if c >= 14:
            cell.number_format = PCT_FMT
    for i, w in enumerate([14] + [17] * 12 + [13] * 6, start=1):
        wc.column_dimensions[get_column_letter(i)].width = w
    wc.freeze_panes = "A2"
    wc.sheet_properties.pageSetUpPr.fitToPage = True
    wc.page_setup.orientation = "landscape"
    wc.page_setup.fitToWidth = 1
    wc.page_setup.fitToHeight = 1

    # ================= Channels & Regions =================
    wh = wb.create_sheet("Channels & Regions")
    hheaders = (["Month"]
                + [f"{c} revenue (PKR)" for c in CHANNELS] + ["Total (PKR)"]
                + [f"{c} share" for c in CHANNELS]
                + [f"{c} orders" for c in CHANNELS]
                + [f"{c} sessions" for c in CHANNELS]
                + [f"{c} conversion" for c in CHANNELS])
    wh.append(hheaders)
    style_header(wh, 1, len(hheaders))
    chan_map = {(c["month"], c["channel"]): c for c in chan}
    for i, k in enumerate(kpi):
        r = i + 2
        wh.cell(row=r, column=1,
               value=f"{MONTH_NAMES[k['month'][5:]]} {k['month'][:4]}")
        for j, chname in enumerate(CHANNELS):
            row = chan_map.get((k["month"], chname))
            wh.cell(row=r, column=2 + j,
                   value=row["net_revenue_pkr"] if row else 0)
            wh.cell(row=r, column=9 + j, value=row["orders"] if row else 0)
            wh.cell(row=r, column=12 + j, value=row["sessions"] if row else 0)
        wh.cell(row=r, column=5, value=f"=SUM(B{r}:D{r})")
        for j in range(3):
            rev_col = get_column_letter(2 + j)
            wh.cell(row=r, column=6 + j,
                   value=f"=IF($E{r}=0,\"\",{rev_col}{r}/$E{r})")
            ord_col = get_column_letter(9 + j)
            ses_col = get_column_letter(12 + j)
            wh.cell(row=r, column=15 + j,
                   value=f"=IF({ses_col}{r}=0,\"\",{ord_col}{r}/{ses_col}{r})")
        for c in range(1, len(hheaders) + 1):
            cell = wh.cell(row=r, column=c)
            cell.border = BOX
            cell.font = BODY_FONT
            if 2 <= c <= 5:
                cell.number_format = PKR_FMT
            if 6 <= c <= 8 or c >= 15:
                cell.number_format = PCT_FMT
    r = 14
    wh.cell(row=r, column=1, value="2026 TOTAL").font = Font(bold=True, size=11)
    for j in range(3):
        rev_col = get_column_letter(2 + j)
        ord_col = get_column_letter(9 + j)
        ses_col = get_column_letter(12 + j)
        wh.cell(row=r, column=2 + j, value=f"=SUM({rev_col}2:{rev_col}13)")
        wh.cell(row=r, column=6 + j, value=f"=IF($E14=0,\"\",{rev_col}14/$E14)")
        wh.cell(row=r, column=9 + j, value=f"=SUM({ord_col}2:{ord_col}13)")
        wh.cell(row=r, column=12 + j, value=f"=SUM({ses_col}2:{ses_col}13)")
        wh.cell(row=r, column=15 + j,
               value=f"=IF({ses_col}14=0,\"\",{ord_col}14/{ses_col}14)")
    wh.cell(row=r, column=5, value="=SUM(E2:E13)")
    for c in range(1, len(hheaders) + 1):
        cell = wh.cell(row=r, column=c)
        cell.border = BOX
        cell.fill = LIGHT_FILL
        cell.font = Font(bold=True, size=11)
        if 2 <= c <= 5:
            cell.number_format = PKR_FMT
        if 6 <= c <= 8 or c >= 15:
            cell.number_format = PCT_FMT
    for i, w in enumerate([14] + [17] * 4 + [12] * 3 + [12] * 3 + [13] * 3 + [13] * 3,
                          start=1):
        wh.column_dimensions[get_column_letter(i)].width = w
    wh.freeze_panes = "A2"
    wh.sheet_properties.pageSetUpPr.fitToPage = True
    wh.page_setup.orientation = "landscape"
    wh.page_setup.fitToWidth = 1
    wh.page_setup.fitToHeight = 1

    # ---- region block, same sheet, rows 16-29 ----
    rheaders = (["Month"] + [f"{c} revenue (PKR)" for c in REGIONS]
                + ["Total (PKR)"]
                + [f"{c} profit (PKR)" for c in REGIONS]
                + ["Total profit (PKR)"]
                + [f"{c} margin" for c in REGIONS]
                + ["Blended margin"])
    wh.append([])  # row 15 blank
    wh.append(rheaders)  # row 16
    style_header(wh, 16, len(rheaders))
    reg_map = {(c["month"], c["region"]): c for c in regm}
    for i, k in enumerate(kpi):
        r = i + 17
        wh.cell(row=r, column=1,
               value=f"{MONTH_NAMES[k['month'][5:]]} {k['month'][:4]}")
        for j, rname in enumerate(REGIONS):
            row = reg_map.get((k["month"], rname))
            # A region with no sale lines that month (August 2026,
            # Multan) is shown as 0 — a missing month is never filled
            # with an invented sale.
            wh.cell(row=r, column=2 + j, value=row["net_revenue_pkr"] if row else 0)
            wh.cell(row=r, column=8 + j, value=row["gross_profit_pkr"] if row else 0)
        wh.cell(row=r, column=7, value=f"=SUM(B{r}:F{r})")
        wh.cell(row=r, column=13, value=f"=SUM(H{r}:L{r})")
        for j in range(5):
            rev_col = get_column_letter(2 + j)
            prof_col = get_column_letter(8 + j)
            wh.cell(row=r, column=14 + j,
                   value=f"=IF({rev_col}{r}=0,\"\",{prof_col}{r}/{rev_col}{r})")
        wh.cell(row=r, column=19, value=f"=IF(G{r}=0,\"\",M{r}/G{r})")
        for c in range(1, len(rheaders) + 1):
            cell = wh.cell(row=r, column=c)
            cell.border = BOX
            cell.font = BODY_FONT
            if 2 <= c <= 13:
                cell.number_format = PKR_FMT
            if c >= 14:
                cell.number_format = PCT_FMT
    r = 29
    wh.cell(row=r, column=1, value="2026 TOTAL").font = Font(bold=True, size=11)
    for j in range(5):
        rev_col = get_column_letter(2 + j)
        prof_col = get_column_letter(8 + j)
        wh.cell(row=r, column=2 + j, value=f"=SUM({rev_col}17:{rev_col}28)")
        wh.cell(row=r, column=8 + j, value=f"=SUM({prof_col}17:{prof_col}28)")
        wh.cell(row=r, column=14 + j,
               value=f"=IF({rev_col}29=0,\"\",{prof_col}29/{rev_col}29)")
    wh.cell(row=r, column=7, value="=SUM(G17:G28)")
    wh.cell(row=r, column=13, value="=SUM(M17:M28)")
    wh.cell(row=r, column=19, value="=IF(G29=0,\"\",M29/G29)")
    for c in range(1, len(rheaders) + 1):
        cell = wh.cell(row=r, column=c)
        cell.border = BOX
        cell.fill = LIGHT_FILL
        cell.font = Font(bold=True, size=11)
        if 2 <= c <= 13:
            cell.number_format = PKR_FMT
        if c >= 14:
            cell.number_format = PCT_FMT
    img3 = XLImage(str(ROOT / "outputs" / "channel_region_comparison.png"))
    img3.width, img3.height = 760, 547
    wh.add_image(img3, "A31")

    # ================= Dashboard =================
    cov = wb.create_sheet("Dashboard", 0)
    cov.sheet_properties.pageSetUpPr.fitToPage = True
    cov.page_setup.orientation = "portrait"
    cov.page_setup.paperSize = cov.PAPERSIZE_A4
    cov.page_setup.fitToWidth = 1
    cov.page_setup.fitToHeight = 0
    for col, w in zip("ABCDEF", (34, 20, 20, 15, 15, 16)):
        cov.column_dimensions[col].width = w

    cov.merge_cells("A1:F1")
    cov["A1"] = "Ravi Traders — Tableau Sales Dashboard Pack"
    cov["A1"].font = TITLE_FONT
    cov.merge_cells("A2:F2")
    cov["A2"] = ("2026 in one page  ·  The numbers, the story, and the three "
                 "decisions  ·  SAMPLE data — fictional retail shop, Lahore")
    cov["A2"].font = SUB_FONT
    cov.merge_cells("A3:F3")
    cov["A3"] = ("Net revenue = gross sales − returns  ·  Every number below "
                 "is a live formula on the Monthly Story, Category & Margin "
                 "and Channels & Regions sheets  ·  The Tableau workbook is "
                 "in tableau/sales_dashboard.twb")
    cov["A3"].font = SMALL_FONT

    cov.merge_cells("A4:F4")
    cov["A4"] = "THE YEAR AT A GLANCE"
    cov["A4"].font = Font(color="FFFFFF", bold=True, size=11)
    cov["A4"].fill = NAVY_FILL
    cov["A4"].alignment = Alignment(horizontal="left", vertical="center")

    # KPI cards, rows 5-13: label | value | note
    cards = [
        ("Annual net revenue (PKR)", "='Monthly Story'!B14", "PKR",
         f"across {summary['annual']['orders']:,} orders"),
        ("Annual gross profit (PKR)", "='Monthly Story'!E14", "PKR",
         "kept lines only"),
        ("Gross margin %", "='Monthly Story'!F14", "pct",
         f"target {targets[0]['gross_margin_pct_target']:.1f}%"),
        ("Avg order value (PKR)", "='Monthly Story'!D14", "PKR",
         "net revenue ÷ orders"),
        ("Best month (MAXIFS)", "=_xlfn.MAXIFS('Monthly Story'!B2:B13,"
         "'Monthly Story'!B2:B13,\">0\")", "PKR",
         "=INDEX('Monthly Story'!A2:A13,MATCH(_xlfn.MAXIFS('Monthly Story'!B2:B13,"
         "'Monthly Story'!B2:B13,\">0\"),'Monthly Story'!B2:B13,0))"),
        ("Weakest month (MINIFS)", "=_xlfn.MINIFS('Monthly Story'!B2:B13,"
         "'Monthly Story'!B2:B13,\">0\")", "PKR",
         "=INDEX('Monthly Story'!A2:A13,MATCH(_xlfn.MINIFS('Monthly Story'!B2:B13,"
         "'Monthly Story'!B2:B13,\">0\"),'Monthly Story'!B2:B13,0))"),
        ("Average month (AGGREGATE)", "=_xlfn.AGGREGATE(1,6,'Monthly Story'!B2:B13)",
         "PKR", "average monthly net revenue, errors ignored"),
        (f"{dip_name} dip (MoM %)", f"='Monthly Story'!O{dip_row}", "pct",
         "the courier-disruption month"),
    ]
    cov.merge_cells("A5:B5")
    cov["A5"] = "KPI"
    cov.merge_cells("C5:D5")
    cov["C5"] = "Value"
    cov.merge_cells("E5:F5")
    cov["E5"] = "Note"
    for col in ("A5", "C5", "E5"):
        cov[col].fill = NAVY_FILL
        cov[col].font = HEAD_FONT
        cov[col].alignment = Alignment(horizontal="center", vertical="center")
        cov[col].border = BOX
    for i, (label, formula, kind, note) in enumerate(cards):
        r = 6 + i
        cov.merge_cells(f"A{r}:B{r}")
        cov.cell(row=r, column=1, value=label).font = BODY_FONT
        cov.cell(row=r, column=1).border = BOX
        cov.merge_cells(f"C{r}:D{r}")
        v = cov.cell(row=r, column=3, value=f"={formula[1:]}" if formula.startswith("=") else formula)
        v.border = BOX
        v.font = Font(bold=True, size=11)
        if kind == "PKR":
            v.number_format = PKR_FMT
        elif kind == "pct":
            v.number_format = PCT_FMT
        cov.merge_cells(f"E{r}:F{r}")
        n = cov.cell(row=r, column=5)
        n.border = BOX
        n.font = BODY_FONT
        if isinstance(note, str) and note.startswith("="):
            n.value = note
        else:
            n.value = note

    # Story + decisions
    sr = 15
    cov.merge_cells(f"A{sr}:F{sr}")
    cov.cell(row=sr, column=1, value="THE STORY — IN ONE PARAGRAPH").font = \
        Font(color="FFFFFF", bold=True, size=11)
    cov.cell(row=sr, column=1).fill = NAVY_FILL
    sr += 1
    story_one = (
        f"Ravi Traders started 2026 climbing (January "
        f"{money(summary['monthly'][0]['net_revenue_pkr'])}), fell "
        f"{summary['dip']['revenue_mom_pct']:.1f}% in "
        f"{summary['dip']['name'].split()[0]} when the courier "
        f"disruption cut Online conversion to "
        f"{summary['dip']['online_conversion_pct']:.1f}% with only "
        f"{summary['dip']['online_orders']} Online orders, and came back "
        f"through Online — {summary['recovery_driver']['h1_share_pct']:.1f}% "
        f"of revenue in H1 to "
        f"{summary['recovery_driver']['h2_share_pct']:.1f}% in H2 — to "
        f"finish at {money(summary['annual']['net_revenue_pkr'])} with "
        f"December the biggest month at "
        f"{money(summary['best_month']['net_revenue_pkr'])}. The twist: "
        f"{summary['counter_intuitive']['top_revenue_region']} is "
        f"{summary['counter_intuitive']['top_revenue_region_share_pct']:.1f}% "
        f"of revenue at "
        f"{summary['counter_intuitive']['top_revenue_region_margin_pct']:.1f}% margin, "
        f"the lowest of any region.")
    cov.merge_cells(f"A{sr}:F{sr}")
    cell = cov.cell(row=sr, column=1, value=story_one)
    cell.font = BODY_FONT
    cell.alignment = Alignment(wrap_text=True, vertical="top")
    cov.row_dimensions[sr].height = 60
    sr += 2
    cov.merge_cells(f"A{sr}:F{sr}")
    cov.cell(row=sr, column=1, value="THREE DECISIONS").font = \
        Font(color="FFFFFF", bold=True, size=11)
    cov.cell(row=sr, column=1).fill = NAVY_FILL
    sr += 1
    for j, d in enumerate(summary["decisions"], start=1):
        cov.merge_cells(f"A{sr}:F{sr}")
        cell = cov.cell(row=sr, column=1,
                       value=f"{j}. {d['decision']}  —  {d['why']}")
        cell.font = BODY_FONT
        cell.alignment = Alignment(wrap_text=True, vertical="top")
        cov.row_dimensions[sr].height = max(
            45, 15 * math.ceil(len(cell.value) / 130))
        sr += 1
    sr += 1
    # Charts
    cov.merge_cells(f"A{sr}:F{sr}")
    cov.cell(row=sr, column=1, value="THE YEAR IN TWO PICTURES").font = \
        Font(color="FFFFFF", bold=True, size=11)
    cov.cell(row=sr, column=1).fill = NAVY_FILL
    chart_row = sr + 1
    img1 = XLImage(str(ROOT / "outputs" / "monthly_revenue_trend.png"))
    img1.width, img1.height = 760, 334
    cov.add_image(img1, f"A{chart_row}")
    img2 = XLImage(str(ROOT / "outputs" / "category_revenue_vs_margin.png"))
    img2.width, img2.height = 760, 334
    cov.add_image(img2, f"A{chart_row + 19}")
    foot_row = chart_row + 38
    cov.merge_cells(f"A{foot_row}:F{foot_row}")
    cov.cell(row=foot_row, column=1, value=(
        "SAMPLE — Ravi Traders is fictional; the 681 sale lines, the "
        "targets, the 2025 history and the channel sessions are generated "
        "with seed 33. What is real is the method: every number above is a "
        "live formula, recomputed from the loaded lines. Best/worst month "
        "use MAXIFS/MINIFS and the average month uses AGGREGATE, written "
        "with the _xlfn. prefix so LibreOffice recalculates them. Annual "
        f"net revenue {money(summary['annual']['net_revenue_pkr'])} · "
        f"{summary['annual']['orders']} orders · gross margin "
        f"{summary['annual']['gross_margin_pct']:.1f}% · returns "
        f"{summary['annual']['returns_rate_pct']:.1f}%."
    )).font = SMALL_FONT
    cov.cell(row=foot_row, column=1).alignment = Alignment(
        wrap_text=True, vertical="top")
    cov.row_dimensions[foot_row].height = 45

    # ================= Data Dictionary =================
    wd = wb.create_sheet("Data Dictionary")
    wd.column_dimensions["A"].width = 30
    wd.column_dimensions["B"].width = 22
    wd.column_dimensions["C"].width = 78
    wd.merge_cells("A1:C1")
    wd["A1"] = "Data dictionary — Ravi Traders SAMPLE data"
    wd["A1"].font = TITLE_FONT
    ci = summary["counter_intuitive"]
    drv = summary["recovery_driver"]
    rows = [
        ("FILE / TABLE", "COLUMN", "MEANING"),
        ("data/raw/daily_sales.csv", "order_id",
         "Order number, ORD-YYYYMMDD-nnnn. One order = 1–3 lines."),
        ("data/raw/daily_sales.csv", "sale_date",
         "Date of the sale, ISO YYYY-MM-DD, Jan–Dec 2026."),
        ("data/raw/daily_sales.csv", "customer_id",
         "Customer code, CUST-nnn (600-customer pool)."),
        ("data/raw/daily_sales.csv", "customer_type",
         "new = the customer's first order; repeat = any later order."),
        ("data/raw/daily_sales.csv", "channel",
         "Store, Online or WhatsApp."),
        ("data/raw/daily_sales.csv", "region",
         "Lahore, Islamabad, Rawalpindi, Faisalabad or Multan — the "
         "delivery region of the order."),
        ("data/raw/daily_sales.csv", "product / category",
         "30 products in 5 categories (see Category & Margin)."),
        ("data/raw/daily_sales.csv", "qty / unit_price_pkr",
         "Quantity and selling price per unit."),
        ("data/raw/daily_sales.csv", "unit_cost_pkr",
         "Cost per unit = price × (1 − category margin)."),
        ("data/raw/daily_sales.csv", "line_amount_pkr",
         "qty × unit_price — the line's gross value."),
        ("data/raw/daily_sales.csv", "returned",
         "1 = the line was returned in full; 0 = kept."),
        ("data/raw/monthly_targets.csv", "revenue_target_pkr",
         "Management plan × 1.03 — set before the year's sales."),
        ("data/raw/monthly_targets.csv", "orders_target",
         "Plan × 1.03 ÷ expected net basket (PKR 20,000 — this shop "
         "sells big-ticket Electronics, so the basket is high)."),
        ("data/raw/monthly_targets.csv", "gross_margin_pct_target",
         "24.0% — the blended margin the category mix yields."),
        ("data/raw/monthly_targets.csv", "returns_rate_pct_target",
         "4.5% of gross sales returned."),
        ("data/raw/monthly_targets.csv", "new_customers_target",
         "28 new customers a month."),
        ("data/raw/monthly_prior_year.csv", "revenue_pkr / orders",
         "2025 monthly totals, so YoY is computed, not typed."),
        ("data/raw/monthly_channels.csv", "sessions",
         "Visits/sessions per channel per month — conversion is "
         "orders ÷ sessions, computed in sql/03_channel.sql."),
        ("KPI — net revenue", "monthly_kpi.net_revenue_pkr",
         "Gross sales − returns. Returned lines earn nothing."),
        ("KPI — gross profit / margin %", "monthly_kpi",
         "Gross profit counts kept lines only; margin % = profit ÷ net revenue."),
        ("KPI — returns rate %", "monthly_kpi",
         "Returns PKR ÷ gross sales PKR."),
        ("KPI — avg order value", "monthly_kpi",
         "Net revenue ÷ orders."),
        ("KPI — new / repeat customers", "monthly_kpi",
         "New = first order in that month; repeat = ordered before that month."),
        ("KPI — repeat rate %", "monthly_kpi",
         "Repeat customers ÷ active customers (new + repeat)."),
        ("Story — dip month", "src/analyze.py (growth)",
         f"The largest month-on-month revenue fall: "
         f"{summary['dip']['name']}, "
         f"{summary['dip']['revenue_mom_pct']:.1f}%."),
        ("Story — recovery driver", "sql/03_channel.sql",
         f"The channel with the largest H2−H1 revenue growth: "
         f"{drv['channel']}, {drv['growth_pct']:+.1f}% "
         f"({money(drv['h1_revenue_pkr'])} → "
         f"{money(drv['h2_revenue_pkr'])})."),
        ("Story — counter-intuitive finding", "sql/03_channel.sql",
         f"Top-revenue region ({ci['top_revenue_region']}, "
         f"{ci['top_revenue_region_share_pct']:.1f}% of revenue) has the "
         f"lowest margin ({ci['top_revenue_region_margin_pct']:.1f}%); "
         f"top-margin region is {ci['top_margin_region']} "
         f"({ci['top_margin_region_margin_pct']:.1f}%)."),
        ("Region gap", "region_monthly",
         "August 2026, Multan: no sale lines that month — shown as 0 "
         "in Channels & Regions, never filled with an invented sale."),
        ("Dashboard — best / worst month", "Dashboard B10 / B11",
         "MAXIFS / MINIFS over the Monthly Story revenue column, "
         "written with the _xlfn. prefix so LibreOffice recalculates them."),
        ("Dashboard — average month", "Dashboard B12",
         "AGGREGATE(1, 6, …) — average ignoring errors — also _xlfn.-prefixed."),
        ("TABLEAU", "tableau/sales_dashboard.twb",
         "Tableau Desktop workbook template: 3 worksheets (Monthly "
         "Revenue Trend, Category Mix, Channel & Region) + 1 dashboard "
         "(Sales Dashboard) + KPI text. See tableau/build_guide.md."),
        ("DATABASE", "data/processed/ravi.db",
         "SQLite star schema (dim_product, dim_customer, dim_date, "
         "dim_region, fact_sales, monthly_kpi, category_monthly, "
         "channel_monthly, region_monthly). Rebuilds from the scripts; "
         "never uploaded to GitHub."),
    ]
    r = 3
    for a, b, c in rows:
        wd.cell(row=r, column=1, value=a)
        wd.cell(row=r, column=2, value=b)
        wd.cell(row=r, column=3, value=c)
        for col in range(1, 4):
            cell = wd.cell(row=r, column=col)
            cell.border = BOX
            cell.alignment = Alignment(wrap_text=True, vertical="top")
            if r == 3:
                cell.fill = NAVY_FILL
                cell.font = HEAD_FONT
            else:
                cell.font = BODY_FONT
        wd.row_dimensions[r].height = 30 if r > 3 else 18
        r += 1

    wb.save(OUT)
    print(f"wrote {OUT.name} — sheets: {wb.sheetnames}")


if __name__ == "__main__":
    main()
