# Third-party notices / 第三方声明

The root [MIT license](LICENSE) covers the original ShuttleLab code. Third-party assets and dependencies retain their respective copyright notices and license terms.

## ShuttleSet22
- Dataset: [ShuttleSet22, CoachAI Badminton Challenge 2023](https://github.com/wywyWang/CoachAI-Projects/tree/main/CoachAI-Challenge-IJCAI2023/ShuttleSet22), an upstream project by Wei-Yao Wang, Wei-Wei Du and Wen-Chih Peng.
- Paper: [ShuttleSet22: Benchmarking Stroke Forecasting with Stroke-Level Badminton Dataset](https://arxiv.org/abs/2306.15664).
- Upstream [MIT license](https://github.com/wywyWang/CoachAI-Projects/blob/main/LICENSE), retained verbatim in [data/LICENSE.txt](data/LICENSE.txt).
- The subset at `data/raw/` contains annotation CSVs only; `data/source_manifest.json` records upstream URLs and Git blob hashes. No match broadcast video, original audio or official event media is redistributed.
- The derived results and model files are included for educational reproducibility. Do not treat the simulated probabilities as measured real-world causal effects.

## Three.js
The vendored `arena_src/three.min.js` uses the MIT license. The original copyright notice and license are retained at [arena_src/THREE_LICENSE.txt](arena_src/THREE_LICENSE.txt). Upstream: [three.js](https://github.com/mrdoob/three.js).

## Python dependencies
NumPy, Flask, scikit-learn, pandas, Matplotlib and their dependencies are installed separately through the requirements files and remain governed by their respective licenses. They are not vendored here.
