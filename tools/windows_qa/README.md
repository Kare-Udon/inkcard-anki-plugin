# 墨卡 Windows x64 验收

将可信来源的 InkCardsQA.zip 完整解压到一个新的、可写的短路径目录。需要 Windows x64 和命令行可用的 uv。首次使用会联网准备 Python 3.13、Anki、aqt 和 Qt，后续复用本目录的 .envs。无需安装插件到日常 Anki。单次只运行一个入口。

| 双击入口 | 用途 |
| --- | --- |
| quick.cmd | 日常排查。检查安装包、Anki 26.11 桌面配对、FSRS 开关、下载、重复评分和 A11 历史冲突 |
| release.cmd | 发布前完整执行下表所有项目，包含快速检查 |
| retry.cmd | 复跑本目录最近一次有效执行的失败组。变更候选包或测试后需重新打包，重新全测 |

双击后自动打开 HTML 报告。点击表格项目查看日志。每次记录独立保存在 reports 下的时间戳目录，含 report.html、report.json 和各组日志。latest.json 指向最近一次有效执行的结果。环境准备失败时先查看对应日志中的 uv 输出。日志可能包含本机路径，外发前请脱敏。

只有同一候选包的完整 release 报告全部 PASS 才算 Windows 自动化验收通过。单项测试标记为 targeted。失败、超时或跳过都不能放行。命令行返回 0 表示所选任务全部通过，1 表示验收失败，2 表示缺少 uv、参数错误或没有可执行的项目。启动运行环境失败时 uv 也可能直接返回非零。

## 快速定位

在解压目录打开 PowerShell 执行。去掉 --no-pause 即可保留窗口并打开报告。

```powershell
.\quick.cmd --only a11 --no-pause
.\release.cmd --only desktop --anki 26.9.4 --no-pause
.\release.cmd --only crash --no-pause
.\release.cmd --only scale --no-pause
.\retry.cmd --no-pause
```

| --only | --anki | 实际检查 |
| --- | --- | --- |
| package | 26.11 | 安装包身份、运行时版本、Windows 原生 Pillow、PNG/JPEG/WebP、中文路径、SQLite、网卡枚举 |
| desktop | 26.11、26.9.4、26.9.3、26.8.1 | 从候选包装入独立 aqt 桌面，临时用户配对，空库、关闭 FSRS 的 409 与恢复、HTTP 批量下载、重复提交。前三版重复上传后检查 revlog 只有一条评分，26.8.1 只测读取 |
| a11 | 前三版 | 同步后合法的历史衔接可写回，真实历史漂移被拒绝，跨代与多设备不重复计分 |
| native | 前三版 | 新建 Anki 合成卡库，原生评分、跨日、预设、计数器与重开恢复 |
| routes | 26.11 | 握手兼容、路由、任务状态、快照文件和收据 |
| crash | 26.11 | 在指定写入点核对测试进程 PID 后强制终止，重开检查幂等和冲突保护 |
| scale | 26.11 | 100、1 万、10 万张合成文本卡生成快照，回环 HTTP 分批下载、逐包核对 SHA-256 和重复提交 |

桌面用例使用独立资料目录、随机实例名、回环地址和临时端口。测试不连接 AnkiWeb，不操作日常卡库。规模测试从合成快照输入开始，耗时仅作横向比较。自动测试未覆盖已安装客户端升级、实体阅读器、真实局域网发现、防火墙或界面视觉效果。发布前另用测试资料和测试设备检查配对、同步、离线评分、重连回传及第二次同步无重复评分。

## 给下一个候选版本打包

在插件仓库根目录执行，替换为本次实际产物路径。生成的压缩包含候选插件和白名单测试脚本，供内部验收。不要手动替换 candidate.ankiaddon 或混用不同版本文件。清单用于发现误改，不能鉴别发布者。

```sh
python3.13 tools/windows_qa/bundle.py dist/InkCards-Anki-Bridge-0.4.0-windows-x64.ankiaddon ../diagnostics/InkCardsQA.zip
```

更新受支持的 Anki 版本时同步检查 run.py 的版本矩阵、worker.py 的构建号和各版本写回能力。工具不会发布、推送或更新日常插件。
