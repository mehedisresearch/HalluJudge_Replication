"""RQ1 (detection) and the labels-vs-reactions numbers on the 218 ground-truth comments.
U (cannot verify) counts as hallucinated, as in HalluJudge Sec 3.2. final_label already applies this.
Run from this folder: python3 rq1_rq3_gt218.py   (writes ../../results/rq1_gt218.csv)"""
import os, math, pandas as pd
from scipy.stats import fisher_exact
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..') + '/'
L = pd.read_csv(R + 'labels/gt218_labels.csv')
b = {'0': 0, '1': 1, 'U': 1}
print('annotator 1 vs 2, binary agreement:', L.annotators_agree.sum(), 'of', len(L))
a1 = L.annotator_1.astype(str).map(b); a2 = L.annotator_2.astype(str).map(b)
po = (a1 == a2).mean(); pe = a1.mean() * a2.mean() + (1 - a1.mean()) * (1 - a2.mean())
print('Cohen kappa (binary):', round((po - pe) / (1 - pe), 2))
lab = L.set_index('cid').final_label
f = pd.read_csv(R + 'data/reacted_comments_1013.csv').set_index('cid')
up = (f.human_reaction_label == 'positive').astype(int).reindex(lab.index)
n = len(lab); h = lab.sum(); P = h / n
print('n', n, 'hallucinated', h, round(P, 3), 'flag-all F1', round(2 * P / (1 + P), 2))
S = pd.read_csv(R + 'judge_outputs/gt218/scores.csv').dropna(subset=['score'])
S = S.set_index(['judge', 'strategy', 'cid']).score
def mcc(tp, fp, fn, tn):
    d = math.sqrt((tp + fp) * (tp + fn) * (tn + fp) * (tn + fn)); return (tp * tn - fp * fn) / d if d else 0
rows = []
for J, name in [('gpt-5.1', 'GPT-5.1'), ('gemini-3.1-pro', 'Gemini 3.1 Pro')]:
    for st in ['direct', 'fewshot', 'multistep', 'tot']:
        for cut in [1, 2, 3, 4]:
            tp = fp = fn = tn = miss = 0
            for c, y in lab.items():
                if (J, st, c) not in S.index: miss += 1; continue
                p = int(S[(J, st, c)] >= cut)
                tp += p & y; fp += p & (1 - y); fn += (1 - p) & y; tn += (1 - p) & (1 - y)
            Pr = tp / (tp + fp) if tp + fp else 0; Rc = tp / (tp + fn); F = 2 * Pr * Rc / (Pr + Rc) if Pr + Rc else 0
            rows.append(dict(judge=name, strategy=st, cutoff=cut, n=tp + fp + fn + tn, missing=miss, TP=tp, FP=fp, FN=fn, TN=tn,
                             P=round(Pr, 2), R=round(Rc, 2), F1=round(F, 2), MCC=round(mcc(tp, fp, fn, tn), 2)))
r = pd.DataFrame(rows); r.to_csv(R + 'results/rq1_gt218.csv', index=False); print(r.to_string())
# labels vs reactions
a = int(lab[up == 0].sum()); n1 = int((up == 0).sum()); c = int(lab[up == 1].sum()); n2 = int((up == 1).sum())
g = 1 - lab; po = (g == up).mean(); pe = g.mean() * up.mean() + (1 - g.mean()) * (1 - up.mean())
print(f'thumbs down hallucinated {a}/{n1}  thumbs up hallucinated {c}/{n2}  Fisher p {fisher_exact([[a, n1 - a], [c, n2 - c]])[1]:.3f}  kappa {(po - pe) / (1 - pe):.3f}')
