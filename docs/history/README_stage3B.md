# ShuttleLab V2 · 阶段 3B：三维羽毛球场景

本阶段先实现独立的三维体育馆、羽毛球场与关节化球员模型，保留阶段 3A 的智能战术决策引擎。尚未开发连续击球动画和连接实时 AI 决策；请先验收场景、摄像机与模型。

## 1. 在 Windows 中打开

解压整个 ZIP，双击 `ShuttleLab_3D_Arena.html`（推荐 Chrome 或 Edge）。它是完整单文件 HTML，已内嵌 Three.js r128 与场景源码，无须启动 Python、联网、安装专业建模软件或服务器。

也可以直接双击 `OPEN_3D_ARENA.bat`。若默认浏览器不能运行，右键 HTML，选择用 Chrome 或 Microsoft Edge 打开。若提示 WebGL 未启动，检查浏览器的“使用图形加速（如果可用）”设置后重启浏览器；可点击“画质”切换轻量渲染（需先成功启动场景）。打开后请确认中间出现三维球场，而非仅看到控制界面。

## 2. 场景检查

- 转播视角：观看完整球场、体育馆与双方球员。
- 战术俯视：检查标准线、半场和分区。
- 后场视角：以选中球员一侧的后场观察比赛。
- 侧面视角：检查球网高度与运动员相对比例。
- 球员模型特写：近距离查看橙色/蓝色球衣、衣身编号、脸部、球鞋、球拍和拍线。
- 鼠标拖动旋转、滚轮缩放、Shift+拖动平移，双击画布回转播视角；“重置场景”复位站位及姿态。
- 选中 P1 / P2 后，可检查中场、网前、后场三种预设站位；准备、发球、高点击球、网前弓步是静态姿态试验，不是连续运动动画。
- 切换体育馆环境、示意网格、球网、球员标签、羽毛球、放大球。羽毛球正常按小型几何尺寸建模，放大模式仅为观察。
- “画质”切换实时阴影与轻量渲染。场景静止时不持续提交 GPU 绘制。拖动、切换视角时重新绘制。近侧看台按摄像机位置切去，避免遮挡球场。

## 3. 尺寸与坐标

以球网正下方地面中心为原点 (0,0,0)，X 为横向宽度、Z 为纵向长度、Y 为竖直高度，单位 m。P1 初始位于 Z>0 半场，P2 位于 Z<0 半场。P1 面向 -Z，P2 面向 +Z。场地按标准尺寸建模：

| 对象 | 尺寸 |
|---|---|
| 全场长度 | 13.40 m |
| 单打有效宽度 | 5.18 m |
| 双打线外宽 | 6.10 m |
| 短发球线距网 | 1.98 m |
| 双打后发球线距底线 | 0.76 m |
| 标线宽 | 0.04 m |
| 球网中心高 | 1.524 m |
| 网柱处高 | 1.55 m |
| 网深 | 0.76 m |

球网使用轻微下垂的三维曲线和细网格，网柱放置在外侧双打边线。白色标线包含单双打边界、发球线、半区中心线。程序化材质模拟绿色运动地胶、木质看台周边地板和室内照明。运动员是原创程序化简化人体模型，不是扫描真实球员。当前 3×3 示意网格仅用于辅助空间检查，不与 ShuttleSet22 的落点区域编号对应。

场地尺寸资料：
- BWF Statutes, Section 4.1 – Laws of Badminton, 26 April 2025, Diagram A: https://www.badminton.no/contentassets/c0b5fd676d9a4a10bd7a14c673a7bad0/section-4.1---laws-of-badminton---26-april-2025-v5.0-1--1.pdf
- BWF Court and Equipment Variations: https://system.bwfbadminton.com/documents/folder_1_81/Statutes/CHAPTER-4---RULES-OF-THE-GAME/Section%204.1.2%20-%20Variations%20in%20Court%20Equipment.pdf
- Three.js r128: https://github.com/mrdoob/three.js/tree/r128, MIT license (included in arena_src/THREE_LICENSE.txt).

## 4. 后续开发接口

`arena_src/arena.js` 为场景模块，`arena_src/arena_template.html` 为单文件页面模板，`build_arena.py` 负责将 Three.js 库和场景脚本内嵌进可直接打开的 HTML。开发修改后可执行：

    python build_arena.py

前端接口（在浏览器开发者工具中可访问 window.shuttleArena）：

- `world.players[i].setPosition(x,z,yaw)`：控制球员根节点。
- `world.players[i].setPose('ready'|'serve'|'overhead'|'lunge')`：调试预设静态关节姿态。
- `world.players[i].setPose(jointObject)`：可输入自定义关节坐标，后续用于连续动作插值。
- `world.players[i].getRacketCenter()`：返回拍面中心的世界坐标（可用于后续击球接触点）。
- `world.shuttle.position` / `quaternion`：未来羽毛球连续位姿。
- `viewPreset('broadcast'|'top'|'behind'|'side'|'player')`：摄像机预设；`update()` 刷新画面。

后续先开发连续跑动、跨步、挥拍、恢复动作，以及与击球类别匹配的示意球路；再连接已保存的 `results_v2_decision/decision_policy.json` 与 `game_trace_*.json`。回合结束与比分应来自原算法的终止事件，不由视觉碰撞反向修改。

**当前边界：** 本版本不显示虚构比分、预测或战术分析结果。真实数据中的拍打类型和区域编号仍只是离散统计信息，尚未提供经物理标定的 3D 球路或真人姿态。不要将当前建模当成运动生物力学实测。

## 5. 测试

开发环境已用真实 Three.js 数学及几何模块自动测试 404 个常规模型网格、实例化看台、四种姿态、球场投影范围、相机切换和场景控制：

    node arena_src/test_scene.cjs

测试使用无图形上下文的渲染器替身，能核验几何和交互逻辑，但不能替代真实浏览器 GPU 画面验收。用户不需要安装 Node.js；通过浏览器检查画面即可。

阶段一、二、3A 的训练和实验完全保留，阅读 README_stage1.md、README_stage2.md、README_stage3A.md，原命令不变。运行 `python run_decision.py` 可继续复现实验。
