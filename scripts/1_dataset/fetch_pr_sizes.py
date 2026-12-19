"""Run locally. PR diff size at the reviewed commit for every comment.
compare base...original_commit_id (same as the pilot). Counts changed lines (+ and -), files, directories.
Usage: SSL_CERT_FILE=$(python3 -m certifi) python3 fetch_pr_sizes.py ../../data/reacted_comments_1013.csv pr_sizes_1013.csv"""
import csv, json, os, subprocess, sys, time, urllib.request, posixpath
TOK = os.environ.get('GITHUB_TOKEN') or subprocess.run(['gh','auth','token'],capture_output=True,text=True).stdout.strip()
def get(url):
    for t in range(4):
        req = urllib.request.Request('https://api.github.com/'+url, headers={'Authorization':'Bearer '+TOK,'Accept':'application/vnd.github+json'})
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                if int(r.headers.get('X-RateLimit-Remaining',100)) < 20:
                    time.sleep(max(0,int(r.headers['X-RateLimit-Reset'])-time.time())+5)
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code in (404,422): return {'_err':e.code}
            time.sleep(10*(t+1))
        except Exception:
            time.sleep(10*(t+1))
    return {'_err':'fail'}
rows = list(csv.DictReader(open(sys.argv[1], encoding='utf-8-sig'))); out = sys.argv[2]
done = set()
if os.path.exists(out): done = {r['cid'] for r in csv.DictReader(open(out))}
f = open(out,'a',newline=''); w = csv.writer(f)
if not done: w.writerow(['cid','repo','pr_number','original_commit_id','base_sha','status','changed_lines','additions','deletions','n_files','n_dirs','files_capped'])
prc, cmpc = {}, {}
for r in rows:
    if r['cid'] in done: continue
    n = int(float(r['pr_number'])); key = (r['repo'], n)
    if key not in prc: prc[key] = get(f"repos/{r['repo']}/pulls/{n}")
    base = prc[key].get('base',{}).get('sha')
    ck = (r['repo'], base, r['original_commit_id'])
    if ck not in cmpc: cmpc[ck] = get(f"repos/{r['repo']}/compare/{base}...{r['original_commit_id']}")
    c = cmpc[ck]
    if '_err' in c or not base:
        w.writerow([r['cid'], r['repo'], n, r['original_commit_id'], base, f"err_{c.get('_err','nobase')}", '', '', '', '', '', '']); f.flush(); continue
    fl = c.get('files', [])
    a = sum(x.get('additions',0) for x in fl); d = sum(x.get('deletions',0) for x in fl)
    dirs = {posixpath.dirname(x['filename']) for x in fl}
    w.writerow([r['cid'], r['repo'], n, r['original_commit_id'], base, 'ok', a+d, a, d, len(fl), len(dirs), len(fl) >= 300]); f.flush()
print('done')
