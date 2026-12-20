#!/usr/bin/env python3
"""Build a vibrant 3D isometric GitHub contribution terrain & intelligence dashboard."""
import argparse
import json
import math
import os
import urllib.request
from collections import Counter
from datetime import datetime, timezone
from html import escape
from pathlib import Path

USER = os.getenv("GITHUB_USERNAME", "stds9308Rohan")
TOKEN = os.environ.get("GH_TOKEN", "")
OUT = Path("assets/github-dashboard.svg")

QUERY = """query($login:String!){user(login:$login){followers{totalCount} following{totalCount} repositories(first:100,privacy:PUBLIC,orderBy:{field:UPDATED_AT,direction:DESC}){totalCount nodes{primaryLanguage{name}}} contributionsCollection{totalCommitContributions totalIssueContributions totalPullRequestContributions totalPullRequestReviewContributions contributionCalendar{totalContributions weeks{contributionDays{date contributionCount}}}}}}"""

DONUT_COLORS = ["#06B6D4", "#8B5CF6", "#F59E0B", "#10B981", "#EC4899", "#3B82F6"]


def fetch_gql():
    payload = json.dumps({"query": QUERY, "variables": {"login": USER}}).encode()
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": "Bearer " + TOKEN,
            "Content-Type": "application/json",
            "User-Agent": "Rohan-GitHub-Intelligence",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as response:
        result = json.loads(response.read())
    if result.get("errors"):
        raise RuntimeError(result["errors"])
    u = result["data"]["user"]
    if not u:
        raise RuntimeError("GitHub user not found: " + USER)
    return u


def voxel_palette(ratio):
    """Electric aurora color ramp for 3D isometric bars: (top, left, right, stroke)."""
    if ratio > 0.72:
        return ("#FDE047", "#F59E0B", "#B45309", "#FEF9C3")  # peak solar gold
    if ratio > 0.45:
        return ("#F472B6", "#DB2777", "#9D174D", "#FCE7F3")  # neon magenta
    if ratio > 0.22:
        return ("#A78BFA", "#7C3AED", "#5B21B6", "#EDE9FE")  # electric violet
    if ratio > 0.08:
        return ("#38BDF8", "#0284C7", "#075985", "#E0F2FE")  # sky cyan
    return ("#2DD4BF", "#0D9488", "#115E59", "#CCFBF1")      # bright teal


def donut_svg(cx, cy, r, items, total):
    if total <= 0:
        return f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="#1E293B" stroke-width="18"/>'
    out = [f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="#1E293B" stroke-width="18" opacity="0.5"/>']
    angle = -math.pi / 2
    gap = 0.05 if len(items) > 1 else 0
    for i, (name, count) in enumerate(items):
        sweep = 2 * math.pi * count / total
        draw = max(0.02, sweep - gap)
        a1 = angle + gap / 2
        a2 = a1 + draw
        x1, y1 = cx + r * math.cos(a1), cy + r * math.sin(a1)
        x2, y2 = cx + r * math.cos(a2), cy + r * math.sin(a2)
        large = 1 if draw > math.pi else 0
        col = DONUT_COLORS[i % len(DONUT_COLORS)]
        out.append(
            f'<path d="M{x1:.2f},{y1:.2f} A{r},{r} 0 {large},1 {x2:.2f},{y2:.2f}" '
            f'fill="none" stroke="{col}" stroke-width="18" filter="url(#glowSoft)">'
            f'<title>{escape(name)}: {count} repos ({100*count/total:.0f}%)</title></path>'
        )
        angle += sweep
    return "".join(out)


def build(u):
    cc = u["contributionsCollection"]
    cal = cc["contributionCalendar"]
    days = [d for w in cal["weeks"] for d in w["contributionDays"]][-371:]
    langs = Counter((r.get("primaryLanguage") or {}).get("name") for r in u["repositories"]["nodes"])
    langs.pop(None, None)
    top = sorted(langs.items(), key=lambda item: item[1], reverse=True)[:5]
    denom = sum(langs.values()) or 1

    # Compute streak / peak
    longest = run = active = 0
    peak_n, peak_date = 0, "—"
    for d in days:
        c = d["contributionCount"]
        if c > 0:
            active += 1
            run += 1
            longest = max(longest, run)
            if c > peak_n:
                peak_n, peak_date = c, d["date"]
        else:
            run = 0

    svg = []
    add = svg.append

    add('<svg xmlns="http://www.w3.org/2000/svg" width="1500" height="780" viewBox="0 0 1500 780" role="img" aria-label="Rohan Naik 3D Contribution Landscape">')
    add("""<defs>
<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
  <stop offset="0%" stop-color="#050816"/>
  <stop offset="52%" stop-color="#0B162C"/>
  <stop offset="100%" stop-color="#190E35"/>
</linearGradient>
<linearGradient id="headGrad" x1="0" y1="0" x2="1" y2="0">
  <stop offset="0%" stop-color="#38BDF8"/>
  <stop offset="50%" stop-color="#A78BFA"/>
  <stop offset="100%" stop-color="#F472B6"/>
</linearGradient>
<linearGradient id="frameGrad" x1="0" y1="0" x2="1" y2="1">
  <stop offset="0%" stop-color="#06B6D4" stop-opacity="0.45"/>
  <stop offset="50%" stop-color="#8B5CF6" stop-opacity="0.3"/>
  <stop offset="100%" stop-color="#EC4899" stop-opacity="0.45"/>
</linearGradient>
<radialGradient id="neb1" cx="50%" cy="50%" r="50%">
  <stop offset="0%" stop-color="#06B6D4" stop-opacity="0.18"/>
  <stop offset="100%" stop-color="#06B6D4" stop-opacity="0"/>
</radialGradient>
<radialGradient id="neb2" cx="50%" cy="50%" r="50%">
  <stop offset="0%" stop-color="#EC4899" stop-opacity="0.16"/>
  <stop offset="100%" stop-color="#EC4899" stop-opacity="0"/>
</radialGradient>
<filter id="glowSoft" x="-25%" y="-25%" width="150%" height="150%">
  <feGaussianBlur stdDeviation="2.5" result="b"/>
  <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
</filter>
<style>
.day{transform-box:fill-box;transform-origin:center;cursor:pointer;animation:spawn .6s cubic-bezier(.2,.8,.2,1) both;animation-delay:calc(var(--i)*0.8ms);transition:transform .16s ease,filter .16s ease}
.day:hover{transform:translateY(-8px) scale(1.18);filter:drop-shadow(0 0 10px #38BDF8);animation:none}
.day .tip{opacity:0;pointer-events:none;transition:opacity .12s ease}
.day:hover .tip{opacity:1}
@keyframes spawn{from{opacity:0;transform:translateY(14px) scale(.75)}to{opacity:1;transform:translateY(0) scale(1)}}
@media(prefers-reduced-motion:reduce){.day{animation:none;transition:none}}
</style>
</defs>""")
    add('<rect width="1500" height="780" rx="28" fill="url(#bg)"/>')
    add('<circle cx="280" cy="400" r="380" fill="url(#neb1)"/>')
    add('<circle cx="1260" cy="140" r="320" fill="url(#neb2)"/>')
    add('<rect x="1.5" y="1.5" width="1497" height="777" rx="27" fill="none" stroke="url(#frameGrad)" stroke-width="1.5"/>')

    # Header
    add('<text x="65" y="68" font-size="36" font-family="Segoe UI, Arial, sans-serif" font-weight="800" fill="url(#headGrad)" letter-spacing="1.2">ROHAN.NAIK</text>')
    add('<text x="67" y="98" fill="#7DD3FC" font-size="12" font-family="Segoe UI, Arial, sans-serif" font-weight="600" letter-spacing="3">GITHUB INTELLIGENCE · 3D CONTRIBUTION LANDSCAPE</text>')
    add(f'<text x="1435" y="64" text-anchor="end" fill="#F472B6" font-size="12" font-weight="700" font-family="Segoe UI, Arial, sans-serif" letter-spacing="1.4">{datetime.now(timezone.utc).strftime("%d %b %Y").upper()} UTC</text>')
    add(f'<text x="1435" y="90" text-anchor="end" fill="#94A3B8" font-size="11" font-family="Segoe UI, Arial, sans-serif">PEAK {peak_n} ({peak_date}) · {longest}D BEST STREAK · {active} ACTIVE DAYS</text>')
    add('<path d="M65 122H1435" stroke="url(#headGrad)" stroke-opacity="0.35" stroke-width="1.5"/>')

    # Terrain label + legend
    add('<text x="70" y="162" fill="#F8FAFC" font-size="18" font-weight="700" font-family="Segoe UI, Arial, sans-serif">365-DAY ISOMETRIC CONTRIBUTION TERRAIN</text>')
    add('<text x="70" y="184" fill="#38BDF8" font-size="10" font-weight="700" font-family="Segoe UI, Arial, sans-serif" letter-spacing="1.8">HOVER OVER ANY VOXEL TO INSPECT DAILY COMMITS</text>')

    # Color scale legend
    leg_colors = [("#16233B", "0"), ("#2DD4BF", "LOW"), ("#38BDF8", "MID"), ("#A78BFA", "HIGH"), ("#F472B6", "HOT"), ("#FDE047", "PEAK")]
    for li, (lc, ltxt) in enumerate(leg_colors):
        lx = 70 + li * 74
        add(f'<rect x="{lx}" y="646" width="14" height="14" rx="3" fill="{lc}"/>')
        add(f'<text x="{lx+20}" y="657" fill="#94A3B8" font-size="10" font-weight="700" font-family="Segoe UI, Arial, sans-serif">{ltxt}</text>')

    maxc = max([d["contributionCount"] for d in days] or [1])
    ox, oy, sx, sy = 158, 362, 15.2, 4.6
    for i, d in enumerate(days):
        week, dow = divmod(i, 7)
        x, y, n = ox + (week - dow) * sx, oy + (week + dow) * sy, d["contributionCount"]
        date = escape(d["date"])
        add(f'<g class="day" style="--i:{i}" tabindex="0" role="img" aria-label="{date}: {n} contributions">')
        base = f"{x:.1f},{y:.1f} {x+sx:.1f},{y+sy:.1f} {x:.1f},{y+2*sy:.1f} {x-sx:.1f},{y+sy:.1f}"
        add(f'<polygon points="{base}" fill="#142038" stroke="#263959" stroke-width="0.65"/>')
        if n:
            ratio = n / maxc
            h = max(8.0, min(102.0, ratio * 102.0))
            c_top, c_left, c_right, c_stroke = voxel_palette(ratio)
            top_face = f"{x:.1f},{y-h:.1f} {x+sx:.1f},{y+sy-h:.1f} {x:.1f},{y+2*sy-h:.1f} {x-sx:.1f},{y+sy-h:.1f}"
            left = f"{x-sx:.1f},{y+sy-h:.1f} {x:.1f},{y+2*sy-h:.1f} {x:.1f},{y+2*sy:.1f} {x-sx:.1f},{y+sy:.1f}"
            right = f"{x+sx:.1f},{y+sy-h:.1f} {x:.1f},{y+2*sy-h:.1f} {x:.1f},{y+2*sy:.1f} {x+sx:.1f},{y+sy:.1f}"
            add(f'<polygon points="{left}" fill="{c_left}"/><polygon points="{right}" fill="{c_right}"/><polygon points="{top_face}" fill="{c_top}" stroke="{c_stroke}" stroke-opacity="0.4" stroke-width="0.6"/>')
        tip_y = max(206, y - 118)
        add(f'<g class="tip"><rect x="{x-72:.1f}" y="{tip_y:.1f}" width="144" height="50" rx="10" fill="#070E20" stroke="#38BDF8" stroke-width="1.3"/>')
        add(f'<text x="{x:.1f}" y="{tip_y+20:.1f}" text-anchor="middle" fill="#7DD3FC" font-size="10" font-weight="600" font-family="Segoe UI, Arial, sans-serif">{date}</text>')
        add(f'<text x="{x:.1f}" y="{tip_y+38:.1f}" text-anchor="middle" fill="#F8FAFC" font-size="12" font-weight="800" font-family="Segoe UI, Arial, sans-serif">{n} CONTRIBUTIONS</text></g>')
        add('</g>')

    # Right side KPI cards (6 colorful accent cards)
    metrics = [
        ("CONTRIBUTIONS", cal["totalContributions"], "#06B6D4"),
        ("COMMITS", cc["totalCommitContributions"], "#10B981"),
        ("PULL REQUESTS", cc["totalPullRequestContributions"], "#8B5CF6"),
        ("ISSUES", cc["totalIssueContributions"], "#F59E0B"),
        ("REVIEWS", cc["totalPullRequestReviewContributions"], "#EC4899"),
        ("PUBLIC REPOS", u["repositories"]["totalCount"], "#3B82F6"),
    ]
    for i, (label, value, accent) in enumerate(metrics):
        x, y = 1044 + (i % 2) * 198, 162 + (i // 2) * 96
        add(f'<rect x="{x}" y="{y}" width="184" height="82" rx="15" fill="#0F172A" fill-opacity="0.92" stroke="{accent}" stroke-opacity="0.42" stroke-width="1.2"/>')
        add(f'<rect x="{x+16}" y="{y}" width="64" height="3.5" rx="1.75" fill="{accent}"/>')
        add(f'<text x="{x+16}" y="{y+26}" fill="#94A3B8" font-size="10" font-weight="700" font-family="Segoe UI, Arial, sans-serif" letter-spacing="0.8">{label}</text>')
        add(f'<text x="{x+16}" y="{y+62}" fill="#F8FAFC" font-size="29" font-weight="800" font-family="Segoe UI, Arial, sans-serif">{value:,}</text>')

    # Language Mix Pie/Donut Card
    add('<rect x="1044" y="462" width="382" height="212" rx="18" fill="#0F172A" fill-opacity="0.92" stroke="url(#frameGrad)" stroke-width="1.2"/>')
    add('<text x="1066" y="492" fill="#F8FAFC" font-size="14" font-weight="700" font-family="Segoe UI, Arial, sans-serif" letter-spacing="0.5">LANGUAGE MIX · PUBLIC REPOS</text>')
    add(donut_svg(1126, 582, 56, top, denom))
    add(f'<text x="1126" y="579" text-anchor="middle" fill="#F8FAFC" font-size="20" font-weight="800" font-family="Segoe UI, Arial, sans-serif">{denom}</text>')
    add('<text x="1126" y="596" text-anchor="middle" fill="#94A3B8" font-size="9" font-weight="700" font-family="Segoe UI, Arial, sans-serif">REPOS</text>')

    for i, (name, count) in enumerate(top):
        y = 532 + i * 28
        pct = 100.0 * count / denom
        col = DONUT_COLORS[i % len(DONUT_COLORS)]
        add(f'<circle cx="1210" cy="{y-4}" r="5" fill="{col}"/>')
        add(f'<text x="1222" y="{y}" fill="#E2E8F0" font-size="12" font-weight="600" font-family="Segoe UI, Arial, sans-serif">{escape(name[:16])}</text>')
        add(f'<text x="1406" y="{y}" text-anchor="end" fill="{col}" font-size="12" font-weight="800" font-family="Segoe UI, Arial, sans-serif">{pct:.0f}%</text>')

    # Footer
    add('<path d="M65 706H1435" stroke="url(#headGrad)" stroke-opacity="0.3"/>')
    add(f'<text x="67" y="742" fill="#94A3B8" font-size="12" font-weight="600" font-family="Segoe UI, Arial, sans-serif">github.com/{escape(USER)}  ·  {u["followers"]["totalCount"]} followers  ·  {u["following"]["totalCount"]} following</text>')
    add('<text x="1435" y="742" text-anchor="end" fill="#38BDF8" font-size="11" font-weight="700" font-family="Segoe UI, Arial, sans-serif" letter-spacing="1">GITHUB GRAPHQL API · AUTO-UPDATED DAILY</text>')
    add('</svg>')

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(svg), encoding="utf-8")
    print(f"Generated {OUT}: {len(days)} voxels, {len(top)} languages.")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--snapshot", help="Optional JSON snapshot file for offline rendering")
    args = parser.parse_args()
    if args.snapshot:
        data = json.loads(Path(args.snapshot).read_text(encoding="utf-8"))
    else:
        if not TOKEN:
            raise SystemExit("GH_TOKEN is required (or pass --snapshot <file>).")
        data = fetch_gql()
    build(data)


if __name__ == "__main__":
    main()
