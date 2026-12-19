"""RQ2 (cost): average API cost per call, per judge and strategy, from the recorded batch prices.
The batch APIs cost half the standard price; the standard price is about 2x these numbers.
Run from this folder: python3 rq2_cost.py"""
import os, pandas as pd
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..') + '/'
for s in ['gt218', 'rq3_442']:
    S = pd.read_csv(R + f'judge_outputs/{s}/scores.csv')
    print(s); print(S.groupby(['judge', 'strategy']).cost_usd.agg(['count', 'mean', 'sum']).round(4).to_string())
