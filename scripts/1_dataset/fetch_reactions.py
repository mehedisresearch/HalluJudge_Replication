"""Fetch GitHub reactions (thumbs up/down etc.) for AIDev bot review comments.

Usage:
  pip install pandas pyarrow requests
  export GITHUB_TOKEN=<your personal token, public read is enough>
  python fetch_reactions.py llm_review_comments.parquet --sample 1000   # quick check
  python fetch_reactions.py llm_review_comments.parquet                 # full run (resumable)

Output: reactions.csv (one row per review comment id). Safe to stop and restart.
"""
import argparse, csv, os, sys, time
import pandas as pd
import requests

ap = argparse.ArgumentParser()
ap.add_argument("comments")
ap.add_argument("--sample", type=int, default=0, help="number of comments to sample (0 = all)")
ap.add_argument("--out", default="reactions.csv")
a = ap.parse_args()

tok = os.environ.get("GITHUB_TOKEN")
if not tok:
    sys.exit("Set GITHUB_TOKEN first.")
S = requests.Session()
S.headers.update({"Authorization": f"Bearer {tok}", "Accept": "application/vnd.github+json",
                  "X-GitHub-Api-Version": "2022-11-28"})

df = pd.read_parquet(a.comments).rename(columns={"comment_id": "id", "bot": "user"})[["id", "user", "pull_request_url"]]
if a.sample:
    df = df.sample(n=min(a.sample, len(df)), random_state=42)
want = set(df["id"].astype("int64"))
prs = df["pull_request_url"].drop_duplicates().tolist()

done_prs = set()
if os.path.exists(a.out):
    done_prs = set(pd.read_csv(a.out, usecols=["pull_request_url"])["pull_request_url"])
f = open(a.out, "a", newline="")
w = csv.writer(f)
if not done_prs:
    w.writerow(["id", "pull_request_url", "status", "+1", "-1", "laugh", "hooray",
                "confused", "heart", "rocket", "eyes", "total"])

def get(url):
    while True:
        r = S.get(url, timeout=60)
        if r.status_code in (403, 429) and r.headers.get("X-RateLimit-Remaining") == "0":
            wait = int(r.headers.get("X-RateLimit-Reset", time.time() + 60)) - time.time() + 5
            print(f"rate limit, sleeping {int(wait)}s"); time.sleep(max(wait, 5)); continue
        if r.status_code >= 500:
            time.sleep(10); continue
        return r

for i, pr in enumerate(prs):
    if pr in done_prs:
        continue
    url, found = pr + "/comments?per_page=100", set()
    status = "ok"
    while url:
        r = get(url)
        if r.status_code != 200:
            status = f"http_{r.status_code}"; break
        for c in r.json():
            if c["id"] in want:
                rx = c.get("reactions", {})
                w.writerow([c["id"], pr, "ok"] + [rx.get(k, 0) for k in
                           ["+1", "-1", "laugh", "hooray", "confused", "heart", "rocket", "eyes", "total_count"]])
                found.add(c["id"])
        url = r.links.get("next", {}).get("url")
    if status != "ok" or not found:
        w.writerow(["", pr, status if status != "ok" else "not_found"] + [""] * 9)
    f.flush()
    if i % 100 == 0:
        print(f"{i}/{len(prs)} PRs")
f.close()
print("done ->", a.out)
