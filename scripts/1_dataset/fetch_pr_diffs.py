"""Run locally. For each sampled comment, save the WHOLE PR diff (all files, all hunks)
at the commit the bot reviewed: compare base...original_commit_id, raw .diff format.
Usage: SSL_CERT_FILE=$(python3 -m certifi) python3 fetch_pr_diffs.py ids.csv out_dir  (run_all_diffs.py runs it over all rows)"""
import csv, json, os, subprocess, sys, time, urllib.request
TOK = os.environ.get('GITHUB_TOKEN') or subprocess.run(['gh','auth','token'],capture_output=True,text=True).stdout.strip()
def get(url, accept='application/vnd.github+json'):
    for t in range(4):
        req = urllib.request.Request('https://api.github.com/'+url, headers={'Authorization':'Bearer '+TOK,'Accept':accept})
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                b = r.read()
                return b.decode('utf-8','replace') if 'diff' in accept else json.loads(b)
        except urllib.error.HTTPError as e:
            if e.code in (404,406,422): return {'_err': e.code}
            time.sleep(10*(t+1))
        except Exception:
            time.sleep(10*(t+1))
    return {'_err':'fail'}
rows = list(csv.DictReader(open(sys.argv[1]))); out = sys.argv[2]; os.makedirs(out, exist_ok=True)
meta = open(os.path.join(out,'meta.csv'),'w',newline=''); w = csv.writer(meta)
w.writerow(['cid','base_sha','head_sha','status','n_files','files_no_patch','diff_chars','diff_lines'])
for r in rows:
    pr = get(f"repos/{r['repo']}/pulls/{int(float(r['pr_number']))}")
    base = pr.get('base',{}).get('sha') if isinstance(pr,dict) else None
    cmp = get(f"repos/{r['repo']}/compare/{base}...{r['original_commit_id']}")
    files = cmp.get('files',[]) if isinstance(cmp,dict) else []
    nopatch = [f['filename'] for f in files if 'patch' not in f]
    d = get(f"repos/{r['repo']}/compare/{base}...{r['original_commit_id']}", 'application/vnd.github.diff')
    if isinstance(d, dict):  # raw diff refused (too big): rebuild from JSON patches
        st = f"raw_diff_{d['_err']}_rebuilt_from_json"
        d = ''.join(f"diff --git a/{f['filename']} b/{f['filename']}\n--- a/{f['filename']}\n+++ b/{f['filename']}\n{f.get('patch','[NO PATCH FROM GITHUB]')}\n" for f in files)
    else: st = 'ok'
    if len(files) >= 300: st += '_files_capped_300'
    open(os.path.join(out, r['cid']+'.diff'),'w').write(d)
    w.writerow([r['cid'], base, r['original_commit_id'], st, len(files), ';'.join(nopatch), len(d), d.count('\n')]); meta.flush()
print('done')
