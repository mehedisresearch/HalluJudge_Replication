"""Run locally (needs GitHub token in GITHUB_TOKEN or gh auth token).
For each of the 1,013 comments: get the comment (line, start_line, side),
get the PR base, compare base...original_commit_id, and cut out the FULL hunk
that holds the commented line. Writes full_hunks_1013.csv.
Usage: python3 fetch_full_hunks.py ../../data/reacted_comments_1013.csv full_hunks_1013.csv"""
import csv, os, re, subprocess, sys, time, json, urllib.request
import pandas as pd

TOK = os.environ.get('GITHUB_TOKEN') or subprocess.run(['gh', 'auth', 'token'], capture_output=True, text=True).stdout.strip()
def get(url):
    for t in range(4):
        req = urllib.request.Request('https://api.github.com/' + url, headers={
            'Authorization': 'Bearer ' + TOK, 'Accept': 'application/vnd.github+json'})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                if int(r.headers.get('X-RateLimit-Remaining', 100)) < 20:
                    time.sleep(max(0, int(r.headers['X-RateLimit-Reset']) - time.time()) + 5)
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code in (404, 422): return {'_err': e.code}
            time.sleep(10 * (t + 1))
        except Exception:
            time.sleep(10 * (t + 1))
    return {'_err': 'fail'}

def hunk_for(patch, line, side):
    hunks = re.split(r'(?m)^(?=@@ )', patch or '')
    for h in hunks:
        m = re.match(r'@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@', h)
        if not m: continue
        o, ol, n, nl = int(m[1]), int(m[2] or 1), int(m[3]), int(m[4] or 1)
        if side == 'LEFT' and o <= line < o + ol: return h.rstrip('\n')
        if side != 'LEFT' and n <= line < n + nl: return h.rstrip('\n')
    return None

d = pd.read_csv(sys.argv[1])
out = sys.argv[2]
done = set(pd.read_csv(out).cid) if os.path.exists(out) else set()
pr_cache, cmp_cache = {}, {}
f = open(out, 'a', newline=''); w = csv.writer(f)
if not done: w.writerow(['cid', 'comment_id', 'status', 'line', 'start_line', 'original_line', 'original_start_line', 'side', 'subject_type', 'full_hunk'])
for _, r in d.iterrows():
    if r.cid in done: continue
    c = get(f'repos/{r.repo}/pulls/comments/{r.comment_id}')
    if '_err' in c: w.writerow([r.cid, r.comment_id, f'comment_{c["_err"]}'] + [''] * 7); continue
    ol, side = c.get('original_line'), c.get('original_side') or c.get('side')
    key = (r.repo, int(r.pr_number))
    if key not in pr_cache: pr_cache[key] = get(f'repos/{r.repo}/pulls/{int(r.pr_number)}')
    base = pr_cache[key].get('base', {}).get('sha')
    ck = (r.repo, base, r.original_commit_id)
    if ck not in cmp_cache:
        cm = get(f'repos/{r.repo}/compare/{base}...{r.original_commit_id}')
        cmp_cache[ck] = {x['filename']: x.get('patch') for x in cm.get('files', [])}
    patch = cmp_cache[ck].get(r.path)
    h = hunk_for(patch, ol, side) if (patch and ol) else None
    st = 'ok' if h else ('no_patch' if not patch else 'no_hunk')
    w.writerow([r.cid, r.comment_id, st, c.get('line'), c.get('start_line'), ol, c.get('original_start_line'), side, c.get('subject_type'), h or ''])
    f.flush()
print('done')
