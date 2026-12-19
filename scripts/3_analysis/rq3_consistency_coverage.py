"""RQ3 consistency and coverage (HalluJudge definitions) for both reaction classes, on the 218 set and the 442 set.
Thumbs up (original): consistency = |H' & P| / |H'|, coverage = |H' & P| / |P|  (H' = judge says not hallucinated).
Thumbs down (mirror):  consistency = |H & N| / |H|,  coverage = |H & N| / |N|    (H = judge says hallucinated).
A score of 1 or more = hallucinated. The comment with both reactions (mixed) is left out.
Run from this folder: python3 rq3_consistency_coverage.py   (writes ../../results/rq3_both_classes.csv)"""
import os, pandas as pd
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..') + '/'
f = pd.read_csv(R + 'data/reacted_comments_1013.csv').set_index('cid').human_reaction_label
rows = []
for setn, folder in [('218', 'gt218'), ('442', 'rq3_442')]:
    S = pd.read_csv(R + f'judge_outputs/{folder}/scores.csv').dropna(subset=['score'])
    for J, name in [('gpt-5.1', 'GPT-5.1'), ('gemini-3.1-pro', 'Gemini 3.1 Pro')]:
        for st in ['direct', 'fewshot', 'multistep', 'tot']:
            x = S[(S.judge == J) & (S.strategy == st)].set_index('cid').score
            cs = [c for c in x.index if f.get(c) in ('positive', 'negative')]
            H = [c for c in cs if x[c] >= 1]; Hp = [c for c in cs if x[c] < 1]
            P = [c for c in cs if f[c] == 'positive']; N = [c for c in cs if f[c] == 'negative']
            hp_p = sum(f[c] == 'positive' for c in Hp); h_n = sum(f[c] == 'negative' for c in H)
            rows.append(dict(set=setn, judge=name, strategy=st, n=len(cs), up_rate=round(len(P) / len(cs), 3), down_rate=round(len(N) / len(cs), 3),
                             cons_up=round(hp_p / len(Hp), 3) if Hp else None, cov_up=round(hp_p / len(P), 3),
                             cons_down=round(h_n / len(H), 3) if H else None, cov_down=round(h_n / len(N), 3)))
r = pd.DataFrame(rows); r.to_csv(R + 'results/rq3_both_classes.csv', index=False); print(r.to_string())
