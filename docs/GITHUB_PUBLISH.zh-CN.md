# 从零发布 ShuttleLab 到 GitHub（Windows）

1. 打开 https://github.com/ ，注册或登录个人账号。检查右上角头像中的用户名，确认不是同学或其他人的账号。不要分享密码、验证码、访问令牌或私钥。
2. 从 https://desktop.github.com/download/ 下载 GitHub Desktop 并安装。启动后登录 GitHub.com，在官方网页授权，再返回 Desktop 确认账户。
3. 解压开源候选包，选择包含 README.md 和 lab_server.py 的 ShuttleLab 根目录。在 Desktop 中选 File → Add local repository → Choose。若提示该目录不是 Git 仓库，点击 create a repository，确保目标位置仍是当前项目根目录，避免产生多一层文件夹；不要重复创建 README、LICENSE 和 .gitignore。若初始化已自动提交且没有改动，无需再次提交，否则在 Changes 页面确认文件，填写 Initial release: ShuttleLab V2.0 并 Commit to main。
4. 点击 Publish repository，仓库名填 ShuttleLab，描述填 AI-driven badminton tactical prediction, adaptive decision-making and real-time 3D simulation. 保留 Keep this code private 勾选；Organization 选 None，确认个人账户后发布。在 Repository → View on GitHub 查看项目是否已上传。
5. 检查 README、Actions 测试、数据许可、课程公开要求和敏感信息。通过 Code → Download ZIP 下载并在另一空目录运行。核查全部通过且拥有公开授权后，在仓库 Settings → General 的 Change repository visibility 将 Private 改为 Public。
6. 以后修改同一个本地仓库。Changes 列出修改后，填写提交说明，Commit to main 再 Push origin，无需重新建仓库。

如果 Desktop 无法初始化现有目录，可先安装 Git for Windows，在该项目目录的 CMD 中运行 git init -b main，然后 GitHub Desktop 通过 File → Add local repository 添加此目录。公开仓库建议使用 GitHub 提供的 noreply 邮箱避免暴露私人邮箱。
