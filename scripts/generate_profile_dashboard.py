#!/usr/bin/env python3
"""Build vibrant, self-hosted SVG GitHub profile analytics dashboards.

Generates:
  - assets/profile-analytics.svg  (KPI cards, colorful donut chart, heatmap,
                                   monthly velocity, weekday distribution, top repos)
  - assets/activity-graph.svg     (high-end colorful contribution area/line graph)

Supports live GitHub GraphQL mode (GITHUB_TOKEN env var) or offline snapshot
mode via --snapshot <path.json> for local preview generation.
"""
import argparse
import html
import json
import math
import os
import urllib.request
from collections import Counter
from datetime import datetime, timedelta, timezone

USER = os.getenv("GITHUB_USERNAME", "stds9308Rohan")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
API = "https://api.github.com/graphql"
OUT_ANALYTICS = "assets/profile-analytics.svg"
OUT_ACTIVITY = "assets/activity-graph.svg"

VIBRANT_PALETTE = [
    "#06B6D4",  # electric cyan
    "#8B5CF6",  # neon violet
    "#F59E0B",  # sunset amber
    "#10B981",  # emerald
    "#EC4899",  # hot pink
    "#3B82F6",  # royal blue
    "#FB7185",  # coral rose
    "#A3E635",  # lime spark
]

LANG_PALETTE = {
    "Python": "#38BDF8",
    "Jupyter Notebook": "#FB923C",
    "JavaScript": "#FACC15",
    "TypeScript": "#3B82F6",
    "HTML": "#F43F5E",
    "CSS": "#A855F7",
    "Shell": "#34D399",
    "C++": "#EC4899",
    "Java": "#F59E0B",
    "SQL": "#2DD4BF",
}

HEAT_COLORS = ["#161e35", "#0e7490", "#06b6d4", "#8b5cf6", "#ec4899"]
WEEKDAY_COLORS = ["#38BDF8", "#818CF8", "#A78BFA", "#C084FC", "#E879F9", "#F472B6", "#FB7185"]
WEEKDAY_NAMES = ["MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN"]
MONTH_NAMES = ["", "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

QUERY = """
query($login:String!) {
  user(login:$login) {
    name login createdAt followers { totalCount } following { totalCount }
    repositories(first:100, ownerAffiliations:OWNER, orderBy:{field:UPDATED_AT,direction:DESC}) {
      totalCount nodes {
        name url stargazerCount forkCount primaryLanguage { name color }
        languages(first:10) { edges { size node { name color } } }
      }
    }
    contributionsCollection {
      totalCommitContributions totalIssueContributions totalPullRequestContributions
      totalPullRequestReviewContributions totalRepositoryContributions restrictedContributionsCount
      contributionCalendar {
        totalContributions weeks { contributionDays { date contributionCount contributionLevel } }
      }
    }
  }
}
"""


def gql():
    req = urllib.request.Request(
        API,
        data=json.dumps({"query": QUERY, "variables": {"login": USER}}).encode(),
        headers={"Authorization": "Bearer " + TOKEN, "Content-Type": "application/json", "User-Agent": USER},
    )
    with urllib.request.urlopen(req, timeout=30) as response:
        payload = json.loads(response.read().decode())
    if payload.get("errors"):
        raise RuntimeError(str(payload["errors"]))
    return payload["data"]["user"]


def esc(v):
    return html.escape(str(v), quote=True)


def txt(x, y, value, size=14, color="#E2E8F0", weight="500", anchor="start", family="Segoe UI, Arial, sans-serif", spacing=None, opacity=None):
    attrs = [
        f'x="{x}"',
        f'y="{y}"',
        f'fill="{color}"',
        f'font-size="{size}"',
        f'font-weight="{weight}"',
        f'text-anchor="{anchor}"',
        f'font-family="{family}"',
    ]
    if spacing:
        attrs.append(f'letter-spacing="{spacing}"')
    if opacity is not None:
        attrs.append(f'opacity="{opacity}"')
    return f"<text {' '.join(attrs)}>{esc(value)}</text>"


def panel(x, y, w, h, title, subtitle="", accent="#06B6D4"):
    return (
        f'<g>'
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="20" fill="#0F172A" fill-opacity="0.88" stroke="url(#cardBorder)" stroke-width="1.2"/>'
        f'<rect x="{x+24}" y="{y}" width="84" height="3" rx="1.5" fill="{accent}"/>'
        f'{txt(x+26, y+36, title, 18, "#F8FAFC", "700", spacing="0.4")}'
        f'{txt(x+26, y+57, subtitle, 11, "#94A3B8", "500") if subtitle else ""}'
        f'</g>'
    )


def format_bytes(b):
    if b >= 1_000_000:
        return f"{b/1_000_000:.2f} MB"
    if b >= 1_000:
        return f"{b/1_000:.1f} KB"
    return f"{b} B"


def compute_streaks(days):
    longest = 0
    current = 0
    active_days = 0
    peak_day = ("—", 0)
    run = 0
    for d in days:
        c = d["contributionCount"]
        if c > 0:
            active_days += 1
            run += 1
            if run > longest:
                longest = run
            if c > peak_day[1]:
                peak_day = (d["date"], c)
        else:
            run = 0
    # current streak walking backwards (allow today to be 0 if yesterday had activity)
    idx = len(days) - 1
    if idx >= 0 and days[idx]["contributionCount"] == 0:
        idx -= 1
    while idx >= 0 and days[idx]["contributionCount"] > 0:
        current += 1
        idx -= 1
    return longest, current, active_days, peak_day


def donut_slices(cx, cy, r, values, total, stroke_w=28):
    if total <= 0:
        return f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="#1E293B" stroke-width="{stroke_w}"/>'
    parts = [f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="#1E293B" stroke-width="{stroke_w}" opacity="0.45"/>']
    angle = -math.pi / 2
    gap_rad = 0.035 if len([v for _, v, _ in values if v > 0]) > 1 else 0
    for label, value, color in values:
        if value <= 0:
            continue
        sweep = 2 * math.pi * value / total
        draw_sweep = max(0.015, sweep - gap_rad)
        a1 = angle + gap_rad / 2
        a2 = a1 + draw_sweep
        x1, y1 = cx + r * math.cos(a1), cy + r * math.sin(a1)
        x2, y2 = cx + r * math.cos(a2), cy + r * math.sin(a2)
        large = 1 if draw_sweep > math.pi else 0
        pct = 100.0 * value / total
        parts.append(
            f'<path d="M{x1:.2f},{y1:.2f} A{r},{r} 0 {large},1 {x2:.2f},{y2:.2f}" '
            f'fill="none" stroke="{color}" stroke-width="{stroke_w}" stroke-linecap="butt" filter="url(#softGlow)">'
            f'<title>{esc(label)}: {pct:.1f}% ({format_bytes(value)})</title></path>'
        )
        angle += sweep
    return "".join(parts)


def infer_level(count, maxc):
    if count <= 0:
        return 0
    ratio = count / max(1, maxc)
    if ratio <= 0.15:
        return 1
    if ratio <= 0.35:
        return 2
    if ratio <= 0.65:
        return 3
    return 4


def smooth_path(points):
    if not points:
        return ""
    if len(points) == 1:
        return f"M{points[0][0]:.1f},{points[0][1]:.1f}"
    d = [f"M{points[0][0]:.1f},{points[0][1]:.1f}"]
    for i in range(len(points) - 1):
        x0, y0 = points[i]
        x1, y1 = points[i + 1]
        cx = (x0 + x1) / 2
        d.append(f"C{cx:.1f},{y0:.1f} {cx:.1f},{y1:.1f} {x1:.1f},{y1:.1f}")
    return " ".join(d)


def build_analytics(data):
    repos = data["repositories"]["nodes"]
    contrib = data["contributionsCollection"]
    cal = contrib["contributionCalendar"]
    days = [d for w in cal["weeks"] for d in w["contributionDays"]][-365:]

    lang_bytes = Counter()
    lang_colors = {}
    for repo in repos:
        for edge in repo.get("languages", {}).get("edges", []):
            node = edge["node"]
            name = node["name"]
            lang_bytes[name] += edge["size"]
            lang_colors[name] = LANG_PALETTE.get(name) or node.get("color") or "#64748B"

    top_langs = lang_bytes.most_common(6)
    other_bytes = sum(lang_bytes.values()) - sum(v for _, v in top_langs)
    lang_items = [(n, v, lang_colors.get(n, VIBRANT_PALETTE[i % len(VIBRANT_PALETTE)])) for i, (n, v) in enumerate(top_langs)]
    if other_bytes > 0:
        lang_items.append(("Other", other_bytes, "#64748B"))
    total_bytes = sum(lang_bytes.values())

    stars = sum(r["stargazerCount"] for r in repos)
    forks = sum(r["forkCount"] for r in repos)
    commits = contrib["totalCommitContributions"]
    prs = contrib["totalPullRequestContributions"]
    issues = contrib["totalIssueContributions"]
    reviews = contrib.get("totalPullRequestReviewContributions", 0)
    all_contrib = cal["totalContributions"]
    repo_count = data["repositories"]["totalCount"]
    followers = data.get("followers", {}).get("totalCount", 0)
    following = data.get("following", {}).get("totalCount", 0)

    longest_streak, current_streak, active_days, peak_day = compute_streaks(days)
    maxc = max([d["contributionCount"] for d in days] or [1])
    recent_30 = sum(d["contributionCount"] for d in days[-30:])
    avg_active = (all_contrib / active_days) if active_days else 0.0
    now = datetime.now(timezone.utc).strftime("%d %b %Y · %H:%M UTC")

    W, H = 1520, 1260
    s = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="Rohan Naik GitHub Analytics Dashboard">',
        """<defs>
<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
  <stop offset="0%" stop-color="#050816"/>
  <stop offset="50%" stop-color="#0B1124"/>
  <stop offset="100%" stop-color="#130E2E"/>
</linearGradient>
<linearGradient id="titleGrad" x1="0" y1="0" x2="1" y2="0">
  <stop offset="0%" stop-color="#38BDF8"/>
  <stop offset="48%" stop-color="#A78BFA"/>
  <stop offset="100%" stop-color="#F472B6"/>
</linearGradient>
<linearGradient id="cardBorder" x1="0" y1="0" x2="1" y2="1">
  <stop offset="0%" stop-color="#38BDF8" stop-opacity="0.38"/>
  <stop offset="50%" stop-color="#8B5CF6" stop-opacity="0.22"/>
  <stop offset="100%" stop-color="#EC4899" stop-opacity="0.32"/>
</linearGradient>
<linearGradient id="barGrad" x1="0" y1="1" x2="0" y2="0">
  <stop offset="0%" stop-color="#0EA5E9"/>
  <stop offset="52%" stop-color="#8B5CF6"/>
  <stop offset="100%" stop-color="#EC4899"/>
</linearGradient>
<linearGradient id="areaGrad" x1="0" y1="0" x2="0" y2="1">
  <stop offset="0%" stop-color="#F472B6" stop-opacity="0.38"/>
  <stop offset="55%" stop-color="#8B5CF6" stop-opacity="0.16"/>
  <stop offset="100%" stop-color="#06B6D4" stop-opacity="0.0"/>
</linearGradient>
<radialGradient id="glowCyan" cx="50%" cy="50%" r="50%">
  <stop offset="0%" stop-color="#06B6D4" stop-opacity="0.22"/>
  <stop offset="100%" stop-color="#06B6D4" stop-opacity="0"/>
</radialGradient>
<radialGradient id="glowPink" cx="50%" cy="50%" r="50%">
  <stop offset="0%" stop-color="#EC4899" stop-opacity="0.20"/>
  <stop offset="100%" stop-color="#EC4899" stop-opacity="0"/>
</radialGradient>
<radialGradient id="glowViolet" cx="50%" cy="50%" r="50%">
  <stop offset="0%" stop-color="#8B5CF6" stop-opacity="0.20"/>
  <stop offset="100%" stop-color="#8B5CF6" stop-opacity="0"/>
</radialGradient>
<filter id="softGlow" x="-20%" y="-20%" width="140%" height="140%">
  <feGaussianBlur stdDeviation="2.5" result="b"/>
  <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
</filter>
<pattern id="microGrid" width="32" height="32" patternUnits="userSpaceOnUse">
  <path d="M 32 0 L 0 0 0 32" fill="none" stroke="#94A3B8" stroke-opacity="0.05" stroke-width="1"/>
</pattern>
</defs>""",
        f'<rect width="{W}" height="{H}" rx="28" fill="url(#bg)"/>',
        f'<rect width="{W}" height="{H}" rx="28" fill="url(#microGrid)"/>',
        '<circle cx="200" cy="80" r="320" fill="url(#glowCyan)"/>',
        '<circle cx="1320" cy="180" r="360" fill="url(#glowPink)"/>',
        '<circle cx="760" cy="1100" r="420" fill="url(#glowViolet)"/>',
        f'<rect x="1.5" y="1.5" width="{W-3}" height="{H-3}" rx="27" fill="none" stroke="url(#cardBorder)" stroke-width="1.5"/>',
        # Header
        '<rect x="52" y="34" width="12" height="58" rx="6" fill="url(#barGrad)"/>',
        '<text x="80" y="66" font-family="Segoe UI, Arial, sans-serif" font-size="34" font-weight="800" fill="url(#titleGrad)" letter-spacing="1">ROHAN NAIK · ANALYTICS HUB</text>',
        txt(82, 92, "GITHUB INTELLIGENCE  ·  LIVE REPOSITORY & CONTRIBUTION TELEMETRY", 12, "#7DD3FC", "600", spacing="2.2"),
        # Live status pill
        '<rect x="1220" y="38" width="248" height="32" rx="16" fill="#0F172A" stroke="#10B981" stroke-opacity="0.55"/>',
        '<circle cx="1242" cy="54" r="5" fill="#10B981"><animate attributeName="opacity" values="1;0.3;1" dur="2s" repeatCount="indefinite"/></circle>',
        txt(1258, 59, "LIVE TELEMETRY · ACTIVE", 11, "#6EE7B7", "700", spacing="1.2"),
        txt(1468, 92, f"UPDATED {now}", 11, "#94A3B8", "500", "end"),
        '<path d="M52 118 H1468" stroke="url(#titleGrad)" stroke-opacity="0.35" stroke-width="1.5"/>',
    ]

    # 6 Vibrant KPI cards
    kpis = [
        ("TOTAL CONTRIBUTIONS", f"{all_contrib:,}", f"+{recent_30} in last 30 days", "#06B6D4", "#38BDF8", "⚡"),
        ("COMMITS", f"{commits:,}", f"{avg_active:.1f} avg / active day", "#10B981", "#34D399", "◈"),
        ("REPOSITORIES", f"{repo_count:,}", f"{followers} followers · {following} following", "#8B5CF6", "#A78BFA", "⬡"),
        ("STARS EARNED", f"{stars:,}", f"{forks:,} forks · {reviews} reviews", "#F59E0B", "#FBBF24", "★"),
        ("LONGEST STREAK", f"{longest_streak} days", f"Current streak: {current_streak}d", "#EC4899", "#F472B6", "▲"),
        ("ACTIVE DAYS", f"{active_days} days", f"Peak: {peak_day[1]} ({peak_day[0][5:] if peak_day[0] != '—' else '—'})", "#3B82F6", "#60A5FA", "●"),
    ]
    cw = 224
    cg = 14
    for i, (label, val, sub, c1, c2, glyph) in enumerate(kpis):
        x = 52 + i * (cw + cg)
        gid = f"kpiGrad{i}"
        s.append(f'<defs><linearGradient id="{gid}" x1="0" y1="0" x2="1" y2="0"><stop stop-color="{c1}"/><stop offset="100%" stop-color="{c2}"/></linearGradient></defs>')
        s.append(f'<rect x="{x}" y="142" width="{cw}" height="122" rx="18" fill="#0F172A" fill-opacity="0.92" stroke="{c1}" stroke-opacity="0.38" stroke-width="1.2"/>')
        s.append(f'<rect x="{x+18}" y="142" width="{cw-36}" height="4" rx="2" fill="url(#{gid})"/>')
        s.append(f'<circle cx="{x+cw-28}" cy="172" r="14" fill="{c1}" fill-opacity="0.16"/>')
        s.append(txt(x + cw - 28, 177, glyph, 14, c2, "700", "middle"))
        s.append(txt(x + 20, 174, label, 10, "#94A3B8", "700", spacing="1"))
        s.append(txt(x + 20, 218, val, 30, "#F8FAFC", "800"))
        s.append(txt(x + 20, 244, sub, 11, c2, "600"))

    # Panel 1: Vibrant Donut / Pie Language Distribution
    s.append(panel(52, 290, 696, 370, "LANGUAGE BREAKDOWN", "Repository source bytes across owned repos · interactive hover", "#06B6D4"))
    s.append(donut_slices(225, 490, 108, lang_items, total_bytes, stroke_w=32))
    s.append('<circle cx="225" cy="490" r="82" fill="#0B1124" stroke="#334155" stroke-width="1"/>')
    s.append(txt(225, 484, str(len(lang_bytes)), 34, "#F8FAFC", "800", "middle"))
    s.append(txt(225, 506, "LANGUAGES", 10, "#38BDF8", "700", "middle", spacing="1.8"))
    s.append(txt(225, 524, format_bytes(total_bytes), 10, "#94A3B8", "600", "middle"))

    for i, (name, value, color) in enumerate(lang_items[:7]):
        yy = 382 + i * 38
        pct = (100.0 * value / total_bytes) if total_bytes else 0.0
        bar_max = 175
        bw = max(4.0, bar_max * pct / 100.0)
        s.append(f'<circle cx="388" cy="{yy-4}" r="6" fill="{color}" filter="url(#softGlow)"/>')
        s.append(txt(404, yy, name[:18], 13, "#E2E8F0", "600"))
        s.append(f'<rect x="550" y="{yy-10}" width="{bar_max}" height="9" rx="4.5" fill="#1E293B"/>')
        s.append(f'<rect x="550" y="{yy-10}" width="{bw:.1f}" height="9" rx="4.5" fill="{color}"/>')
        s.append(txt(726, yy - 15, f"{pct:.1f}%", 11, color, "700", "end"))

    # Panel 2: Aurora 52-week Contribution Heatmap
    s.append(panel(772, 290, 696, 370, "CONTRIBUTION HEATMAP", "365-day coding rhythm · electric aurora intensity scale", "#EC4899"))
    levels_map = {"NONE": 0, "FIRST_QUARTILE": 1, "SECOND_QUARTILE": 2, "THIRD_QUARTILE": 3, "FOURTH_QUARTILE": 4}
    cell, gap = 9, 2.8
    x0, y0 = 816, 396
    seen_months = set()
    # day labels
    for r_idx, dlabel in [(0, "Mon"), (2, "Wed"), (4, "Fri"), (6, "Sun")]:
        s.append(txt(806, y0 + r_idx * (cell + gap) + 7.5, dlabel, 9, "#64748B", "600", "end"))
    for i, d in enumerate(days):
        dt = datetime.strptime(d["date"], "%Y-%m-%d")
        col = i // 7
        row = dt.weekday()
        count = d["contributionCount"]
        lvl_str = d.get("contributionLevel")
        lvl = levels_map.get(lvl_str, infer_level(count, maxc)) if lvl_str else infer_level(count, maxc)
        xx = x0 + col * (cell + gap)
        yy = y0 + row * (cell + gap)
        mkey = (dt.year, dt.month)
        if mkey not in seen_months and col < 51:
            seen_months.add(mkey)
            s.append(txt(xx, y0 - 10, MONTH_NAMES[dt.month], 9, "#94A3B8", "600"))
        color = HEAT_COLORS[lvl]
        stroke = ' stroke="#FDE047" stroke-width="1.3"' if d["date"] == peak_day[0] and count > 0 else ""
        s.append(f'<rect x="{xx:.1f}" y="{yy:.1f}" width="{cell}" height="{cell}" rx="2.5" fill="{color}"{stroke}><title>{esc(d["date"])}: {count} contributions</title></rect>')

    # Legend
    s.append(txt(816, 514, "LESS", 9, "#64748B", "700", spacing="1"))
    for li, lc in enumerate(HEAT_COLORS):
        s.append(f'<rect x="{856 + li * 17}" y="504" width="11" height="11" rx="2.5" fill="{lc}"/>')
    s.append(txt(947, 514, "MORE", 9, "#64748B", "700", spacing="1"))
    s.append(txt(1442, 514, "GOLD RING = PEAK DAY", 9, "#FDE047", "700", "end", spacing="0.8"))

    # Mini insight cards under heatmap
    insights = [
        ("TOTAL YEAR", f"{all_contrib:,}", "#06B6D4"),
        ("LAST 30 DAYS", f"{recent_30:,}", "#8B5CF6"),
        ("PEAK DAY", f"{peak_day[1]} commits", "#F472B6"),
        ("PRS · ISSUES", f"{prs} PR · {issues} ISS", "#10B981"),
    ]
    for ii, (ilabel, ival, icol) in enumerate(insights):
        ix = 798 + ii * 164
        s.append(f'<rect x="{ix}" y="544" width="152" height="78" rx="14" fill="#131C33" stroke="{icol}" stroke-opacity="0.35"/>')
        s.append(txt(ix + 14, 570, ilabel, 9, "#94A3B8", "700", spacing="1"))
        s.append(txt(ix + 14, 602, ival, 18, icol, "800"))

    # Panel 3: Monthly Velocity Combo Chart (Bars + Area + Trend Curve)
    s.append(panel(52, 686, 860, 290, "MONTHLY CONTRIBUTION VELOCITY", "Last 12 months · gradient volume bars + smooth momentum curve", "#8B5CF6"))
    monthly = Counter()
    for d in days:
        monthly[d["date"][:7]] += d["contributionCount"]
    months = sorted(monthly.items())[-12:]
    maxv = max([v for _, v in months] or [1])
    gx, gy, gw, gh = 92, 774, 780, 145
    for grid_i in range(4):
        ly = gy + gh - (gh * grid_i / 3)
        gv = round(maxv * grid_i / 3)
        s.append(f'<line x1="{gx}" y1="{ly:.1f}" x2="{gx+gw}" y2="{ly:.1f}" stroke="#334155" stroke-dasharray="4 6" stroke-opacity="0.55"/>')
        s.append(txt(gx - 10, ly + 4, str(gv), 9, "#64748B", "600", "end"))

    step_x = gw / max(1, len(months))
    pts = []
    for i, (mstr, val) in enumerate(months):
        cx = gx + step_x * i + step_x / 2
        bh = (gh - 8) * val / maxv if maxv else 0
        by = gy + gh - bh
        pts.append((cx, by))
        s.append(f'<rect x="{cx-16:.1f}" y="{by:.1f}" width="32" height="{max(0, bh):.1f}" rx="7" fill="url(#barGrad)" opacity="0.82"><title>{mstr}: {val} contributions</title></rect>')
        m_num = int(mstr[5:7])
        s.append(txt(cx, gy + gh + 22, MONTH_NAMES[m_num], 10, "#94A3B8", "600", "middle"))
        if val > 0:
            s.append(txt(cx, by - 9, str(val), 10, "#F8FAFC", "700", "middle"))
    if len(pts) > 1:
        line_d = smooth_path(pts)
        area_d = f"{line_d} L{pts[-1][0]:.1f},{gy+gh:.1f} L{pts[0][0]:.1f},{gy+gh:.1f} Z"
        s.append(f'<path d="{area_d}" fill="url(#areaGrad)"/>')
        s.append(f'<path d="{line_d}" fill="none" stroke="#F472B6" stroke-width="2.5" filter="url(#softGlow)"/>')
        for cx, cy in pts:
            s.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="4" fill="#F8FAFC" stroke="#EC4899" stroke-width="2"/>')

    # Panel 4: Weekday Activity Breakdown
    s.append(panel(936, 686, 532, 290, "WEEKDAY RHYTHM", "When commits happen most · Mon–Sun", "#F59E0B"))
    wk_counts = [0] * 7
    for d in days:
        dt = datetime.strptime(d["date"], "%Y-%m-%d")
        wk_counts[dt.weekday()] += d["contributionCount"]
    wk_max = max(wk_counts or [1])
    best_wk = wk_counts.index(wk_max)
    for wi in range(7):
        yy = 782 + wi * 26
        val = wk_counts[wi]
        bw = (280 * val / wk_max) if wk_max else 0
        col = WEEKDAY_COLORS[wi]
        s.append(txt(966, yy, WEEKDAY_NAMES[wi], 10, "#F8FAFC" if wi == best_wk else "#94A3B8", "700"))
        s.append(f'<rect x="1020" y="{yy-10}" width="280" height="12" rx="6" fill="#1E293B"/>')
        if bw > 0:
            s.append(f'<rect x="1020" y="{yy-10}" width="{max(8, bw):.1f}" height="12" rx="6" fill="{col}" filter="url(#softGlow)"/>')
        s.append(txt(1316, yy, f"{val}", 11, col, "700"))
        if wi == best_wk and val > 0:
            s.append(txt(1442, yy, "PEAK", 9, "#FDE047", "800", "end", spacing="0.8"))

    # Panel 5: Top Repositories Showcase
    s.append(panel(52, 1002, 1416, 188, "TOP REPOSITORIES", "Ranked by stars & activity · click any card on GitHub to explore", "#10B981"))
    top = sorted(repos, key=lambda r: (r["stargazerCount"], r["forkCount"]), reverse=True)[:5]
    rw = 262
    rg = 14
    for i, r in enumerate(top):
        rx = 78 + i * (rw + rg)
        lang_name = (r.get("primaryLanguage") or {}).get("name", "Project")
        lcol = LANG_PALETTE.get(lang_name, VIBRANT_PALETTE[i % len(VIBRANT_PALETTE)])
        s.append(f'<a href="{esc(r["url"])}">')
        s.append(f'<rect x="{rx}" y="1078" width="{rw}" height="88" rx="14" fill="#131C33" stroke="{lcol}" stroke-opacity="0.45" stroke-width="1.2"/>')
        s.append(f'<rect x="{rx}" y="1096" width="4" height="52" rx="2" fill="{lcol}"/>')
        s.append(txt(rx + 18, 1106, r["name"][:23] + ("…" if len(r["name"]) > 23 else ""), 14, "#F8FAFC", "700"))
        s.append(f'<rect x="{rx+18}" y="1120" width="9" height="9" rx="4.5" fill="{lcol}"/>')
        s.append(txt(rx + 33, 1129, lang_name, 11, "#CBD5E1", "600"))
        s.append(txt(rx + 18, 1152, f"★ {r['stargazerCount']}   ⑂ {r['forkCount']}", 11, lcol, "700"))
        s.append(txt(rx + rw - 16, 1152, "OPEN ↗", 10, "#94A3B8", "700", "end"))
        s.append("</a>")

    # Footer
    s.append(txt(52, 1226, "SOURCE: GITHUB GRAPHQL API  ·  AUTO-UPDATED DAILY VIA GITHUB ACTIONS  ·  SELF-HOSTED ANALYTICS", 10, "#64748B", "600", spacing="1"))
    s.append(txt(1468, 1226, f"@{USER.upper()}  ·  RXTRACKER", 11, "#38BDF8", "700", "end", spacing="1.2"))
    s.append("</svg>")

    os.makedirs("assets", exist_ok=True)
    with open(OUT_ANALYTICS, "w", encoding="utf-8") as f:
        f.write("\n".join(s))
    print(f"Generated {OUT_ANALYTICS}: {len(repos)} repos, {len(days)} days, {len(lang_bytes)} langs.")


def build_activity_graph(data):
    """Build a vibrant self-hosted replacement for github-readme-activity-graph."""
    cal = data["contributionsCollection"]["contributionCalendar"]
    days = [d for w in cal["weeks"] for d in w["contributionDays"]][-60:]
    all_days = [d for w in cal["weeks"] for d in w["contributionDays"]][-365:]
    longest, current, active, peak = compute_streaks(all_days)
    total_60 = sum(d["contributionCount"] for d in days)
    maxc = max([d["contributionCount"] for d in days] or [1])

    W, H = 1280, 390
    gx, gy, gw, gh = 78, 108, 1150, 200
    pts = []
    for i, d in enumerate(days):
        x = gx + (gw * i / max(1, len(days) - 1))
        y = gy + gh - (gh * 0.88 * d["contributionCount"] / maxc)
        pts.append((x, y, d["date"], d["contributionCount"]))

    line_d = smooth_path([(x, y) for x, y, _, _ in pts])
    area_d = f"{line_d} L{pts[-1][0]:.1f},{gy+gh:.1f} L{pts[0][0]:.1f},{gy+gh:.1f} Z" if pts else ""

    s = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="60-Day Contribution Activity Curve">',
        """<defs>
<linearGradient id="agBg" x1="0" y1="0" x2="1" y2="1">
  <stop offset="0%" stop-color="#050816"/>
  <stop offset="55%" stop-color="#0E142B"/>
  <stop offset="100%" stop-color="#190E33"/>
</linearGradient>
<linearGradient id="agLine" x1="0" y1="0" x2="1" y2="0">
  <stop offset="0%" stop-color="#06B6D4"/>
  <stop offset="40%" stop-color="#8B5CF6"/>
  <stop offset="75%" stop-color="#EC4899"/>
  <stop offset="100%" stop-color="#FBBF24"/>
</linearGradient>
<linearGradient id="agArea" x1="0" y1="0" x2="0" y2="1">
  <stop offset="0%" stop-color="#8B5CF6" stop-opacity="0.45"/>
  <stop offset="55%" stop-color="#06B6D4" stop-opacity="0.16"/>
  <stop offset="100%" stop-color="#06B6D4" stop-opacity="0"/>
</linearGradient>
<linearGradient id="agBorder" x1="0" y1="0" x2="1" y2="0">
  <stop offset="0%" stop-color="#06B6D4" stop-opacity="0.45"/>
  <stop offset="50%" stop-color="#8B5CF6" stop-opacity="0.4"/>
  <stop offset="100%" stop-color="#EC4899" stop-opacity="0.45"/>
</linearGradient>
<filter id="agGlow" x="-15%" y="-25%" width="130%" height="150%">
  <feGaussianBlur stdDeviation="3" result="b"/>
  <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
</filter>
</defs>""",
        f'<rect width="{W}" height="{H}" rx="22" fill="url(#agBg)"/>',
        f'<rect x="1" y="1" width="{W-2}" height="{H-2}" rx="21" fill="none" stroke="url(#agBorder)" stroke-width="1.4"/>',
        txt(52, 46, "ROHAN NAIK — 60-DAY CONTRIBUTION VELOCITY", 20, "#F8FAFC", "800", spacing="0.8"),
        txt(52, 68, "Daily commit momentum · auto-refreshed from GitHub GraphQL (zero third-party downtime)", 11, "#94A3B8", "500"),
        # summary pills right side
        f'<rect x="850" y="28" width="122" height="42" rx="10" fill="#131C33" stroke="#06B6D4" stroke-opacity="0.45"/>',
        txt(911, 45, "60D TOTAL", 9, "#94A3B8", "700", "middle", spacing="0.8"),
        txt(911, 63, str(total_60), 14, "#38BDF8", "800", "middle"),
        f'<rect x="984" y="28" width="122" height="42" rx="10" fill="#131C33" stroke="#EC4899" stroke-opacity="0.45"/>',
        txt(1045, 45, "BEST STREAK", 9, "#94A3B8", "700", "middle", spacing="0.8"),
        txt(1045, 63, f"{longest} days", 14, "#F472B6", "800", "middle"),
        f'<rect x="1118" y="28" width="110" height="42" rx="10" fill="#131C33" stroke="#FBBF24" stroke-opacity="0.45"/>',
        txt(1173, 45, "PEAK DAY", 9, "#94A3B8", "700", "middle", spacing="0.8"),
        txt(1173, 63, f"{peak[1]}", 14, "#FBBF24", "800", "middle"),
    ]

    for gi in range(5):
        ly = gy + gh - (gh * 0.88 * gi / 4)
        gv = round(maxc * gi / 4)
        s.append(f'<line x1="{gx}" y1="{ly:.1f}" x2="{gx+gw}" y2="{ly:.1f}" stroke="#334155" stroke-dasharray="4 7" stroke-opacity="0.5"/>')
        s.append(txt(gx - 12, ly + 4, str(gv), 10, "#64748B", "600", "end"))

    if area_d:
        s.append(f'<path d="{area_d}" fill="url(#agArea)"/>')
        s.append(f'<path d="{line_d}" fill="none" stroke="url(#agLine)" stroke-width="3.2" stroke-linecap="round" filter="url(#agGlow)"/>')

    # Dots and sparse X labels
    for i, (x, y, date, cnt) in enumerate(pts):
        if i % 8 == 0 or i == len(pts) - 1:
            lbl = f"{MONTH_NAMES[int(date[5:7])]} {int(date[8:10])}"
            s.append(txt(x, gy + gh + 26, lbl, 10, "#94A3B8", "600", "middle"))
        if cnt > 0:
            col = "#FBBF24" if cnt == maxc else "#F472B6" if cnt >= maxc * 0.6 else "#A78BFA" if cnt >= maxc * 0.3 else "#38BDF8"
            s.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{5.5 if cnt == maxc else 3.8}" fill="#0B1124" stroke="{col}" stroke-width="2.2"><title>{date}: {cnt} contributions</title></circle>')
            if cnt >= maxc * 0.7:
                s.append(txt(x, y - 12, str(cnt), 10, col, "800", "middle"))

    s.append(txt(52, 366, f"ACTIVE DAYS (1Y): {active}   ·   CURRENT STREAK: {current}d   ·   GITHUB.COM/{USER.upper()}", 10, "#64748B", "600", spacing="0.8"))
    s.append(txt(1228, 366, "SELF-HOSTED SVG · ALWAYS ONLINE", 10, "#34D399", "700", "end", spacing="0.8"))
    s.append("</svg>")

    with open(OUT_ACTIVITY, "w", encoding="utf-8") as f:
        f.write("\n".join(s))
    print(f"Generated {OUT_ACTIVITY}: {len(days)} days plotted, total={total_60}.")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--snapshot", help="Optional JSON snapshot file for offline rendering")
    args = parser.parse_args()
    if args.snapshot:
        with open(args.snapshot, encoding="utf-8") as f:
            data = json.load(f)
    else:
        if not TOKEN:
            raise SystemExit("GITHUB_TOKEN is required (or pass --snapshot <file>).")
        data = gql()
    build_analytics(data)
    build_activity_graph(data)


if __name__ == "__main__":
    main()
