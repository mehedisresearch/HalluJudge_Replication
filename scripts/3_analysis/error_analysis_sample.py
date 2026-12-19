"""Failure analysis: 8 verdicts per GT218 comment (2 judges x 4 strategies, score >= 1 = hallucinated),
then a 50-comment sample stratified by each tool's share (seed 42). 4-4 votes = split.
Run from this folder: python3 error_analysis_sample.py  (writes per_comment_votes_check.csv and sample50_check.csv
in ../../results/error_analysis/ so the shipped files are not overwritten).
The categories in coding.csv were assigned by an LLM (Claude Opus 5.5), with no human check."""
import os, numpy as np, pandas as pd
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..') + '/'
O = R + 'results/error_analysis/'
L = pd.read_csv(R + 'labels/gt218_labels.csv').set_index('cid').final_label
bot = pd.read_csv(R + 'data/reacted_comments_1013.csv').set_index('cid').bot
S = pd.read_csv(R + 'judge_outputs/gt218/scores.csv').dropna(subset=['score'])
S['flag'] = (S.score >= 1).astype(int)
rows = []
for c, y in L.items():
    x = S[S.cid == c]; g = x[x.judge == 'gpt-5.1']; m = x[x.judge == 'gemini-3.1-pro']
    flag = int(x.flag.sum()); n = len(x); correct = int((x.flag == y).sum())
    rows.append(dict(cid=c, y=y, bot=bot[c], gpt_n=len(g), gpt_flag=int(g.flag.sum()), gem_n=len(m), gem_flag=int(m.flag.sum()),
                     n=n, flag=flag, correct=correct, acc=round(correct / n, 3)))
r = pd.DataFrame(rows); r.to_csv(O + 'per_comment_votes_check.csv', index=False)
def outcome(x):
    if x.flag == 4: return 'split'
    fl = x.flag >= 5
    if x.y == 1: return 'detected' if fl else 'missed'
    return 'false_alarm' if fl else 'correct_accept'
r['outcome'] = r.apply(outcome, axis=1)
N = 50; share = r.bot.value_counts() / len(r) * N
q = np.floor(share).astype(int); rem = (share - q).sort_values(ascending=False)
for b in rem.index[:N - q.sum()]: q[b] += 1
s = pd.concat([r[r.bot == b].sample(k, random_state=42) for b, k in q.items() if k > 0])
s.to_csv(O + 'sample50_check.csv', index=False)
print(q.to_string()); print(r.outcome.value_counts().to_string())
print('same sample as shipped:', sorted(s.cid) == sorted(pd.read_csv(O + 'sample50.csv').cid))
