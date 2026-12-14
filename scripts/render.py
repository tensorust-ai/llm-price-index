"""Static HTML for the index page (inline SVG charts, schema.org Dataset + FAQPage)."""
import datetime as dt, html, json
from pathlib import Path

COLORS = {"flagship": ("#257de0", "#338ced"), "mid": ("#f47230", "#e76624"), "small": ("#00b894", "#00a888")}
LABEL = {"flagship": "Flagship", "mid": "Mid", "small": "Small"}
HF = "https://huggingface.co/datasets/tensorust/llm-price-index"
KAGGLE = "https://www.kaggle.com/datasets/tensorust/llm-price-index"
GH = "https://github.com/tensorust-ai/llm-price-index"
e = html.escape

def chart(series, key, title, unit, logy=False):
    import math
    W, H, L, R, Tp, B = 720, 300, 56, 92, 16, 34
    pts = {t: [(s["date"], s[key]) for s in series if s["tier"] == t and s[key] is not None] for t in COLORS}
    ds = sorted({d for v in pts.values() for d, _ in v})
    d0 = dt.date.fromisoformat(ds[0]); d1 = dt.date.fromisoformat(ds[-1])
    span = max(1, (d1 - d0).days)
    vals = [y for v in pts.values() for _, y in v]
    f = (lambda y: math.log10(y)) if logy else (lambda y: y)
    lo, hi = f(min(vals)), f(max(vals))
    if logy:
        lo, hi = math.floor(lo), math.ceil(hi)
    else:
        lo, hi = math.floor(min(lo, 100) - 1), math.ceil(max(hi, 100) + 1)
    X = lambda d: L + (dt.date.fromisoformat(d) - d0).days / span * (W - L - R)
    Y = lambda y: Tp + (1 - (f(y) - lo) / (hi - lo)) * (H - Tp - B)
    g = []
    ticks = [10 ** k for k in range(int(lo), int(hi) + 1)] if logy else [lo + (hi - lo) * i / 4 for i in range(5)]
    for v in ticks:
        y = Y(v) if logy else Tp + (1 - (v - lo) / (hi - lo)) * (H - Tp - B)
        lab = (f"${v:g}" if logy else f"{v:.1f}")
        g.append(f'<line x1="{L}" x2="{W-R}" y1="{y:.1f}" y2="{y:.1f}" class="grid"/><text x="{L-6}" y="{y+4:.1f}" text-anchor="end" class="ax">{lab}</text>')
    months = sorted({d[:7] for d in ds})
    for m in months:
        md = max(d0, dt.date.fromisoformat(m + "-01"))
        x = L + (md - d0).days / span * (W - L - R)
        g.append(f'<text x="{x:.1f}" y="{H-12}" class="ax">{md.strftime("%b %d")}</text>')
    lines = []
    for t, v in pts.items():
        if not v: continue
        path = " ".join(f'{"M" if i == 0 else "L"}{X(d):.1f},{Y(y):.1f}' for i, (d, y) in enumerate(v))
        lines.append(f'<path d="{path}" class="s-{t}" fill="none" stroke-width="2"/>')
        for d, y in v:
            lines.append(f'<circle cx="{X(d):.1f}" cy="{Y(y):.1f}" r="4" class="p-{t}"><title>{LABEL[t]} {d}: {y:g}{unit}</title></circle>')
    ends = {}
    for t, v in pts.items():
        if v: ends.setdefault(v[-1][1], []).append((t, v[-1][0]))
    placed = []
    for y, ts in sorted(ends.items(), key=lambda kv: -kv[0]):
        yy = Y(y) + 4
        if placed and yy - placed[-1] < 14: yy = placed[-1] + 14
        placed.append(yy)
        lines.append(f'<text x="{X(ts[0][1])+8:.1f}" y="{yy:.1f}" class="lab">{", ".join(LABEL[t] for t, _ in ts)} {y:g}</text>')
    return f'<figure><figcaption>{e(title)}</figcaption><svg viewBox="0 0 {W} {H}" role="img" aria-label="{e(title)}">{"".join(g)}{"".join(lines)}</svg></figure>'

def page(s, out, product):
    out.parent.mkdir(exist_ok=True)
    ser = s["series"]; last = s["dates"][-1]; first = s["dates"][0]
    rows = "".join(f'<tr><td>{m["date"]}</td><td>{LABEL[m["tier"]]}</td><td>{m["n_models"]}</td><td>${m["median_blended"]}</td><td>${m["min_blended"]} <span class="mut">({e(m["cheapest_model"] or "")})</span></td><td>{m["chained_index"]}</td></tr>' for m in s["monthly"])
    big = sorted(s["moves"], key=lambda m: (m["to"], -abs(m["change_pct"])), reverse=True)
    mv = "".join(f'<tr><td>{m["to"]}</td><td>{e(m["provider"])}</td><td><a href="https://prices.tensorust.com/models/{e(m["provider"])}/{e(m["model"])}">{e(m["model"])}</a></td><td>{m["field"]}</td><td>${m["old"]:g} &rarr; ${m["new"]:g}</td><td>{m["change_pct"]:+g}%</td></tr>' for m in big)
    cut = [x for x in s["series"] if x["tier"] == "flagship"]
    faq = [
        ("How is the LLM Price Index calculated?", "For each capability tier (flagship, mid, small) it takes every listed first-party model with both an input and an output price, blends them 3:1 (three input tokens per output token), and chains the geometric mean of price relatives of the models present in two consecutive observations (a matched-model Jevons index, base 100 at " + first + "). Medians and minimums are reported alongside."),
        ("Where does the data come from?", "Every public release of the open-source llm-prices table (each price read from the provider's own pricing page and cited by URL), plus the llm-prices Pro change log reconstructed at each month end. Row-level data is published up to the last complete month."),
        ("How are capability tiers assigned?", "By each lab's own product line (for example Anthropic Opus/Fable = flagship, Sonnet = mid, Haiku = small). The rules are a short list in scripts/tiers.py and every model's tier is in data/tiers.csv; specialist variants and embeddings are excluded."),
        ("How often is it updated?", "Monthly, as a new dataset version. Hourly prices, the full change log for the current month, webhook alerts and the cost optimizer are in llm-prices Pro."),
    ]
    ld = {"@context": "https://schema.org", "@graph": [
        {"@type": "Dataset", "name": "LLM Price Index", "description": f"Versioned history of LLM API list prices (USD per million tokens) with a monthly matched-model price index by capability tier, {first} to {last}.",
         "url": "https://prices.tensorust.com/index", "sameAs": [HF, KAGGLE, GH], "license": "https://creativecommons.org/licenses/by/4.0/", "creator": {"@type": "Organization", "name": "Tensorust LLC", "url": "https://tensorust.com"},
         "temporalCoverage": f"{first}/{last}", "version": last, "isAccessibleForFree": True, "variableMeasured": ["input price USD per 1M tokens", "output price USD per 1M tokens", "blended 3:1 price", "chained price index"],
         "distribution": [{"@type": "DataDownload", "encodingFormat": "text/csv", "contentUrl": f"{GH}/raw/main/data/{n}.csv"} for n in ("prices_long", "index", "changes", "provider_moves", "tiers")]},
        {"@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq]}]}
    css = """.viz-root{color-scheme:light;--surface-1:#fff;--text-primary:#191919;--text-secondary:#666;--grid:#e6e6e6;--s-flagship:#257de0;--s-mid:#f47230;--s-small:#00b894}
@media (prefers-color-scheme:dark){.viz-root{color-scheme:dark;--surface-1:#191919;--text-primary:#efefef;--text-secondary:#9c9c9c;--grid:#333;--s-flagship:#338ced;--s-mid:#e76624;--s-small:#00a888}}
body{margin:0;background:var(--surface-1);color:var(--text-primary);font:16px/1.55 system-ui,-apple-system,Segoe UI,sans-serif}
main{max-width:860px;margin:0 auto;padding:28px 18px 60px}h1{font-size:30px;margin:0 0 4px}h2{font-size:20px;margin:36px 0 8px}
.mut,.ax,figcaption{color:var(--text-secondary)}.ax{fill:var(--text-secondary);font-size:12px}.lab{fill:var(--text-primary);font-size:12px}
.grid{stroke:var(--grid);stroke-width:1}.s-flagship{stroke:var(--s-flagship)}.s-mid{stroke:var(--s-mid)}.s-small{stroke:var(--s-small)}
.p-flagship{fill:var(--s-flagship)}.p-mid{fill:var(--s-mid)}.p-small{fill:var(--s-small)}circle{stroke:var(--surface-1);stroke-width:2}
figure{margin:18px 0}svg{width:100%;height:auto}table{border-collapse:collapse;width:100%;font-size:14px}td,th{border-bottom:1px solid var(--grid);padding:6px 8px;text-align:left}
.cta{border:1px solid var(--grid);border-radius:8px;padding:14px 16px;margin:22px 0}a{color:var(--s-flagship)}.key span{display:inline-block;width:12px;height:3px;margin:0 6px 3px 12px;vertical-align:middle}"""
    legend = '<p class="key mut">' + "".join(f'<span style="background:var(--s-{t})"></span>{LABEL[t]}' for t in COLORS) + "</p>"
    body = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>LLM Price Index: API price per million tokens by capability tier ({last})</title>
<meta name="description" content="Monthly index of LLM API prices by capability tier (flagship, mid, small), with every provider price move since {first}. Open data on Hugging Face, Kaggle and GitHub.">
<link rel="canonical" href="https://prices.tensorust.com/index"><script type="application/ld+json">{json.dumps(ld)}</script><style>{css}</style></head>
<body class="viz-root"><main>
<p class="mut"><a href="/">llm-prices</a> / index</p>
<h1>LLM Price Index</h1>
<p class="mut">Version {last}. {s['observations']} observations from {first} to {last}. {s['models_in_last_observation']} models in the last observation. Prices in USD per million tokens.</p>
<p>The index tracks what a fixed set of models costs from one observation to the next, by capability tier, so new launches at a different price do not move it. The medians and cheapest prices beside it show what a buyer actually faces in each tier.</p>
{legend}
{chart(ser, "chained_index", "Chained matched-model price index (base 100 at " + first + ")", "")}
{chart(ser, "median_blended", "Median blended price per tier, USD per 1M tokens (3 input : 1 output, log scale)", " USD", logy=True)}
{chart(ser, "min_blended", "Cheapest listed model per tier, blended USD per 1M tokens (log scale)", " USD", logy=True)}
<h2>Month-end values</h2>
<table><thead><tr><th>As of</th><th>Tier</th><th>Models</th><th>Median</th><th>Cheapest</th><th>Index</th></tr></thead><tbody>{rows}</tbody></table>
<p class="mut">The last row of a month that is still running is the latest public observation, not a month end.</p>
<div class="cta"><strong>Need it hourly?</strong> llm-prices Pro has the live table refreshed every hour, the full change log with a cursor (this month included), per-model history, signed webhook alerts on any price move, and a cost optimizer that reads your usage export. <a href="{product}">See llm-prices Pro</a>.</div>
<h2>Provider price moves</h2>
<p class="mut">First-party list prices that changed between two consecutive observations ({len(s['moves'])} input or output price moves, newest first; specialist variants included, hosts such as OpenRouter and Bedrock left out). Also in data/provider_moves.csv.</p>
<table><thead><tr><th>Seen</th><th>Provider</th><th>Model</th><th>Price</th><th>Change</th><th>%</th></tr></thead><tbody>{mv}</tbody></table>
<h2>Data and method</h2>
<p>Download: <a href="{HF}">Hugging Face</a> &middot; <a href="{KAGGLE}">Kaggle</a> &middot; <a href="{GH}">GitHub (build script, rerun with <code>python build.py</code>)</a>. License CC BY 4.0; cite as "Tensorust LLM Price Index, version {last}".</p>
{''.join(f'<h3>{e(q)}</h3><p>{e(a)}</p>' for q, a in faq)}
<p class="mut">Index values reflect list prices only: no discounts, committed-use pricing or regional surcharges. Only real observations are plotted; dates between them are not interpolated.</p>
</main></body></html>"""
    out.write_text(body, encoding="utf-8")
