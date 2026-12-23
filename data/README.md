# Data provenance

The 27 CSV files in `raw/` are the source subset listed in `source_manifest.json`.
Their Git blob hashes were checked against the upstream manifest for this repository preparation. The previous local working copy contained an additional blank line at the end of each CSV; it has been removed to restore the exact upstream bytes without changing any nonempty CSV rows.

Source: [ShuttleSet22](https://github.com/wywyWang/CoachAI-Projects/tree/main/CoachAI-Challenge-IJCAI2023/ShuttleSet22). The upstream copyright and MIT license are in `LICENSE.txt`. Cite [ShuttleSet22: Benchmarking Stroke Forecasting with Stroke-Level Badminton Dataset](https://arxiv.org/abs/2306.15664) (Wang, Du and Peng, 2023).

Do not upload additional match video or user-generated private data to this directory.
