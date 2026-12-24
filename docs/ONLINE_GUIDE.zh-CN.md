# ShuttleLab Online｜云端体验版 5A–5C 使用与部署手册

本包基于已开源的 ShuttleLab V2.0（含新版 README），新增 Online 模式；原有 `lab_server.py`、本地引擎、V2.0 启动脚本、数据与模型均保留。候选版尚未绑定 Render，不是已经上线的站点。

## 一、Windows 本地运行（推荐先做）

1. 将完整 ZIP 解压到新的目录，进入其中的 **ShuttleLab** 文件夹。不要覆盖私有备份，也不要直接覆盖原本地完整版。
2. 确认 Python 3.12 已安装（CMD 中 `python --version`）。双击 **START_ONLINE.bat**。等待依赖安装与构建完成。
3. 浏览器访问 **http://127.0.0.1:8000/home**。命令行窗口不要关闭。首次安装需要能够访问 Python 软件包仓库。
4. 进入实时对抗，设置 P2 风格与 P1 策略，种子默认 2026；点击新建对局、连续仿真或推进一拍。切换 P2 风格可以观察识别后验与应答变化。打开“快速完赛”将逐段真实计算，并进入赛后分析。
5. 从比赛界面导出 JSON 或从报告页下载 HTML、打印 PDF；这些下载文件可永久保存。在线端仅保留临时会话。
6. 如果一键启动未自动打开浏览器，手动打开网址。手动启动时每行分别输入并回车（不要拼成同一行）：

```bat
python -m pip install -r requirements_online.txt
python build_online.py
python online_server.py
```

关闭命令窗口即停服务。Windows 本地预览用 Flask，仅绑定 127.0.0.1；Linux 云端使用 Gunicorn。

## 二、功能和体验区别

| 模块 | Online 体验 | V2.0 本地完整版 |
|---|---|---|
| AI 实时对抗 | 真实模型、3 种 P2 风格、5 种策略、在线风格估计、128/512 MC | 另含 2048 高预算 |
| 3D | 原 V2.0 场景，云端资源分离缓存；手机默认极致流畅、关闭阴影/体育馆、触摸双指缩放 | 全部画质设置 |
| 轻量实验 | 同种子固定进攻/Adaptive，各 1–3 局，已知对手风格，128 MC | 研究级多策略批量、敏感性和交叉实验 |
| 科研证据 | 原 1,500 局对照、历史敏感性与原验证记录 | 新建自定义敏感性实验 |
| 赛后分析 | 完整有效单局的比分、关键回合、动作统计、三维回看、解释、JSON、HTML | 本地导入任意合法完整记录、持久归档 |
| 会话 | Cookie 签名、单浏览器最多 2 局、全局 8 局、空闲 30 分钟过期 | 本地运行、数据持续保存 |

手机端场景/画质默认降级只影响渲染，不修改模型或记分规则。双指缩放需要支持 Pointer Events 的浏览器；手指离开球场区域可以滚动页面。模拟动作与落点仅为模型可视化示意。云端实时引擎与原版共用内核指纹。

### 资源约束

- Gunicorn: 1 worker / 4 threads；单个计算门闩，忙时返回 503，不构建无限等待队列。状态进程内暂存，**不能直接扩容成多个 worker**，否则会话不共享。
- 每单局最多 1200 拍；原模型本身 150 拍/回合上限保持。超限比赛作为无效或未完成记录，绝不把资源上限当成某方得分。
- 快速完赛每个 HTTP 请求最多 24 次状态转移；逐轮更新修订号，旧修订 POST 返回 409。单局令牌桶允许 12 次突发请求，每秒补充 8 次。
- 小实验最多 6 局，15 秒合作式计算截止，超时不返回伪完整结果；计算门闩在实验时会让其他访客收到 503。
- POST 数据最大 4 KiB；禁用上传、共享档案及无上限旧实验 API；拒绝跨站 POST。会话 Cookie HttpOnly、SameSite Strict；HTTPS 部署使用 Secure。
- 全局容量达到上限拒绝新局；同一浏览器创建第三局时清除其最久未访问的一局。服务重启和过期会清空暂存，不提供账号、数据库、持久化及完整抗恶意流量保护。
- 公开示例和参考结果为既有实验数据，明确区别于新运行。无真实实战胜率承诺。

## 三、上传到 GitHub 的 Online 分支（不修改 main）

你之前用于公开项目的目录是 `D:\ShuttleLab_Public_Source\ShuttleLab`，对应 GitHub 仓库 `cwt-fuzzy/ShuttleLab`。使用 GitHub Desktop：

1. 选择公开 ShuttleLab 仓库；确认 `Current branch: main` 且没有未提交修改；点 Fetch origin，必要时 Pull origin。
2. 点击 Current branch → New branch → 输入 `online` → Create branch。**确认当前分支显示 online。**
3. 在单独解压的候选包 ShuttleLab 文件夹内复制全部内容（包括 .github、.gitignore 等；该 ZIP 不包含 .git），粘贴到上面的公开仓库本地目录并覆盖同名文件。不要删除本地仓库的 .git 目录。
4. 回到 GitHub Desktop，Changes 应显示新增 Online 代码、说明、CI 等。Summary 输入 `feat: add ShuttleLab Online deployment candidate`，Commit to online，再 Publish branch 或 Push origin。
5. 在 GitHub 网页切换 online 分支，Actions 中查看 `ShuttleLab Online candidate` 是否通过。**暂时不要合并到 main，也不要改变私有备份仓库可见性。**

## 四、5D：Render 部署（待下一阶段执行）

官方文档： https://render.com/docs/deploy-flask 、 https://render.com/docs/free 。

最便捷方式是 Render 新建 Web Service → 绑定 GitHub 登录并授权指定 ShuttleLab 仓库 → 选择 `online`。也可用仓库根目录 `render.yaml` 创建 Blueprint，核对 branch 为 online、Free 计划。若手工创建服务：

| Render 配置项 | 值 |
|---|---|
| Branch | online |
| Runtime | Python 3 |
| Build Command | pip install -r requirements_online.txt && python build_online.py |
| Start Command | gunicorn -c gunicorn_online.py online_server:app |
| Health Check Path | /api/health |
| Instance type | Free（体验和测试） |
| Environment | ONLINE_HTTPS=1；ONLINE_SECRET=Render 生成的随机秘密值；OPENBLAS_NUM_THREADS=1；OMP_NUM_THREADS=1；MKL_NUM_THREADS=1 |

绝不要在源码或 README 中提交 ONLINE_SECRET。GitHub Actions 测试通过后才部署。服务入口地址由 Render 分配；打开其 `/home` 查看平台首页，`/api/health` 检查健康。实时对抗入口是 `/`。确认公网 HTTPS、移动端真实设备、两台客户端隔离、空闲恢复、负载及日志后再宣布上线。免费实例闲置可能休眠，冷启动有等待；网络连通性不保证。首次部署记录在 5D，不计入本包 5A–5C 测试。

## 五、日常维护

在 GitHub Desktop 切换 online → 修改文件 → 本地执行下方测试 → Commit → Push origin；如果启用 Render 自动部署，则推送触发重新构建。主分支 V2.0 不受影响。避免直接改 online_build（由 build_online.py 生成）。在线适配通过 build_online.py 以明确的原始模板匹配点生成，可在 V2.0 渲染源更新时及时检测不兼容。

```bat
python build_online.py
python test_online.py
python test_decision.py
python test_platform.py
node test_scoreboard.js
```

Linux 生产服务器复测：`python test_online_http.py`；浏览器复测：安装 Playwright 与 Chromium、启动本地 Gunicorn 后运行 `test_online_browser.py`，通过 ONLINE_TEST_URL、CHROMIUM_PATH 指定地址和浏览器。对应证据记录见 ONLINE_TEST_RESULTS.md 与 JSON。
