"""P33 — the three dashboard charts (matplotlib renders, not screenshots).

The same three charts the Tableau build guide tells the client to
build — rendered here from the database so the repo shows the
pack's shape before anyone opens Tableau:
  monthly_revenue_trend.png — monthly net revenue vs target, with
      the August dip and the October recovery annotated
  category_revenue_vs_margin.png — revenue bars + margin markers:
      the counter-intuitive finding (biggest revenue, lowest margin)
  channel_region_comparison.png — channel revenue share (stacked)
      + annual revenue by region with margin markers (the region
      finding: Lahore is the biggest region, Islamabad the
      highest-margin one)

Usage:  python3 src/build_charts.py
"""
import json
import sqlite3
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "processed" / "ravi.db"
OUT = ROOT / "outputs"

GREEN = "#1F7A3A"
AMBER = "#C77D00"
RED = "#B3261E"
NAVY = "#1F3864"
TEAL = "#2E7D6F"
GREY = "#6B7280"
LIGHT = "#E8EDF3"

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 10,
    "axes.edgecolor": "#CBD5E1",
    "axes.labelcolor": "#1F2937",
    "axes.titlesize": 12,
    "axes.titleweight": "bold",
    "axes.titlecolor": NAVY,
    "figure.facecolor": "white",
})


def pkr_m(x, _pos=None):
    if x >= 1_000_000:
        return f"PKR {x / 1_000_000:.1f}M"
    return f"PKR {x / 1_000:.0f}k"


def main():
    s = json.loads((ROOT / "outputs" / "summary.json").read_text())
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    months = [dict(r) for r in conn.execute(
        "SELECT k.*, t.revenue_target_pkr FROM monthly_kpi k "
        "JOIN monthly_targets t ON t.month = k.month ORDER BY k.month")]
    cats = s["category_mix_annual"]
    regions = s["region_mix_annual"]
    chan = s["channels_monthly"]
    ci = s["counter_intuitive"]

    labels = [m["month"][5:] + "/" + m["month"][2:4] for m in months]
    dip_i = next(i for i, m in enumerate(months)
                 if m["month"] == s["dip"]["month"])
    turn_i = next(i for i, m in enumerate(months) if m["month"] == "2026-10")

    # ---- 1. monthly revenue trend, dip + recovery annotated ----
    fig, ax = plt.subplots(figsize=(10, 4.4))
    rev = [m["net_revenue_pkr"] for m in months]
    bar_colors = [RED if i == dip_i else
                  (TEAL if i >= turn_i else "#9DB8D2") for i in range(12)]
    ax.bar(labels, rev, color=bar_colors, width=0.65, label="Net revenue")
    ax.plot(labels, [m["revenue_target_pkr"] for m in months],
            color=NAVY, marker="o", ms=4, lw=2, label="Target")
    ax.set_title("Ravi Traders — monthly net revenue vs target (SAMPLE, 2026)")
    ax.yaxis.set_major_formatter(FuncFormatter(pkr_m))
    ax.set_ylabel("Net revenue")
    ax.grid(axis="y", color=LIGHT, lw=0.8)
    ax.set_axisbelow(True)
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    ax.annotate(f"The dip: Aug {s['dip']['revenue_mom_pct']:.1f}%\n"
                f"courier disruption",
                xy=(dip_i, rev[dip_i]), xytext=(dip_i - 3.4, rev[dip_i] + 280_000),
                fontsize=9, color=RED, fontweight="bold",
                arrowprops=dict(arrowstyle="->", color=RED, lw=1.2))
    ax.annotate("Recovery: Online +\nsecond courier (Oct)",
                xy=(turn_i, rev[turn_i]), xytext=(turn_i + 1.4, rev[turn_i] + 230_000),
                fontsize=9, color=TEAL, fontweight="bold",
                arrowprops=dict(arrowstyle="->", color=TEAL, lw=1.2))
    ax.legend(frameon=False, loc="upper left")
    fig.tight_layout()
    fig.savefig(OUT / "monthly_revenue_trend.png", dpi=150)
    plt.close(fig)

    # ---- 2. category revenue vs margin (the counter-intuitive finding) ----
    cat_names = [c["category"] for c in cats]
    cat_rev = [c["net_revenue_pkr"] for c in cats]
    cat_margin = [c["margin_pct"] for c in cats]
    fig, ax1 = plt.subplots(figsize=(10, 4.4))
    y = range(len(cat_names))
    ax1.barh(list(y), cat_rev, color=NAVY, height=0.55, label="Net revenue")
    ax1.set_yticks(list(y))
    ax1.set_yticklabels(cat_names)
    ax1.invert_yaxis()
    ax1.xaxis.set_major_formatter(FuncFormatter(pkr_m))
    ax1.set_xlabel("Net revenue")
    ax1.set_title("Biggest revenue, lowest margin — the finding that changes the plan")
    ax1.grid(axis="x", color=LIGHT, lw=0.8)
    ax1.set_axisbelow(True)
    for sp in ("top", "right"):
        ax1.spines[sp].set_visible(False)
    ax2 = ax1.twiny()
    ax2.plot(cat_margin, list(y), color=RED, marker="D", ms=7, lw=0,
             label="Gross margin %")
    ax2.set_xlim(0, 45)
    ax2.set_xlabel("Gross margin %", color=RED)
    ax2.tick_params(axis="x", colors=RED)
    for sp in ("top", "right"):
        ax2.spines[sp].set_visible(False)
    for i, (r, mg) in enumerate(zip(cat_rev, cat_margin)):
        ax1.text(r + 120_000, i, f"PKR {r:,.0f}", va="center", fontsize=9)
        ax2.text(mg + 0.8, i, f"{mg:.1f}%", va="center", fontsize=9,
                 color=RED, fontweight="bold")
    ax1.text(0.98, 0.20,
             f"{ci['top_revenue_category']}: {ci['top_revenue_share_pct']:.1f}% "
             f"of revenue at {ci['top_revenue_margin_pct']:.1f}% margin —\n"
             f"{ci['top_margin_category']}: {ci['top_margin_share_pct']:.1f}% "
             f"of revenue at {ci['top_margin_margin_pct']:.1f}% margin",
             transform=ax1.transAxes, ha="right", va="center",
             fontsize=9, color=RED, fontweight="bold",
             bbox=dict(boxstyle="round,pad=0.4", fc="#F4CCCC", ec="none"))
    fig.tight_layout()
    fig.savefig(OUT / "category_revenue_vs_margin.png", dpi=150)
    plt.close(fig)

    # ---- 3. channel share (stacked) + region revenue with margin ----
    channels = ["Store", "Online", "WhatsApp"]
    ch_colors = {"Store": "#9DB8D2", "Online": TEAL, "WhatsApp": AMBER}
    shares = {ch: [next(c["share_pct"] for c in chan
                        if c["month"] == m["month"] and c["channel"] == ch)
                   for m in months] for ch in channels}
    online_conv = [next(c["conversion_pct"] for c in chan
                        if c["month"] == m["month"] and c["channel"] == "Online")
                   for m in months]
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10, 7.2))
    bottom = [0] * 12
    for ch in channels:
        ax1.bar(labels, shares[ch], bottom=bottom, color=ch_colors[ch],
                width=0.65, label=ch)
        bottom = [b + v for b, v in zip(bottom, shares[ch])]
    ax1.set_ylim(0, 100)
    ax1.set_ylabel("Share of net revenue %")
    ax1.set_title("Channel share and region revenue (SAMPLE, 2026)")
    ax1.grid(axis="y", color=LIGHT, lw=0.8)
    ax1.set_axisbelow(True)
    for sp in ("top", "right"):
        ax1.spines[sp].set_visible(False)
    ax1b = ax1.twinx()
    ax1b.plot(labels, online_conv, color=RED, marker="o", ms=4, lw=2,
              label="Online conversion %")
    ax1b.set_ylabel("Online conversion %", color=RED)
    ax1b.tick_params(axis="y", colors=RED)
    ax1b.set_ylim(0, 6.5)
    for sp in ("top", "right"):
        ax1b.spines[sp].set_visible(False)
    ax1b.annotate(f"Aug: {s['dip']['online_conversion_pct']:.1f}% — "
                  f"only {s['dip']['online_orders']} Online orders",
                  xy=(dip_i, online_conv[dip_i]),
                  xytext=(dip_i - 4.6, 5.6),
                  fontsize=9, color=RED, fontweight="bold",
                  arrowprops=dict(arrowstyle="->", color=RED, lw=1.2))
    h1, l1 = ax1.get_legend_handles_labels()
    h2, l2 = ax1b.get_legend_handles_labels()
    ax1.legend(h1 + h2, l1 + l2, frameon=False, loc="upper center",
               bbox_to_anchor=(0.5, -0.12), ncol=4)

    reg_names = [r["region"] for r in regions]
    reg_rev = [r["net_revenue_pkr"] for r in regions]
    reg_margin = [r["margin_pct"] for r in regions]
    reg_colors = [RED if r["region"] == ci["top_revenue_region"] else NAVY
                  for r in regions]
    y = range(len(reg_names))
    ax2.barh(list(y), reg_rev, color=reg_colors, height=0.55)
    ax2.set_yticks(list(y))
    ax2.set_yticklabels(reg_names)
    ax2.invert_yaxis()
    ax2.xaxis.set_major_formatter(FuncFormatter(pkr_m))
    ax2.set_xlabel("Net revenue")
    ax2.set_title("Annual revenue by region — Lahore is biggest, lowest margin")
    ax2.grid(axis="x", color=LIGHT, lw=0.8)
    ax2.set_axisbelow(True)
    for sp in ("top", "right"):
        ax2.spines[sp].set_visible(False)
    ax2b = ax2.twiny()
    ax2b.plot(reg_margin, list(y), color=RED, marker="D", ms=7, lw=0)
    ax2b.set_xlim(15, 30)
    ax2b.set_xlabel("Gross margin %", color=RED)
    ax2b.tick_params(axis="x", colors=RED)
    for sp in ("top", "right"):
        ax2b.spines[sp].set_visible(False)
    for i, (r, mg) in enumerate(zip(reg_rev, reg_margin)):
        ax2.text(r + 90_000, i, f"PKR {r:,.0f}", va="center", fontsize=9)
        ax2b.text(mg + 0.3, i, f"{mg:.1f}%", va="center", fontsize=9,
                  color=RED, fontweight="bold")
    fig.tight_layout()
    fig.savefig(OUT / "channel_region_comparison.png", dpi=150)
    plt.close(fig)
    conn.close()

    for name in ("monthly_revenue_trend.png", "category_revenue_vs_margin.png",
                 "channel_region_comparison.png"):
        print(f"wrote {name}")


if __name__ == "__main__":
    main()
