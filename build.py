"""Builds the LLM Price Index from raw/ (public, reproducible: `python build.py`, standard library only).
Outputs data/*.csv, data/index.json, docs/price-index.html (served at prices.tensorust.com/index) and README.md."""
import csv, glob, json, math, statistics, sys
from collections import defaultdict
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent / "scripts"))
import tiers as T

ROOT = Path(__file__).parent
DATA = ROOT / "data"; DATA.mkdir(exist_ok=True)
TIERS = ["flagship", "mid", "small"]
PRODUCT = "https://prices.tensorust.com/?channel=llm-price-index"

def blended(r):
    i, o = r.get("input"), r.get("output")
    if isinstance(i, (int, float)) and isinstance(o, (int, float)) and i > 0 and o > 0:
        return (3 * i + o) / 4
    return None

def observations():
    """date -> rows; the last release of a day wins; the month-end reconstruction is its own date."""
    obs = {}
    snaps = []
    for f in glob.glob(str(ROOT / "raw" / "snapshots" / "*.json")):
        d = json.load(open(f, encoding="utf-8"))
        snaps.append((d["generated"], d["committed_at"], "release " + d["commit"][:7], d["models"]))
    for f in glob.glob(str(ROOT / "raw" / "pro" / "month_end_*.json")):
        d = json.load(open(f, encoding="utf-8"))
        date = Path(f).stem.replace("month_end_", "")
        snaps.append((date, d["as_of"], "Pro change log, month end", d["models"]))
    for date, when, src, rows in sorted(snaps, key=lambda s: (s[0], s[1])):
        obs[date] = (src, rows)
    return dict(sorted(obs.items()))

def main():
    T.main()
    tier = {(r["provider"], r["model"]): r["tier"] for r in csv.DictReader(open(DATA / "tiers.csv", encoding="utf-8"))}
    obs = observations()
    dates = list(obs)
    # Long table.
    with open(DATA / "prices_long.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["date", "source", "provider", "model", "status", "tier", "input_usd_per_mtok", "output_usd_per_mtok", "cache_read_usd_per_mtok", "batch_input_usd_per_mtok", "batch_output_usd_per_mtok", "blended_3to1_usd_per_mtok", "source_url"])
        for d, (src, rows) in obs.items():
            for r in sorted(rows, key=lambda r: (r["provider"], r["model"])):
                b = blended(r)
                w.writerow([d, src, r["provider"], r["model"], r.get("status") or "", tier.get((r["provider"], r["model"]), "host" if r["provider"] not in T.FIRST_PARTY else ""), r.get("input"), r.get("output"), r.get("cache_read"), r.get("batch_input"), r.get("batch_output"), round(b, 6) if b else "", r.get("source_url") or ""])
    # Change log (lagged).
    nchanges = 0
    with open(DATA / "changes.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["seq", "at", "provider", "model", "kind", "field", "old", "new", "change_pct"], lineterminator="\n")
        for p in sorted(glob.glob(str(ROOT / "raw" / "pro" / "changes_to_*.jsonl")))[-1:]:  # each file holds the whole log to its date
            for line in open(p, encoding="utf-8"):
                e = json.loads(line); nchanges += 1
                j = lambda v: "" if v is None else (json.dumps(v) if isinstance(v, (dict, list)) else v)
                w.writerow([e["seq"], e["at"], e["provider"], e["model"], e["kind"], e.get("field") or "", j(e.get("old")), j(e.get("new")), j(e.get("change_pct"))])
    # Index.
    def listed(rows, t):
        out = {}
        for r in rows:
            if tier.get((r["provider"], r["model"])) == t and (r.get("status") or "listed") == "listed":
                b = blended(r)
                if b: out[(r["provider"], r["model"])] = (b, r)
        return out
    series = []
    level = {t: 100.0 for t in TIERS}
    prev = {t: None for t in TIERS}
    for d in dates:
        src, rows = obs[d]
        for t in TIERS:
            cur = listed(rows, t)
            matched = []
            if prev[t] is not None:
                matched = [math.log(cur[k][0] / prev[t][k][0]) for k in cur if k in prev[t]]
                if matched:
                    level[t] *= math.exp(sum(matched) / len(matched))
            vals = sorted(v[0] for v in cur.values())
            cheapest = min(cur.items(), key=lambda kv: kv[1][0]) if cur else None
            series.append({"date": d, "source": src, "tier": t, "n_models": len(cur), "n_matched": len(matched),
                           "median_blended": round(statistics.median(vals), 4) if vals else None,
                           "min_blended": round(vals[0], 4) if vals else None,
                           "cheapest_model": "/".join(cheapest[0]) if cheapest else None,
                           "chained_index": round(level[t], 2)})
            prev[t] = cur
    with open(DATA / "index.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(series[0]), lineterminator="\n"); w.writeheader(); w.writerows(series)
    # Provider moves: first-party list price changes between consecutive observations.
    moves = []
    for a, b in zip(dates, dates[1:]):
        A = {(r["provider"], r["model"]): r for r in obs[a][1]}
        for r in obs[b][1]:
            k = (r["provider"], r["model"])
            if r["provider"] not in T.FIRST_PARTY or k not in A: continue
            for fld in ("input", "output"):
                o, n = A[k].get(fld), r.get(fld)
                if isinstance(o, (int, float)) and isinstance(n, (int, float)) and o != n and o > 0:
                    moves.append({"from": a, "to": b, "provider": k[0], "model": k[1], "tier": tier.get(k, ""), "field": fld, "old": o, "new": n, "change_pct": round((n - o) / o * 100, 1)})
    with open(DATA / "provider_moves.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["from", "to", "provider", "model", "tier", "field", "old", "new", "change_pct"], lineterminator="\n"); w.writeheader(); w.writerows(moves)
    # Monthly table: last observation of each month.
    monthly = {}
    for s in series: monthly[(s["date"][:7], s["tier"])] = s
    summary = {"title": "LLM Price Index", "version": dates[-1], "observations": len(dates), "dates": dates,
               "change_events_published": nchanges, "series": series, "monthly": list(monthly.values()), "moves": moves,
               "models_in_last_observation": len(obs[dates[-1]][1])}
    json.dump(summary, open(DATA / "index.json", "w", encoding="utf-8"), indent=1)
    import render
    render.page(summary, ROOT / "docs" / "price-index.html", PRODUCT)
    import card
    card.main()
    print(f"{len(dates)} observations {dates[0]}..{dates[-1]}, {nchanges} change events, {len(moves)} provider moves")
    for t in TIERS:
        s = [x for x in series if x["tier"] == t]
        print(t, s[0]["median_blended"], "->", s[-1]["median_blended"], "index", s[-1]["chained_index"], "n", s[-1]["n_models"])

if __name__ == "__main__":
    main()
