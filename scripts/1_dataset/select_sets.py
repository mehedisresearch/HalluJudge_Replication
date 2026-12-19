"""Steps 4 and 6: pick the reacted set, the ground-truth set (GT218) and the RQ3 set (442).
Run from this folder: python3 select_sets.py
Reads ../../data/llm_review_comments_110k.parquet, ../../data/pr_sizes_1013.csv and ../../data/pr_diffs/meta.csv.
Prints the counts and checks them against the id lists shipped in ../../data/."""
import os, pandas as pd
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'data') + '/'

# Step 4: comments with a human thumbs up or thumbs down (cid = row order, A0000 ...)
d = pd.read_parquet(D + 'llm_review_comments_110k.parquet')
r = d[d.human_reaction_label.isin(['positive', 'negative', 'mixed'])].reset_index(drop=True)
r.insert(0, 'cid', [f'A{i:04d}' for i in range(len(r))])
print('reacted comments:', len(r), r.human_reaction_label.value_counts().to_dict())

# Step 5 gave pr_sizes_1013.csv (fetch_pr_sizes.py): status ok = reviewed commit still on GitHub
s = pd.read_csv(D + 'pr_sizes_1013.csv')
ok = s[s.status == 'ok']
print('usable (reviewed commit still on GitHub):', len(ok))

# Step 6: PRs within mean + 2 SD of the original study (<= 104 changed lines, <= 10 files, <= 7 directories)
gt = ok[(ok.changed_lines <= 104) & (ok.n_files <= 10) & (ok.n_dirs <= 7)]
print('GT218:', len(gt))

# RQ3 extra set: the other usable comments whose whole PR diff is under 50,000 characters
m = pd.read_csv(D + 'pr_diffs/meta.csv').set_index('cid')
rest = ok[~ok.cid.isin(gt.cid)]
r3 = rest[rest.cid.map(m.diff_chars) < 50000]
print('left out:', len(rest), ' RQ3 set:', len(r3))

assert set(gt.cid) == set(pd.read_csv(D + 'gt218_ids.csv').cid)
assert set(r3.cid) == set(pd.read_csv(D + 'rq3_442_ids.csv').cid)
assert list(r.comment_id) == list(pd.read_csv(D + 'reacted_comments_1013.csv').comment_id)
print('all checks passed')
