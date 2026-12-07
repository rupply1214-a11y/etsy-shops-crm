"""Live Etsy research for Claude: titles, tags, favourites and views of the best listings.

Run by the 'Etsy research' GitHub workflow. Input: search phrases and/or listing links, one per line.
The Etsy key comes from repo secrets ETSY_KEYSTRING and ETSY_SHARED_SECRET (never printed).
Output: one JSON block in the run log between ===RESEARCH=== markers.
"""
import json, os, re, sys, time
from collections import Counter
import requests

KEY = os.environ.get("ETSY_KEYSTRING", "").strip()
SECRET = os.environ.get("ETSY_SHARED_SECRET", "").strip()
H = {"x-api-key": f"{KEY}:{SECRET}", "Accept": "application/json"}
BASE = "https://openapi.etsy.com/v3/application"


def row(l):
    pr = l.get("price") or {}
    try:
        price = round(pr.get("amount", 0) / (pr.get("divisor") or 100), 2)
    except Exception:
        price = None
    return dict(id=l.get("listing_id"), title=l.get("title"), tags=l.get("tags") or [], favs=l.get("num_favorers"),
                views=l.get("views"), price=price, shop_id=l.get("shop_id"), created=l.get("original_creation_timestamp"))


def main():
    lines = [x.strip() for x in os.environ.get("INPUT", "").replace("\\n", "\n").splitlines() if x.strip()]
    if not KEY or not SECRET:
        sys.exit("Missing ETSY_KEYSTRING / ETSY_SHARED_SECRET repo secrets.")
    out = {"queries": {}, "links": []}
    for ln in lines[:12]:
        m = re.search(r"listing/(\d+)", ln) or re.fullmatch(r"(\d{6,})", ln)
        if m:
            r = requests.get(f"{BASE}/listings/{m.group(1)}", headers=H, timeout=30)
            out["links"].append(row(r.json()) if r.ok else {"id": m.group(1), "error": r.status_code})
        else:
            r = requests.get(f"{BASE}/listings/active", headers=H, timeout=30, params=dict(keywords=ln, limit=40, sort_on="score"))
            if not r.ok:
                out["queries"][ln] = {"error": r.status_code, "body": r.text[:200]}
                continue
            res = [row(x) for x in r.json().get("results", [])]
            tc = Counter(t.lower() for x in res for t in x["tags"])
            out["queries"][ln] = {"results": res, "top_tags": tc.most_common(50)}
        time.sleep(0.3)
    # one short line per query: GitHub drops very long log lines
    print("===RESEARCH===")
    for q, v in out["queries"].items():
        if "results" in v:
            v = dict(results=sorted(v["results"], key=lambda x: -(x["favs"] or 0))[:12], top_tags=v["top_tags"][:40])
        print(json.dumps({"q": q, **v}, ensure_ascii=False))
    for l in out["links"]:
        print(json.dumps({"link": l}, ensure_ascii=False))
    print("===END===")


if __name__ == "__main__":
    main()
