import csv, os, sys, time, re
import pandas as pd, requests
tok = os.environ["GITHUB_TOKEN"]
S = requests.Session()
S.headers.update({"Authorization": f"Bearer {tok}", "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"})
r = pd.read_csv("reactions_full.csv"); r = r[(r.status=="ok") & (r.total>0)].copy()
r["id"] = r["id"].astype("int64")
out = "reactions_who.csv"
done = set()
if os.path.exists(out):
    done = set(pd.read_csv(out, usecols=["comment_id"]).comment_id)
f = open(out, "a", newline=""); w = csv.writer(f)
if not done: w.writerow(["comment_id","content","reactor_login","reactor_type","created_at"])
def get(url):
    while True:
        x = S.get(url, timeout=60)
        if x.status_code in (403,429) and x.headers.get("X-RateLimit-Remaining")=="0":
            time.sleep(max(int(x.headers.get("X-RateLimit-Reset", time.time()+60))-time.time()+5, 5)); continue
        if x.status_code >= 500: time.sleep(10); continue
        return x
errs = 0
for i, (cid, pr) in enumerate(zip(r.id, r.pull_request_url)):
    if cid in done: continue
    repo = re.match(r"https://api.github.com/repos/([^/]+/[^/]+)/pulls/", pr).group(1)
    url = f"https://api.github.com/repos/{repo}/pulls/comments/{cid}/reactions?per_page=100"
    while url:
        x = get(url)
        if x.status_code != 200:
            w.writerow([cid, f"ERROR_http_{x.status_code}", "", "", ""]); errs += 1; break
        for a in x.json():
            u = a.get("user") or {}
            w.writerow([cid, a["content"], u.get("login",""), u.get("type",""), a.get("created_at","")])
        url = x.links.get("next", {}).get("url")
    f.flush()
    if i % 200 == 0: print(f"{i}/{len(r)}", flush=True)
f.close(); print("done, errors:", errs)
