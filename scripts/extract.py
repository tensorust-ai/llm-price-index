"""Internal extraction step (Tensorust only): writes raw/ from
  1. every public release of prices.json in the llm-prices repository (git history), and
  2. the llm-prices Pro change log, lagged to the last complete calendar month.
Needs a local llm-prices checkout and an llm-prices Pro key in LLM_PRICES_PRO_KEY.
Everything after raw/ (build.py) is public and reproducible from the files in this repository.
"""
import json, os, subprocess, sys, urllib.request, datetime as dt
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = Path(sys.argv[1] if len(sys.argv) > 1 else os.path.expanduser("~/llm-prices"))
API = "https://prices.tensorust.com"
KEEP = ["provider", "model", "name", "status", "input", "output", "cache_read", "batch_input", "batch_output", "source_url", "checked"]

def slim(rows):
    return [{k: r.get(k) for k in KEEP} for r in rows]

def get(path):
    req = urllib.request.Request(API + path, headers={"Authorization": "Bearer " + os.environ["LLM_PRICES_PRO_KEY"]})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)

def main():
    out = ROOT / "raw"
    (out / "snapshots").mkdir(parents=True, exist_ok=True)
    # 1. public releases
    log = subprocess.run(["git", "-C", str(REPO), "log", "--format=%H %cI", "--", "prices.json"], capture_output=True, text=True, check=True).stdout.split("\n")
    for line in filter(None, log):
        sha, when = line.split()
        d = json.loads(subprocess.run(["git", "-C", str(REPO), "show", f"{sha}:prices.json"], capture_output=True, text=True, encoding="utf-8", check=True).stdout)
        snap = {"source": "llm-prices public release", "commit": sha, "committed_at": when, "generated": d.get("generated"), "unit": d.get("unit"), "models": slim(d["models"])}
        (out / "snapshots" / f"{d.get('generated')}_{sha[:7]}.json").write_text(json.dumps(snap, indent=1), encoding="utf-8")
    # 2. Pro change log, cut at the first day of the current month (UTC)
    today = dt.datetime.now(dt.timezone.utc)
    cut = today.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    events, cursor = [], 0
    while True:
        page = get(f"/v1/changes?cursor={cursor}&limit=1000")
        events += page["events"]
        if not page.get("has_more") or page["next_cursor"] == cursor:
            break
        cursor = page["next_cursor"]
    latest = get("/v1/prices")
    rows = {(r["provider"], r["model"]): dict(r) for r in latest["models"]}
    # Undo every event at or after the cut, newest first, to get the table as it stood at the cut.
    for e in sorted((e for e in events if e["at"] >= cut.isoformat().replace("+00:00", "Z")), key=lambda e: -e["seq"]):
        k = (e["provider"], e["model"])
        if e["kind"] == "added":
            rows.pop(k, None)
        elif e["kind"] == "removed":
            rows[k] = {"provider": e["provider"], "model": e["model"], **(e.get("old") or {})}
        elif k in rows:
            rows[k][e["field"]] = e.get("old")
    month_end = (cut - dt.timedelta(days=1)).date().isoformat()
    (out / "pro").mkdir(exist_ok=True)
    (out / "pro" / f"month_end_{month_end}.json").write_text(json.dumps({"source": "llm-prices Pro change log, reconstructed at month end", "as_of": cut.isoformat(), "unit": "USD per 1M tokens", "models": slim(sorted(rows.values(), key=lambda r: (r["provider"], r["model"])))}, indent=1), encoding="utf-8")
    kept = [e for e in events if e["at"] < cut.isoformat().replace("+00:00", "Z")]
    with open(out / "pro" / f"changes_to_{month_end}.jsonl", "w", encoding="utf-8") as f:
        for e in kept:
            f.write(json.dumps(e) + "\n")
    print(f"{len(log)-1} public releases, {len(kept)} of {len(events)} change events up to {month_end}")

if __name__ == "__main__":
    main()
