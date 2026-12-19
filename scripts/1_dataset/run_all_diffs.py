"""Run fetch_pr_diffs.py unchanged over all ok rows in resumable chunks; reuse pilot diffs; pause for the API rate limit."""
import csv, os, shutil, subprocess, sys, time
OUT='diffs_all'; os.makedirs(OUT, exist_ok=True); os.makedirs('chunks', exist_ok=True)
rows=[r for r in csv.DictReader(open('pr_sizes_1013.csv')) if r['status']=='ok']
K=['cid','repo','pr_number','original_commit_id']
def wr(p,rs):
    with open(p,'w',newline='') as f:
        w=csv.DictWriter(f,K,extrasaction='ignore'); w.writeheader(); w.writerows(rs)
wr('ok_rows.csv',rows); print(len(rows),'ok rows',flush=True)
H=['cid','base_sha','head_sha','status','n_files','files_no_patch','diff_chars','diff_lines']; M=OUT+'/meta.csv'
if not os.path.exists(M): csv.writer(open(M,'w',newline='')).writerow(H)
have={r['cid'] for r in csv.DictReader(open(M))}
want={r['cid'] for r in rows}
def absorb(src):
    with open(M,'a',newline='') as f:
        w=csv.DictWriter(f,H)
        for m in csv.DictReader(open(src+'/meta.csv')):
            # keep only clean results; failures stay missing so a rerun retries them
            if m['cid'] in want and m['cid'] not in have and int(m['diff_chars'])>0 and '_fail' not in m['status']:
                shutil.copy(f"{src}/{m['cid']}.diff",OUT); w.writerow(m); have.add(m['cid'])
absorb('diffs')
for attempt in range(2):
    todo=[r for r in rows if r['cid'] not in have]; print('pass',attempt,'to fetch',len(todo),flush=True)
    for i in range(0,len(todo),50):
        while True:
            o=subprocess.run(['gh','api','rate_limit','--jq','[.resources.core.remaining,.resources.core.reset]|@tsv'],capture_output=True,text=True).stdout.split()
            if len(o)==2 and int(o[0])>200: break
            s=max(30,int(o[1])-time.time()+5) if len(o)==2 else 30; print('rate wait',int(s),flush=True); time.sleep(s)
        c=f'chunks/p{attempt}_{i}'; wr(c+'.csv',todo[i:i+50])
        subprocess.run([sys.executable,'fetch_pr_diffs.py',c+'.csv',c],check=True); absorb(c); print(len(have),'saved',flush=True)
print('missing',sorted(want-have))
