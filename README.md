# Replication package: "Can We Trust a Thumbs Up? A Replication of HalluJudge in the Wild"

This package holds the data, labels, prompts, judge outputs and scripts for our ICPC 2027 RENE paper.
We replicate HalluJudge (Tantithamthavorn et al., FSE 2026 Companion) on public review comments
written by LLM-based review tools on GitHub. The comments come from the AIDev dataset (v5).

Due do the size of dataset we upload the full replication package in Zenodo : https://zenodo.org/records/25411694?token=eyJhbGciOiJIUzUxMiJ9.eyJpZCI6ImJiYmZlOTAyLTc4NjEtNGUxMC1iMDJhLTM2NTM2ZGIzYzRkYiIsImRhdGEiOnt9LCJyYW5kb20iOiI3ZGVjNmFlOGE5ODhiOGQ2YmRlOTQxYThjNGMyZjBlZCJ9.3pZZhtq2EQt3FAiXsYqEqnX0dql5aquEZG9agJsfgZfJ-_e2lvOWz2h0DMsuOgTCbkrV3jGlGomOnwXSkAN4Qg

## What is in the package

```
data/
  llm_review_comments_110k.parquet   110,119 top-level review comments by 12 LLM-based review tools, with PR info,
                                     human replies and GitHub reaction counts (Steps 1 to 3)
  reactions_who.csv                  one row per reaction: comment id, reaction, who reacted, account type, date
  reacted_comments_1013.csv          the 1,013 comments with a human thumbs up or thumbs down (Step 4)
  pr_sizes_1013.csv                  size of each whole PR diff at the reviewed commit (931 ok, 82 commit gone)
  pr_diffs/<cid>.diff                whole PR diff at the reviewed commit, for the 931 usable comments (+ meta.csv)
  gt218_ids.csv                      the 218 comments of the ground-truth set (Step 6)
  rq3_442_ids.csv                    the 442 extra comments used only for RQ3
labels/
  gt218_labels.csv                   labels for the 218 ground-truth comments (see "Labels" below)
  annotator_inputs/g01..g11.txt      the exact batch files the annotators read (comment, location, whole PR diff)
prompts/
  annotation_guide.txt               labeling guide (HalluJudge Sec 3.2 and 4.2.1, plus our addendum for the whole PR diff)
  annotator_task_prompt.txt          task prompt given to annotator 1 and annotator 2
  annotator_3_prompts.jsonl          full prompt given to annotator 3 for each of the 15 disagreements
  judge/                             judge prompts: base.txt + strategy_<name>.txt + output_format.txt = system prompt;
                                     user_message_template.txt = user message
judge_outputs/
  gt218/   gpt-5.1_raw.jsonl, gemini-3.1-pro_raw.jsonl, scores.csv   (218 comments x 4 strategies)
  rq3_442/ gpt-5.1_raw.jsonl, gemini-3.1-pro_raw.jsonl, scores.csv   (442 comments x 4 strategies)
results/
  rq1_gt218.csv                      RQ1: precision, recall, F1, MCC for every judge, strategy and score cutoff
  rq3_both_classes.csv               RQ3: consistency and coverage for thumbs up and thumbs down, on both sets
  error_analysis/                    files behind the failure analysis and the per-tool table
scripts/
  1_dataset/                         build the dataset, fetch reactions, hunks, PR sizes and PR diffs, pick the sets
  2_judges/                          run GPT-5.1 and Gemini 3.1 Pro with the 4 HalluJudge strategies (batch APIs)
  3_analysis/                        compute the numbers in the paper from the files above
```

The key that links all files is `cid` (A0000 to A1012), the row number in the reacted set.
`comment_id` is the GitHub review comment id. The comment is at `comment_html_url`.

## How the data was built

1. **Source.** AIDev v5 (`huggingface.co/datasets/hao-li/AIDev`, tag v5), tables `pr_review_comments` and `pull_request`.
   AIDev covers repositories with more than 100 stars.
2. **LLM-based review tools.** We kept top-level comments (not replies) by bot accounts of the 12 most common LLM-based
   review tools: Copilot, coderabbitai, chatgpt-codex-connector, gemini-code-assist, cursor, greptile-apps, cubic-dev-ai,
   claude, qodo-code-review, sourcery-ai, graphite-app and ellipsis-dev. We dropped 64 rows with an empty diff hunk or
   comment. Result: 110,119 comments.
3. **Reactions.** We read the reactions of every comment from the GitHub API (26 to 27 Nov 2026) and checked who reacted.
   We removed reactions by bots, including tools that add a thumbs up and a thumbs down to their own comments.
   Column `human_reaction_label`: positive, negative, mixed, none, or unavailable (PR or comment no longer on GitHub).
4. **Reacted set.** The 1,013 comments with a human thumbs up or thumbs down: 823 thumbs up only, 189 thumbs down only,
   1 both.
5. **Whole PR diff.** For each reacted comment we fetched the whole PR diff at the commit the tool reviewed
   (GitHub compare `base...original_commit_id`). This worked for 931 comments; for 82 the commit is gone.
   We also fetched the full diff hunk around each comment (`diff_hunk_full`), because the `diff_hunk` field from
   GitHub stops at the commented line.
6. **Ground-truth set (GT218).** We kept PRs within two standard deviations above the mean size in the original study:
   at most 104 changed lines, 10 files and 7 directories. Result: 218 comments from 174 PRs.
   **RQ3 set (442).** Of the other 713 usable comments, the 442 whose whole PR diff is under 50,000 characters.

## Labels

File: `labels/gt218_labels.csv`. 

| Column | Meaning |
|---|---|
| `annotator_1`, `annotator_1_reason` | label and short reason from annotator 1  |
| `annotator_2`, `annotator_2_reason` | label and short reason from annotator 2  |
| `annotators_agree` | True if annotator 1 and annotator 2 give the same binary label |
| `annotator_3`, `annotator_3_reason` | label from annotator 3, only for the 15 disagreements |
| `final_label` | 1 = hallucinated, 0 = not hallucinated (used for RQ1 and RQ3) |



How the labels were made:

- Annotator 1 and annotator 2 worked alone. Each read the guide
  (`prompts/annotation_guide.txt`) and the batch files in `labels/annotator_inputs/`, and wrote a label and a reason for
  every comment. They saw only the comment, its file and line, and the whole PR diff. They did not see the reactions,
  the judge outputs or each other's labels.
- Labels: `1` = a claim is contradicted by the diff or misreads it; `0` = every claim is grounded in the diff;
  `U` = the deciding claim is about code that is not in the diff, so it cannot be checked.
- As in HalluJudge (Sec 3.2), `U` counts as hallucinated. So the binary label is 1 for `1` and `U`, and 0 for `0`.
- Annotator 1 and annotator 2 agree on 203 of 218 binary labels (Cohen's kappa 0.86).
- Annotator 3 resolved the 15 disagreements with the same guide. Its prompts are in
  `prompts/annotator_3_prompts.jsonl`. It returned `1`, `0` or `U`, mapped to binary in the same way.
- Final: 126 of 218 comments (58%) are hallucinated.
- No human labels are included. A check of the labels by people is future work.

## Judges and prompts

- Judges: GPT-5.1 (`gpt-5.1-2025-11-13`, reasoning effort medium, through the OpenAI Batch API) and Gemini 3.1 Pro
  (`gemini-3.1-pro-preview`, default thinking, through the Gemini Batch API). Both get the same prompts.
- Strategies: direct, few-shot, multi-step, tree of thoughts (as in HalluJudge).
- The judge prompts were rebuilt from the text of the HalluJudge paper. 
- Each judge returns `{"score": 0-4, "explanation": "..."}`. 0 = fully aligned, 4 = completely misaligned.
  We treat a score of 1 or more as hallucinated in the main text, and report all four cutoffs in `results/rq1_gt218.csv`.
- `scores.csv` has one row per comment, judge and strategy: `cid, judge, strategy, score, explanation, cost_usd`.
  `cost_usd` is the batch price (half the standard price). The `*_raw.jsonl` files keep the full replies and token usage.
- Missing outputs: on the RQ3 set, Gemini has no output for 8 comments (A0997 to A1002, A1008, A1009). We stopped
  that run early to stay within budget.
- We did not use a Claude model as a judge, because the annotators were Claude models.

## How to rerun

Requirements: Python 3.10 or newer, and `pip install pandas pyarrow scipy requests`.

**Recompute the paper numbers (no API keys needed).** Run each script from its own folder:

```
cd scripts/3_analysis
python3 rq1_rq3_gt218.py              # RQ1 table, label counts, annotator kappa, labels vs reactions
python3 rq2_cost.py                   # RQ2 cost per call
python3 rq3_consistency_coverage.py   # RQ3 consistency and coverage, both classes, both sets
python3 error_analysis_sample.py      # 8 verdicts per comment and the 50-comment sample
```

We ran these scripts on the files in this package. They give the same numbers as the files in `results/`.

**Check the set selection (no API keys needed).**

```
cd scripts/1_dataset
python3 select_sets.py    # rebuilds the 1,013 / 931 / 218 / 442 sets and checks them against data/
```

**Rebuild the dataset from scratch (needs a GitHub token).** Results can differ a little, because PRs and comments
change or get deleted on GitHub over time.

```
cd scripts/1_dataset
python3 build_dataset.py <folder with AIDev v5 parquet files> llm_review_comments.parquet
export GITHUB_TOKEN=<your token>
python3 fetch_reactions.py llm_review_comments.parquet --out reactions_full.csv   # reaction counts
python3 fetch_who.py                                         # who reacted; reads reactions_full.csv, writes reactions_who.csv
python3 fetch_full_hunks.py ../../data/reacted_comments_1013.csv full_hunks_1013.csv
python3 fetch_pr_sizes.py ../../data/reacted_comments_1013.csv pr_sizes_1013.csv
python3 run_all_diffs.py                                     # whole PR diffs (reads pr_sizes_1013.csv, calls fetch_pr_diffs.py)
```

Notes:
- `build_dataset.py` was written for this package from our filter rules. We tested it on AIDev v5: it returns the
  same 110,119 comment ids and the same PR and reply data as `data/llm_review_comments_110k.parquet`
  (only the derived `file_ext` column differs for 28 rows, and the human reply count for 2 rows).
- The step that removed bot reactions and merged the clean counts into the parquet file was run in an earlier
  working session, and its script was not kept. The rule is in Step 3 above, and the merged result is
  `data/llm_review_comments_110k.parquet` (columns `human_plus1`, `human_minus1`, `bot_self_reactions`,
  `other_bot_reactions`, `human_reaction_label`).
- `fetch_pr_diffs.py`, `fetch_pr_sizes.py` and `run_all_diffs.py` also accept a token from `gh auth token`.

**Rerun the judges (needs paid API keys).**

```
cd scripts/2_judges
export OPENAI_API_KEY=<your key>
python3 judge_gpt_batch_gt218.py ../../data/reacted_comments_1013.csv ../../data/pr_diffs gpt_gt218.out.jsonl
python3 judge_gpt_batch_rq3.py   ../../data/reacted_comments_1013.csv ../../data/pr_diffs gpt_rq3.out.jsonl
export GEMINI_API_KEY=<your key>
python3 judge_gemini_batch_gt218.py ../../data/reacted_comments_1013.csv ../../data/pr_diffs gemini_gt218.out.jsonl
python3 judge_gemini_batch_rq3.py   ../../data/reacted_comments_1013.csv ../../data/pr_diffs gemini_rq3.out.jsonl
```

Each script can run a quick test first with `--test` (2 calls, no batch). Our full runs cost about $46 in total
at batch prices. LLM outputs are not fully deterministic, so a rerun can give slightly different scores.
To score new outputs, replace the files in `judge_outputs/` (or convert them to `scores.csv`) and rerun the analysis.

**Relabel (optional).** To label with another annotator, give it `prompts/annotator_task_prompt.txt`,
`prompts/annotation_guide.txt` and the files in `labels/annotator_inputs/`. 


