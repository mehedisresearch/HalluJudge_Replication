"""Step 1-2: build the LLM review tool comment dataset from AIDev v5.

Input : pr_review_comments.parquet and pull_request.parquet from
        https://huggingface.co/datasets/hao-li/AIDev (tag v5)
Output: top12_llm_review_comments.parquet (one row per top-level review comment
        by the 12 LLM-based review tools, with PR info and human replies).

Usage:  python3 build_dataset.py AIDEV_DIR OUT_FILE
Note: this script was rewritten for the package from the filter rules we used.
It reproduces the comment set (110,183 comments before the empty-text filter,
110,119 after it). Reaction columns are added later by fetch_reactions.py and fetch_who.py.
"""
import sys, pandas as pd

TOOLS = ['Copilot', 'coderabbitai[bot]', 'chatgpt-codex-connector[bot]', 'gemini-code-assist[bot]',
         'cursor[bot]', 'greptile-apps[bot]', 'cubic-dev-ai[bot]', 'claude[bot]',
         'qodo-code-review[bot]', 'sourcery-ai[bot]', 'graphite-app[bot]', 'ellipsis-dev[bot]']

src, out = sys.argv[1], sys.argv[2]
rc = pd.read_parquet(f'{src}/pr_review_comments.parquet')
pr = pd.read_parquet(f'{src}/pull_request.parquet')

top = rc[(rc.user_type == 'Bot') & rc.in_reply_to_id.isna() & rc.user.isin(TOOLS)].copy()
print('top-level comments by the 12 tools:', len(top))
top = top[top.diff_hunk.fillna('').str.strip().ne('') & top.body.fillna('').str.strip().ne('')]
print('after dropping empty diff_hunk or body:', len(top))

# PR info (pull_request_url ends with /pulls/<number>; match on repo + number)
top['repo'] = top.pull_request_url.str.extract(r'repos/([^/]+/[^/]+)/pulls')[0]
top['pr_number'] = top.pull_request_url.str.extract(r'/pulls/(\d+)$')[0].astype(int)
pr['repo'] = pr.repo_url.str.extract(r'repos/([^/]+/[^/]+)$')[0]
pr = pr.rename(columns={'id': 'pr_id', 'number': 'pr_number', 'title': 'pr_title', 'body': 'pr_body',
                        'agent': 'pr_author_agent', 'state': 'pr_state', 'merged_at': 'pr_merged_at',
                        'html_url': 'pr_html_url'})
top = top.merge(pr[['repo', 'pr_number', 'pr_id', 'pr_html_url', 'pr_author_agent', 'pr_title',
                    'pr_body', 'pr_state', 'pr_merged_at']], on=['repo', 'pr_number'], how='left')

# human replies in the same thread
rep = rc[rc.in_reply_to_id.notna()].copy()
rep['root'] = rep.in_reply_to_id.astype('int64')
n_all = rep.groupby('root').size()
hum = rep[rep.user_type != 'Bot'].sort_values('created_at')
g = hum.groupby('root')
top['n_replies_all'] = top.id.map(n_all).fillna(0).astype(int)
top['n_human_replies'] = top.id.map(g.size()).fillna(0).astype(int)
first = g.first()
top['first_human_reply'] = top.id.map(first.body)
top['first_human_reply_user'] = top.id.map(first.user)
top['first_human_reply_at'] = top.id.map(first.created_at)
top['all_human_replies'] = top.id.map(g.body.apply(lambda s: '\n---\n'.join(s)))

top = top.rename(columns={'id': 'comment_id', 'user': 'bot', 'body': 'comment', 'created_at': 'comment_created_at'})
top['comment_html_url'] = top.pr_html_url + '#discussion_r' + top.comment_id.astype(str)
top['file_ext'] = top.path.str.extract(r'(\.[^./]+)$')[0].str.lower()
top.to_parquet(out, index=False)
print('wrote', out, len(top), 'rows;', (top.n_human_replies > 0).sum(), 'with a human reply')
