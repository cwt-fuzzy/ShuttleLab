# ShuttleLab V2.0 Smooth · 智能羽毛球技战术平台

人工智能课程大作业。完整保留 ShuttleSet22 数据、原 RF + Markov 模型、科研实验、战术决策实验室、三维球场与赛后分析，并增加实时对手风格识别、终止判定/计分凭证和专项验证页。本版本不需要采集新数据。

## 流畅优化版
- 逐拍连续仿真时，在当前球飞行的末段异步请求下一拍，始终保留至多一拍前瞻；已经采样的动作不改变。参数修改作用于下一次尚未计算的动作。暂停后可新建对局、导出或快速完赛。
- 保留已播放的分段轨迹，仅追加后续片段；转播镜头保持固定取景而非逐拍改变焦距，球的高亮逐渐衰减；HUD 按变化刷新，不重建页面。
- 同类静态场馆网格使用实例化批绘制，并提供「均衡流畅」（默认）、「高清画质」和「极致流畅」画质选项；后者关闭实时动态阴影，但保留接触阴影。建议集成显卡或低性能电脑使用极致流畅。
- 保留后端实时预测、风格识别、蒙特卡洛搜索、计分和全部 4E 平台功能；球落地前不更新比分。网络或计算特别慢时，必要的等待仍会出现，而不会凭空生成击球。
- 验证：`results_v2_final/smooth_validation.json`（同种子、180 ms 人工请求延迟，逐拍播放对照）及 `browser_checks.json`（四种末拍得分场景）。记录来自 Chromium 软件 WebGL，不是用户 GPU 帧率实测。复测可运行 `python test_smooth_browser.py`，需另外安装 Playwright 和 Chromium。

## 1. Windows CMD 运行（推荐 Python 3.10～3.12）
完整解压 ZIP，进入 ShuttleLab 文件夹（包含 lab_server.py）。地址栏输入 cmd 回车，依次运行：
```bat
python -m pip install -r requirements_live.txt
python lab_server.py
```
浏览器自动打开 http://127.0.0.1:8765/home ，保持黑色 CMD 窗口开启。也可直接双击 START_SHUTTLELAB.bat。
如果 python 命令不可用，尝试 py -3 lab_server.py；若端口被占用，启动 python lab_server.py --port 8766。关闭程序 Ctrl+C。
首次安装依赖需要网络，安装之后模型、网页、Three.js 资源、数据均本地加载，无需网络或 API 密钥。
已测试的运行环境是 Python 3.12.16 / NumPy 2.3.5 / Flask 3.1.3（Linux Chromium）；Windows 使用相同依赖接口但未能在用户电脑实测。需要精确复现时，Python 3.12 环境下使用 python -m pip install -r requirements_repro.txt。

## 2. 一分钟验收演示
- 首页 → 开始实时智能对抗。默认 P1 AI 智能决策，识别选择在线识别，P2 场景选进攻型，MC 512，Seed 2026。点击新建对局，然后连续仿真。
- 看对手风格概率随已执行的 P2 应答更新。对手动作预测、候选战术得分、实际采样动作在逐拍分析区。
- 比赛过程中改变 P2 场景（例如从进攻切换控制），下一次尚未计算的动作生效；已有采样不重抽。AI 并不知道真实场景标签，只根据历史更新后验与搜索。
- 在终止拍查看得分，若末拍 P1 失误，球路示意出界，P2 加一分并获得下一回合发球权。球落地前显示旧比分，回看同一拍不会重复增加。
- 先暂停，再点击快速完赛，完成后自动归档并进入赛后分析；快速完赛使用相同逐拍算法和 RNG，跳过动画。
- 首页内置在线识别及攻转控案例可直接复盘。已知风格模式兼容原科研对照实验，推荐部署仍按证据所使用的已知风格配置执行。切换到在线识别需新建自由对局。

## 3. 平台模块
|入口|作用|
|---|---|
|/home|统一入口、归档、导入旧记录|
|/|三维实时对抗、逐拍预测、蒙特卡洛决策、比分|
|/lab|原 4A-4B 批量战术对照与科研图|
|/advisor|原 4C 推荐、敏感性、决策解释及部署|
|/review/online-example|最终在线识别样例|
|/review/switch-example|比赛中途攻转控实例|
|/review/example|原 4D 批量复现样例|
|/validation|系统验证结果、原始 JSON、离线报告|
|/report/experiment/reference|1500 局原已知风格科研基准报告|

有效比赛自动保存至 results_v2_live/deployed；首页可导入 32 MB 以内的原完整记录。须模型指纹一致且逐拍验证通过。

## 4. 4E-4 专项验证
```bat
python validate_final.py
python test_platform.py
node test_scoreboard.js
```
前两项仅需 Python 运行依赖；第三项可选，需 Node.js（前端纯逻辑测试）。专项验证写出 results_v2_final/validation.json、score_fixtures.json、online_example.json、switch_example.json。覆盖 45 局、360 模型状态及重复轨迹哈希、异常请求与记录。原始输出 JSON 一并随项目提供。可选浏览器验证：python -m pip install playwright；python -m playwright install chromium；python test_final_browser.py。浏览器依赖不属于平台启动必需项。

## 5. 关键算法与文件
- 决策状态与分布：decision_engine.py；在线风格贝叶斯估计：opponent_model.py。
- 逐拍决策、真实打球样本与得分凭证：live_engine.py；绝对 P1/P2 统一计分：score_rules.py。
- 接口 revision 防重复提交：live_server.py；批量实验 lab_engine.py。
- 三维逻辑 live_src/replay.js、adjudication.js；build_live.py 将所有前端资源合成 live.html。
- 赛后审计 postmatch.py、platform_routes.py、platform_src；[history/](history/) 保留各阶段详细说明。

## 6. 口径及边界
21 分，20 平后领先两分胜；29 平下一分获胜，胜方下回合发球。终止原因由训练统计核的相对胜负（击球方胜或接球方胜）转换为绝对身份；并非碰撞模拟决定输赢。出界、制胜球轨迹和球速仅示意。模型未学习真实故障类型或人体动力学。AI 在线预测和搜索共享风格后验，但 P1 在 MC 延续阶段使用固定进攻锚策略；这不是端到端强化学习或现实最优策略证明。45 局专项用于软件正确性与可复现性验证；不能用它代替 1500 局科研对照，也不能把模拟得分率解释为真实赛事因果效果。

## GitHub 发布教程

Windows 初学者请参阅 [GitHub Desktop 发布步骤](GITHUB_PUBLISH.zh-CN.md)。
