# 统一工作台：启动、交接与验收

本轮整合现有 Rust Agent 主程序、Python 确定性业务工具、英文招标与箱单联动、条款引用、回复证据校验、当前轮签认和独立实例身份。发布包使用源码白名单，不包含原始业务资料、账号密钥、会话数据库或已经签认的状态。

新比赛使用 [civil-buddy-sme](https://github.com/LUOaini1213/civil-buddy-sme)。原 `civil-buddy` 仓库的 PR 和旧版安装包仅作为历史记录；本轮提交、构建与发布须以新仓库的提交号核对。

2026-09-27 的后续[审查修复](review-fixes-20260927.md)覆盖箱单单位与公式读取、文档完成回执、模型端点及损坏项目包。正式提交的 `v0.7.0` / `0c0e803` 保持冻结；旧发布包不会随源码修复自动改变。

## 启动个人工程

本机试用可继续使用 `scripts/start_unified_workbench.py`。需要身份和工程隔离时，每位同事使用独立且互不包含的工程目录、状态目录和启动端口；不能把同一个物理工程目录同时分给两个人。登录口令文件必须放在工程目录外，避免被选为资料。

下面命令在解压后的发布包根目录运行。先安装 README 列出的 Python 依赖；`D:\CivilJobs\demo` 必须是自己已有的工程目录。

```powershell
# 在本机生成登录口令文件；不要提交到 Git 或放入交接包。
& .venv/Scripts/python.exe -c "import secrets,pathlib; pathlib.Path('login-token.txt').write_text(secrets.token_urlsafe(48),encoding='utf-8')"
& .venv/Scripts/python.exe scripts/start_unified_workbench.py --binary bin/civil-workbench.exe --python .venv/Scripts/python.exe --state-root runtime/unified --user-id teammate-a --workspace D:/CivilJobs/demo --token-file login-token.txt --port 8765 --open
```

在 `/auth/login` 页面粘贴该文件中的口令。页面使用 HttpOnly、SameSite=Strict 会话 Cookie，退出或服务重启后重新登录。口令不放在 URL 中。后台工具服务使用另一个每次启动随机生成的内部口令，不接受匿名请求，也不接收模型提供商密钥。

一个实例只绑定一位用户和一个精确工程根目录。状态在 `runtime/unified/accounts/<user>/projects/<root-hash>/`，工程目录另有 `.civil-buddy/instance-owner.sqlite` 归属记录；不能通过修改请求里的用户、工程路径或 session_id 切换归属。现有实现**不是同一进程多租户平台**。无身份配置的入口仅供本机使用。

工程和状态目录必须互不包含，也不能包含其他实例的归属目录。`identity.sqlite` 是保留的实例状态文件，不能作为工程资料放入工程根；归属检查扫描超过 100000 项时拒绝启动，应选择专用工程目录。该检查不是针对同一操作系统账号下恶意文件修改的隔离边界。

公网部署需自行配置 HTTPS 反向代理，并给每个实例独立入口；启动追加 `--public-origin https://你的域名`。不要把 Python 内部端口暴露公网。本文不代表云端部署已经完成。

## 资料和模型的处理规则

- 原始 DXF、招标文件和箱单保留原件。选择资料后，确定性工具产生计算记录；模型只能解释记录，不能改变柜型、状态、数值来源或批准提交。
- 提问、解释、否定执行和“不要写文件”不启动写入。签认只覆盖当前轮，需要签认的每一轮重新输入完整确认句；拒绝、加引号的引用、资料文件中夹带或历史消息里的确认均不授权。签认只在选定或加载高风险岗位时要求；默认“自动选择”下由模型决定是否加载岗位。已知未解决：粘贴进消息、单独成行的确认句仍会被当作签认（见 SECURITY.md 的 Known open items）。
- Agent 执行历史保留操作人、工具事件、权限选择、真实 usage、错误及取消状态。刷新可续读事件；重启后的未完成任务标为 interrupted，不自动重放写入。
- 取消时先显示“正在停止”。已开始的同步文件操作会等待结束，后续步骤停止；确认结束前，同一会话不能再次执行或导出。不会把“已请求取消”当成“已停止”，也不宣称可以立即硬中断同步写入。
- 费用和上下文占用分别显示。缺少提供商用量时不能把估计值当作真实账单；资料引用校验也不等于工程结论正确。

## 四人交接建议

| 人员 | 负责核对 | 交付证据 |
|---|---|---|
| 队长罗文杰 | 版本、接口整合、最终演示 | 发布提交号、包哈希、问题清单 |
| 队友 A | CAD 和图纸尺寸 | 原图摘要、单位、孔洞、导出重开记录 |
| 队友 B | 工期与资源排程 | 依赖/工期来源、关键线路、改参和撤销记录 |
| 队友 C | 箱单与招标联动 | 页码/行号、逐包装字段、人工核对项、导出文件 |

此表是建议分工，不能作为已经完成工作的证明。

## 项目包交接与备份

CAD、排程、物流页面分别使用自身的项目导出/导入。导入创建新副本；签认需重新完成。记录源文件哈希、单位、参数、版本号、处理报告、软件提交和已知缺项。不要用不同内容的同名文件替换原图。

岗位会话包保留原附件、角色、交付物与业务会话，导入产生新会话并清除原签认。它不包含新 Rust Agent 页的执行数据库；Agent 执行历史由同一归属下的完整状态备份恢复，不能把岗位会话包称为整个工作台的完整备份。

离开当前电脑前：保存项目，导出项目包，关闭启动器，再备份自己的工程目录和对应状态目录。完整状态备份只用于同一归属下的恢复；不同同事使用业务项目包交接，不复制身份 SQLite、登录口令、模型密钥或活动 Cookie。恢复至不同绝对路径需要建立新实例并导入项目包，不直接改数据库绑定。

验证发布 ZIP：

```powershell
& .venv/Scripts/python.exe scripts/build_unified_release.py --verify <发布包.zip>
```

校验器检查成员路径、大小和 SHA-256；它不证明其他电脑已经能启动，也不证明二进制与源代码相符。正式构建记录应另保存编译命令和源码提交。

## 验收项目

| 场景 | 必须保留的证据 | 边界 |
|---|---|---|
| 招标 → 箱单 → 装柜 → 应答草稿 | 条款原文和位置、箱单来源、实际工具记录、缺项和草稿 | 合成示例必须标注；不能声称已批准投标或订舱 |
| CAD → 建模 → 保存 → 恢复 → 改参 → 撤销 → GLB 重开 | 原图哈希、明确单位和高度/长度、孔洞及尺寸对照 | 用户要求只用图中明确尺寸；缺失时停在待补充 |
| 计划 → 关键线路 → 改参 → 撤销 → 项目包 | 工期、前后依赖、日历和资源来源 | 缺项不自动编造为真实计划 |
| 箱单 → 台账 → 项目包 | 每个字段的页码/单元格、包装数量和尺寸 | 缺逐包装尺寸时不能继续真实装柜验收 |
| 新电脑安装 → 登录 → 导入 → 重开 | 同事、机器环境、包哈希、截图、实际结果 | 同机临时目录或子进程测试不算跨电脑验收 |

仓库中已有真实文件的历史限定验证，详见各领域说明。它们不能替代当前版本的完整真实链路验收。本轮本地盘点发现指定物流图片明确标注为合成样例；指定 CAD 仍缺拉伸长度和实体确认，未生成模型。尚未取得明确尺寸、完整计划或第二台电脑记录时，验收表必须留为待完成。

## 可复跑检查

```powershell
npm run check
npm run check:full
# 指定当前编译产物，启动临时实例做真实 HTTP / 重启 / 隔离回归
& .venv/Scripts/python.exe scripts/test_unified_runtime_http.py --binary workbench/target/debug/civil-workbench.exe
```

普通测试使用离线脚本模型，不访问真实收费模型。提示注入集是合成开发集；通过不能宣称能抵御所有恶意文档或所有模型行为。执行结果以本次测试日志为准。

第二台电脑与真实资料验收可填写[验收记录模板](acceptance/sme-preview-checklist.md)。空项不算通过，填写后的私人业务记录不要回传公共仓库。

## 候选包交付门禁

源码修复并不会更新旧 ZIP。打包前先选定并提交源码，在该干净提交构建 Rust exe，保留构建命令、工具链、退出码及 exe SHA-256。`build_unified_release.py` 现在直接读取该提交的 Git blob，避免 Windows 行尾转换改变分发内容；它仍不代替 exe 构建证明。

```powershell
git rev-parse HEAD
cargo build --release --locked --offline --manifest-path workbench/Cargo.toml --bin civil-workbench
python scripts/build_unified_release.py --version <新的候选版本> --binary workbench/target/release/civil-workbench.exe --output-dir output/release-candidate
python scripts/verify_unified_delivery.py --archive <候选ZIP> --source-root . --expected-commit <事先选定的完整提交号> --extract-dir output/fresh-candidate
# 使用解压包里的脚本和 exe，Python 解释器需已安装 README 中的依赖。
python output/fresh-candidate/scripts/test_unified_runtime_http.py --binary output/fresh-candidate/bin/civil-workbench.exe
```

交付门禁先比对选定提交与 manifest，再核对完整白名单、每个源码文件的 Git 原始字节、生成说明及启动器路径映射。它随后在隔离 Python 子进程中仅从新解压目录导入材料读取器，检查“封面后数据页”、多候选拒绝、显式 `materials` 页兼容及原件未改；检查数据是合成样例，不使用模型。仅重算 manifest 哈希不能绕过源码检查。

验收记录必须同时绑定源码提交、exe 和 ZIP 的 SHA-256，并区分包内读取、真实 HTTP、依赖安装和第二台电脑。`--verify` 仍可在没有 Git 的电脑做包内完整性校验；它本身不能证明源码新旧或 exe 来源。不能运行的检查应明确留空，既有冻结成绩、tag、Latest 和历史资产不得因新候选包而改写。
