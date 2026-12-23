# ShuttleLab V2 · 4E-1～3 羽毛球技战术实验平台

人工智能课程设计。保留阶段一、二、三及 4A～4D 的模型、数据、实验、三维球场和决策部署功能。

## Windows CMD 启动
1. 完整解压缩 ZIP 文件，进入 ShuttleLab_V2_Platform 文件夹。
2. 在资源管理器地址栏输入 cmd 并回车。
3. 执行 `python -m pip install -r requirements_live.txt`（已装依赖可跳过）。
4. 执行 `python lab_server.py`，保持 CMD 窗口开启。浏览器自动打开 http://127.0.0.1:8765/home 。也可双击 start_integrated.bat。
5. 如果端口被占用，可用 `python lab_server.py --port 8766`。
6. 停止服务按 Ctrl+C。所有页面、模型和数据均在本机，安装依赖后无需联网。

## 4E-1 统一入口
- /home 首页与比赛档案
- / 三维实时比赛（保留 4D 全部功能）
- /lab 战术对照实验；运行结束可生成科研报告
- /advisor 战术决策、敏感性、解释及部署
- /review/example 内置真实算法生成的 21:10 完整模拟局
- /report/experiment/reference 1,500 局参考对照实验报告

## 4E-2 赛后分析
在三维页面新建对局，连续仿真至结束，或使用快速完赛按钮（同一算法和随机流，省略剩余动画）。
完整有效单局自动保存至 results_v2_live/deployed。也可在首页导入旧版 4D 导出的完整逐拍 JSON（需模型指纹一致，≤32MB）。
在分析页选择比分图、关键回合或具体一拍，查看下一拍概率、实际采样动作、候选战术分数、估计与精确复核差值。
点击“三维回看”定位原始比赛及该拍，复盘不重新抽样。固定策略对局不会编造 MC 搜索结果。
支持技法构成、落区统计、来球—应答统计、局势分段、预测混淆矩阵、策略分布与切换、关键分筛选、完整得分日志。
 
## 4E-3 科研报告
单局分析页或已完成的战术对照实验页点击下载报告。HTML 文件是自包含的，可离线双击浏览；用页面中的打印/PDF 按钮保存 PDF。离线文件不连接三维服务。项目附两份示例 HTML。
赛后预测性能基于已经生成的模拟动作，不能视为真实独立数据的泛化精度。模型内精确值按固定进攻延续假设复核，只反映当前状态的条件回合得分概率。单局胜负不是战术优势的因果证据。空间轨迹和速度为示意，不能视为真实运动生物力学测量。
 
## 维护与复现
postmatch.py 分析与复核；platform_routes.py 审查、归档导入、报告接口；platform_src/ 页面；live_engine.py 与 live_server.py 逐拍状态与实时搜索。旧阶段说明保存在 README_stage*.md。原训练数据、模型参数和全套实验脚本均保留。
`python test_platform.py` 检查 4E 新接口、样本一致性及异常数据；可选的 test_platform_browser.py 使用 Playwright/Chromium 检查界面。4E-4、4E-5 尚未进行专项开发。
