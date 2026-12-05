#!/usr/bin/env python3
"""Build a live, self-hosted SVG GitHub profile analytics dashboard."""
import json, os, urllib.request, urllib.error, html, math
from datetime import datetime, timezone, timedelta
from collections import Counter

USER = "stds9308Rohan"
TOKEN = os.environ.get("GITHUB_TOKEN", "")
API = "https://api.github.com/graphql"
OUT = "assets/profile-analytics.svg"
COLORS = ["#38BDF8", "#A78BFA", "#F59E0B", "#34D399", "#F472B6", "#60A5FA", "#FB7185", "#2DD4BF"]

QUERY = """
query($login:String!) {
  user(login:$login) {
    name login createdAt followers { totalCount } following { totalCount }
    repositories(first:100, ownerAffiliations:OWNER, orderBy:{field:UPDATED_AT,direction:DESC}) {
      totalCount nodes {
        name url stargazerCount forkCount primaryLanguage { name color }
        languages(first:10, orderBy:SIZE) { edges { size node { name color } } }
      }
    }
    contributionsCollection {
      totalCommitContributions totalIssueContributions totalPullRequestContributions
      totalRepositoryContributions restrictedContributionsCount
      contributionCalendar {
        totalContributions weeks { contributionDays { date contributionCount contributionLevel } }
      }
    }
  }
}
"""

def gql():
    req = urllib.request.Request(API, data=json.dumps({"query":QUERY,"variables":{"login":USER}}).encode(),
        headers={"Authorization":"Bearer "+TOKEN,"Content-Type":"application/json","User-Agent":USER})
    with urllib.request.urlopen(req, timeout=30) as response:
        payload=json.loads(response.read().decode())
    if payload.get("errors"): raise RuntimeError(str(payload["errors"]))
    return payload["data"]["user"]

def esc(v): return html.escape(str(v), quote=True)
def text(x,y,value,size=16,color="#dbeafe",weight="normal",anchor="start"):
    return f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}">{esc(value)}</text>'
def panel(x,y,w,h,title,subtitle=""):
    out=[f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="18" fill="#111b2b" stroke="#26364c"/>',
         text(x+24,y+34,title,19,"#e5f3ff","700")]
    if subtitle: out.append(text(x+24,y+56,subtitle,11,"#7890a9"))
    return "".join(out)
def ring(cx,cy,r,values,total):
    if total<=0: return '<circle cx="%s" cy="%s" r="%s" fill="none" stroke="#26364c" stroke-width="20"/>'%(cx,cy,r)
    parts=[]; angle=-math.pi/2
    for i,(label,value,color) in enumerate(values):
        if value<=0: continue
        sweep=2*math.pi*value/total
        end=angle+sweep
        x1,y1=cx+r*math.cos(angle),cy+r*math.sin(angle)
        x2,y2=cx+r*math.cos(end),cy+r*math.sin(end)
        large=1 if sweep>math.pi else 0
        parts.append(f'<path d="M{x1:.2f},{y1:.2f} A{r},{r} 0 {large},1 {x2:.2f},{y2:.2f}" fill="none" stroke="{color}" stroke-width="22" stroke-linecap="butt"/>')
        angle=end
    return "".join(parts)
def build(data):
    repos=data["repositories"]["nodes"]
    contrib=data["contributionsCollection"]
    cal=contrib["contributionCalendar"]
    days=[d for w in cal["weeks"] for d in w["contributionDays"]]
    lang=Counter()
    lang_colors={}
    for repo in repos:
        for edge in repo.get("languages",{}).get("edges",[]):
            node=edge["node"]; lang[node["name"]]+=edge["size"]; lang_colors[node["name"]]=node.get("color") or "#64748b"
    languages=lang.most_common(7)
    lang_items=[(n,v,lang_colors.get(n,COLORS[i%len(COLORS)])) for i,(n,v) in enumerate(languages)]
    total_bytes=sum(lang.values())
    stars=sum(r["stargazerCount"] for r in repos)
    forks=sum(r["forkCount"] for r in repos)
    commits=contrib["totalCommitContributions"]
    prs=contrib["totalPullRequestContributions"]
    issues=contrib["totalIssueContributions"]
    all_contrib=cal["totalContributions"]
    now=datetime.now(timezone.utc).strftime("%d %b %Y · %H:%M UTC")
    W,H=1500,1190
    s=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
       '<defs><linearGradient id="bg" x2="1" y2="1"><stop stop-color="#080e19"/><stop offset="1" stop-color="#101e32"/></linearGradient><linearGradient id="accent" x2="1"><stop stop-color="#38bdf8"/><stop offset="1" stop-color="#a78bfa"/></linearGradient><filter id="glow"><feGaussianBlur stdDeviation="4" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter></defs>',
       f'<rect width="{W}" height="{H}" rx="24" fill="url(#bg)"/>',
       '<path d="M0 120 H1500" stroke="#26364c"/>',
       text(54,57,"ROHAN.NAIK",31,"#f1f7ff","800"),
       text(56,84,"GITHUB INTELLIGENCE  /  DEVELOPER ANALYTICS",12,"#7dd3fc","600"),
       text(1440,54,"LIVE PROFILE TELEMETRY",12,"#34d399","700","end"),
       text(1440,82,"UPDATED "+now,11,"#7890a9","normal","end")]
    # KPI cards
    metrics=[("TOTAL CONTRIBUTIONS",f"{all_contrib:,}","This contribution year"),
             ("COMMITS",f"{commits:,}","Contribution commits"),
             ("REPOSITORIES",f'{data["repositories"]["totalCount"]:,}',"Owned public & private"),
             ("STARS EARNED",f"{stars:,}",f"{forks:,} repository forks"),
             ("PULL REQUESTS",f"{prs:,}","Contribution activity"),
             ("ISSUES",f"{issues:,}","Contribution activity")]
    for i,(label,value,sub) in enumerate(metrics):
        x=54+i*238
        s += [f'<rect x="{x}" y="145" width="220" height="112" rx="14" fill="#111b2b" stroke="#26364c"/>',
              text(x+17,174,label,10,"#7f9ab5","700"),text(x+17,218,value,30,"#e8f5ff","800"),
              text(x+17,240,sub,10,"#7890a9")]
    # Language donut
    s.append(panel(54,284,690,350,"LANGUAGE DISTRIBUTION","Aggregated repository source bytes · top languages"))
    s.append(ring(245,470,112,lang_items,total_bytes))
    s.append(f'<circle cx="245" cy="470" r="78" fill="#111b2b"/>')
    s += [text(245,464,f"{len(lang)}",28,"#f1f7ff","800","middle"),text(245,488,"LANGUAGES",10,"#7890a9","700","middle")]
    for i,(name,value,color) in enumerate(lang_items):
        yy=380+i*34
        pct=(100*value/total_bytes) if total_bytes else 0
        s += [f'<rect x="420" y="{yy-12}" width="11" height="11" rx="3" fill="{color}"/>',
              text(441,yy,name,13,"#c9d9ea","600"),text(704,yy,f"{pct:.1f}%",12,"#7dd3fc","600","end")]
    # Contribution heatmap
    s.append(panel(770,284,676,350,"CONTRIBUTION HEATMAP","Daily contribution intensity · GitHub contribution calendar"))
    # days in chronological grid; align columns by week
    levels={"NONE":0,"FIRST_QUARTILE":1,"SECOND_QUARTILE":2,"THIRD_QUARTILE":3,"FOURTH_QUARTILE":4}
    cell=11; gap=4; x0=798; y0=355
    for i,d in enumerate(days):
        dt=datetime.strptime(d["date"],"%Y-%m-%d")
        col=i//7; row=dt.weekday()
        count=d["contributionCount"]; level=levels.get(d.get("contributionLevel","NONE"),0)
        color=["#172638","#164e63","#0e7490","#0891b2","#67e8f9"][level]
        xx=x0+col*(cell+gap); yy=y0+row*(cell+gap)
        s.append(f'<rect x="{xx}" y="{yy}" width="{cell}" height="{cell}" rx="2" fill="{color}"><title>{esc(d["date"])}: {count} contributions</title></rect>')
    s += [text(798,485,"LESS",9,"#7890a9"),*[f'<rect x="{840+i*18}" y="475" width="11" height="11" rx="2" fill="{c}"/>' for i,c in enumerate(["#172638","#164e63","#0e7490","#0891b2","#67e8f9"])],text(951,485,"MORE",9,"#7890a9")]
    s.append(text(798,525,f"{all_contrib:,} contributions in the current contribution year",13,"#c9d9ea","600"))
    # Monthly trend bars
    s.append(panel(54,660,690,260,"MONTHLY CONTRIBUTION TREND","Contribution calendar · monthly totals"))
    monthly=Counter()
    for d in days: monthly[d["date"][:7]]+=d["contributionCount"]
    months=sorted(monthly.items())[-12:]
    maxv=max([v for _,v in months] or [1])
    for i,(month,val) in enumerate(months):
        x=88+i*52; bh=130*val/maxv if maxv else 0
        s += [f'<rect x="{x}" y="{845-bh:.1f}" width="28" height="{bh:.1f}" rx="5" fill="url(#accent)"/>',
              text(x+14,868,month[5:],9,"#8ca4bd","normal","middle"),text(x+14,835-bh,str(val),9,"#c9d9ea","normal","middle")]
    # Isometric contribution terrain
    s.append(panel(770,660,676,260,"ISOMETRIC CONTRIBUTION TERRAIN","3D-style activity landscape · daily contribution volume"))
    recent=days[-140:]
    base_x=830; base_y=855
    for i,d in enumerate(recent):
        count=d["contributionCount"]
        col=i//14; row=i%14
        xx=base_x+col*22-row*7; yy=base_y-col*7-row*4
        h=min(60,5+count*5)
        color=["#164e63","#0e7490","#0891b2","#38bdf8","#a78bfa"][min(4,int(count/3))]
        s.append(f'<path d="M{xx},{yy-h} l8,-4 8,4 -8,4 z" fill="#bae6fd" opacity=".85"/><path d="M{xx},{yy-h} l0,{h} 8,4 0,-{h} -8,-4" fill="{color}"/><path d="M{xx+8},{yy-h+4} l8,-4 0,{h} -8,4 z" fill="#1e3a5f"/>')
    # Top repositories
    s.append(panel(54,946,1392,190,"TOP REPOSITORIES","Ranked by stars · top 5 owned repositories"))
    top=sorted(repos,key=lambda r:(r["stargazerCount"],r["forkCount"]),reverse=True)[:5]
    for i,r in enumerate(top):
        x=82+i*270
        s += [text(x,1005,r["name"][:26],14,"#e5f3ff","700"),
              text(x,1034,"★ "+str(r["stargazerCount"])+"   ⑂ "+str(r["forkCount"]),12,"#7dd3fc","600"),
              text(x,1062,(r.get("primaryLanguage") or {}).get("name","No primary language"),11,"#8ca4bd"),
              f'<a href="{esc(r["url"])}"><rect x="{x-8}" y="980" width="250" height="90" rx="8" fill="transparent"/></a>']
    s += [text(54,1168,"DATA SOURCE: GITHUB GRAPHQL API  ·  AUTOMATED WORKFLOW  ·  CONTRIBUTION DATA MAY INCLUDE PRIVATE ACTIVITY",10,"#607891"),
          text(1446,1168,"STDS9308ROHAN",10,"#7dd3fc","700","end"),"</svg>"]
    os.makedirs("assets",exist_ok=True)
    with open(OUT,"w",encoding="utf-8") as f: f.write("\n".join(s))
    print(f"Generated {OUT}: {len(repos)} repositories, {len(days)} contribution days, {len(lang)} languages.")

if __name__=="__main__":
    if not TOKEN: raise SystemExit("GITHUB_TOKEN is required.")
    build(gql())
