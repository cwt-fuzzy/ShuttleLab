<p align="center">
  <img src="docs/assets/readme-banner.png" alt="ShuttleLab V2.0 — Badminton tactical intelligence" width="100%">
</p>

<h2 align="center">智能羽毛球技战术预测、决策与三维仿真平台</h2>
<p align="center">
  <b>Predict · Plan · Simulate · Explain</b><br>
  Learn stroke patterns from historical matches, search tactical responses through Monte Carlo simulation, and inspect each decision in a live 3D court.
</p>
<p align="center">
  <a href="https://www.python.org/"><img alt="Python 3.10–3.12 recommended" src="https://img.shields.io/badge/Python-3.10–3.12-3776AB?style=flat-square&logo=python&logoColor=white"></a>
  <a href="https://scikit-learn.org/"><img alt="scikit-learn" src="https://img.shields.io/badge/AI-scikit--learn-F7931E?style=flat-square&logo=scikitlearn&logoColor=white"></a>
  <a href="https://threejs.org/"><img alt="Three.js" src="https://img.shields.io/badge/3D-Three.js-111E2B?style=flat-square&logo=threedotjs&logoColor=white"></a>
  <a href="LICENSE"><img alt="License MIT" src="https://img.shields.io/badge/License-MIT-179C88?style=flat-square"></a>
</p>
<p align="center">
  <a href="#quick-start--快速启动">Quick start</a> ·
  <a href="#algorithm-architecture--算法架构">Algorithms</a> ·
  <a href="#research-evidence--科研实验">Results</a> ·
  <a href="docs/USER_GUIDE.zh-CN.md">中文手册</a> ·
  <a href="THIRD_PARTY_NOTICES.md">Data &amp; licenses</a>
</p>

## ShuttleLab Online · 云端体验版（候选）

> **Online 候选版 / 5A–5C** — 保留 V2.0 本地全功能，新增独立云端服务。尚未公网部署。

- Windows 本地体验：解压后双击 `START_ONLINE.bat`，浏览器进入 `http://127.0.0.1:8000/home`。
- 云端：使用独立 `online` 分支、`render.yaml`、Gunicorn 与会话限额；详见 [云端部署与维护手册](docs/ONLINE_GUIDE.zh-CN.md)。
- 模型不重训；真实逐拍推理、在线风格识别、MC 搜索、原三维渲染与赛后报告。轻量试验和参考科研证据均可查看。
- 当前候选版不承诺生产级并发或持久保存；请在会话内导出比赛记录。

---

<table width="100%">
  <tr>
    <td align="center" width="33%"><h2>10,320</h2>Annotated strokes<br>原始击球记录</td>
    <td align="center" width="34%"><h2>76.75%</h2>Held-out Top-2 accuracy<br>独立测试 · RF-expanded-8</td>
    <td align="center" width="33%"><h2>1,500</h2>Simulated games<br>参考战术对照实验</td>
  </tr>
</table>

## Live simulation / 三维实时仿真

<img src="docs/assets/live-3d.webp" alt="Actual ShuttleLab stage 4D interface, showing the 3D court and stroke-by-stroke opponent forecasts" width="100%">

*Actual stage 4D development screenshot. The V2.0 smooth build retains the live AI workflow and adds unified navigation, style inference, scoring verification and playback optimization.*

ShuttleLab is an educational research prototype for badminton singles. It goes beyond next-stroke classification: the system estimates the opponent's style from simulated observations, evaluates response policies, and drives the court animation with sampled actions.

## Core capabilities / 核心功能

| AI model & decision | Simulation & analysis |
| :--- | :--- |
| **Stroke forecasting**<br>Six-class random forest with match-level grouped evaluation. | **Live 3D court**<br>Three.js player motion, shuttle trajectories, scoring and shot-by-shot replay. |
| **Hybrid dynamics**<br>Second-order Markov states and an RF–Markov probability mixture. | **Tactical laboratory**<br>Paired-seed batch simulation, confidence intervals and sensitivity analysis. |
| **Opponent adaptation**<br>Online Bayesian updates over balanced, attacking and controlling style hypotheses. | **Explainable decision center**<br>Candidate policy values, predicted probabilities and decision reasoning. |
| **Monte Carlo planning**<br>Simulated continuations estimate the rally value of candidate response policies. | **Post-match research**<br>Match records, trace verification and exportable research reports. |

## Algorithm architecture / 算法架构

<p align="center">
  <img src="docs/assets/readme-architecture.png" width="100%" alt="Conceptual observation, predictive probability, Bayesian style inference, Monte Carlo planning and execution loop">
</p>

1. **Prediction** — estimate a distribution over the six stroke classes from the observed rally history and spatial features.
2. **Statistical simulation** — combine RF probabilities and second-order Markov dynamics; terminal outcomes and subsequent strokes are sampled within the fitted model.
3. **Opponent adaptation** — update style probabilities as opponent strokes are observed. Style hypotheses are modelling constructs, not psychological assessments.
4. **Policy evaluation** — compare candidate tactical policies using Monte Carlo estimates of their expected rally win probability; select a response policy rather than force a particular stroke.
5. **Execution & feedback** — use the simulated outcome to advance the score and update the state; render the decision, action and sampled outcome in Three.js through the local Flask application.

## Quick start / 快速启动

> **Local application:** Python 3.10–3.12 is recommended; the 3D view needs a WebGL-enabled browser. Included model files, example records, data and Three.js assets allow offline operation after dependencies are installed. No external AI service or API key is required.

**Windows:** download the repository using **Code → Download ZIP**, extract it, then double-click `START_SHUTTLELAB.bat`. For a manual launch, open CMD in the folder containing `lab_server.py`:

```bat
python -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements_live.txt
python lab_server.py
```

<details>
<summary><b>macOS / Linux</b></summary>

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements_live.txt
python lab_server.py
```

</details>

Open **[http://127.0.0.1:8765/home](http://127.0.0.1:8765/home)** while the terminal is running. Press **Ctrl+C** to stop. If the port is busy, use `python lab_server.py --port 8766` and change the URL accordingly.

| Local module | Entry |
| :--- | :--- |
| Unified platform / 平台首页 | [127.0.0.1:8765/home](http://127.0.0.1:8765/home) |
| Live 3D / 三维对抗 | [127.0.0.1:8765/](http://127.0.0.1:8765/) |
| Batch lab / 批量战术实验 | [127.0.0.1:8765/lab](http://127.0.0.1:8765/lab) |

The server intentionally binds to loopback only; it is not a hardened public web service. GitHub hosts the source code, not the running Python backend. See the [full Chinese guide](docs/USER_GUIDE.zh-CN.md).

## Research evidence / 科研实验

<p align="center">
  <img src="docs/assets/readme-research.png" alt="Replotted held-out next-stroke Top-1 and Top-2 accuracies, and Monte Carlo candidate-value error at different rollout budgets" width="100%">
</p>

The plots above are re-rendered from the included [held-out metrics](results_v2/heldout_metrics.csv) and [planning sensitivity data](results_v2_decision/planning_sensitivity.csv). Increasing search budgets reduces candidate-value estimation error against model-internal exact reference values; this does not establish real-world tactical superiority.

| Evaluation | Recorded result |
| :--- | ---: |
| Data subset | 11 matches · 10,320 stroke records |
| Complete valid rallies | 933 |
| Grouped split | 8 training / 3 held-out matches |
| Held-out next-stroke samples | 2,327 |
| Selected RF-expanded-8: accuracy / Top-2 | 49.38% / 76.75% |
| Selected RF-expanded-8: held-out Macro-F1 | 0.419 |
| Training-only grouped CV Macro-F1 | 0.430 |
| Reachable tactical states | 360 |
| Reference batch experiment | 1,500 simulated games |
| Recorded final state/scoring verification | 45 games · 1,691 points |

Top-2 measures whether the actual next stroke is among the two most probable classes. Macro-F1 averages class-level F1. The selected RF has stronger Top-2 performance than the comparison baselines shown, but does not lead every metric (e.g., Markov-2 has slightly higher held-out Top-1 accuracy).

<details>
<summary><b>View original research figures / 查看原始科研绘图</b></summary>

| Model evaluation | Robustness and simulation validation |
| :---: | :---: |
| <a href="results_v2/stage1_model_evaluation.png"><img src="results_v2/stage1_model_evaluation.png" alt="Model comparison and confusion matrix"></a> | <a href="results_v2_stage2/stage2_model_and_validation.png"><img src="results_v2_stage2/stage2_model_and_validation.png" alt="Feature ablation and simulation validation"></a> |
| **Monte Carlo decision validation** | **Dynamic policy comparison** |
| <a href="results_v2_decision/decision_planning_validation.png"><img src="results_v2_decision/decision_planning_validation.png" alt="Monte Carlo budget sensitivity and regret"></a> | <a href="results_v2_decision/decision_policy_comparison.png"><img src="results_v2_decision/decision_policy_comparison.png" alt="Tactical decision experiments"></a> |

</details>

### Tactical decision lab / 战术决策实验室

<img src="docs/assets/decision-center.webp" alt="Actual stage 4C decision center, displaying evidence for tactical recommendations" width="100%">

*Actual stage 4C development screenshot — model-conditional recommendations with uncertainty.*

The paired reference experiment used 3 opponent styles × 5 P1 strategies × 100 games, seed 2026 and budget 512. AI adaptation led the sampled results against the balanced style, but did not reliably outperform fixed attack against every opponent.

[Batch results](results_v2_lab/reference.json) · [Tactical comparison report (PDF)](results_v2_platform/ShuttleLab_1500局战术对照报告.pdf) · [System validation (PDF)](results_v2_final/ShuttleLab_系统专项验证报告.pdf)

## Reproduce the experiments / 实验复现

Use the project root. Existing results let you launch immediately; the following scripts rerun experiments and can overwrite local outputs. Preserve a separate clone if you need the archived baseline.

```bash
python -m pip install -r requirements.txt
python -m pip install -r requirements_live.txt
python train_v2.py
python research_v2.py
python run_decision.py
```

Use `python run_decision.py --quick` for a smaller smoke experiment.

### Verification

```bash
python test_decision.py
python test_platform.py
node test_scoreboard.js
```

Node.js is needed only for the last check. Optional browser regression uses Playwright and Chromium; see the [manual](docs/USER_GUIDE.zh-CN.md). The [recorded validation](results_v2_final/validation.json) covers scoring, action support, reproducible traces and backend consistency. The [smooth-playback check](results_v2_final/smooth_validation.json) compares playback behavior under a controlled request delay; hardware-specific FPS is not guaranteed.

<details>
<summary><b>Repository map / 项目目录</b></summary>

| Path | Purpose |
| :--- | :--- |
| `lab_server.py` | Local Flask platform entry |
| `train_v2.py`, `research_v2.py` | Model fitting and research |
| `decision_engine.py`, `opponent_model.py` | Statistical dynamics, planning and adaptation |
| `live_engine.py`, `score_rules.py` | Match state and scoring |
| `lab_engine.py`, `advisor_engine.py`, `postmatch.py` | Batch experiments, recommendations, retrospective analysis |
| `arena_src/`, `live_src/`, `platform_src/` | Court, animation and web UI |
| `data/` | Annotation subset and provenance |
| `results_v2*/` | Model artifacts, experiments and validation |
| `docs/` | Documentation, assets and [development history](docs/history/) |

</details>

## Scope & limitations / 研究边界

- The simulator models discrete tactics and outcomes; shuttle trajectories and player motions are illustrative, not validated physical or biomechanical predictions.
- Opponent style estimates describe model hypotheses from simulated observations. Real-player generalization and on-court effectiveness have not been validated.
- Win rates and tactical comparisons are conditional on the statistical model, not measured causal effects. The recorded scoring and repeatability checks test software and model consistency.

## Data, citation & license / 数据与引用

ShuttleLab was developed as an educational research project using a subset of [ShuttleSet22](https://github.com/wywyWang/CoachAI-Projects/tree/main/CoachAI-Challenge-IJCAI2023/ShuttleSet22). Please cite the upstream dataset and paper:

> Wei-Yao Wang, Wei-Wei Du and Wen-Chih Peng (2023). *ShuttleSet22: Benchmarking Stroke Forecasting with Stroke-Level Badminton Dataset.* [arXiv:2306.15664](https://arxiv.org/abs/2306.15664).

Use [CITATION.cff](CITATION.cff) or GitHub's **Cite this repository** entry when referencing the software.

The original ShuttleLab code is distributed under the [MIT License](LICENSE); third-party datasets, vendored assets and dependencies retain their own license terms. See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

---

<p align="center"><b>ShuttleLab</b> · AI × Sports Engineering</p>
