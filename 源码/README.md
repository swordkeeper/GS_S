# GS_S 阅读器与增量更新器源码

这是生成 **展示/打开阅读.exe** 的应用代码。独立交接时复制整个 **源码** 文件夹即可。目录内没有正式数据库、历史文章、读者留言或图片包。接手者可以脱离正式 EXE 和数据库进行代码审查、离线测试和演示构建。需要查看项目需求和运维规则时，可另附项目的 **文档** 文件夹。

## 合并阅读版

此次在原阅读器的日期、检索、收藏与讨论基础上加入并排研究。页面模板仍在 [reading.html](src/reading.html)，[study.js](src/study.js) 和 [study.css](src/study.css) 由本地服务合并到页面。研究内容通过同源接口 /api/study 加载，文章、原图与留言始终取自只读数据库。没有研究数据时仍可阅读原文。

给 build.ps1 加上可选的 -StudyPage 参数即可打包已完成的研究。参数指向本人可信的 [逐篇研究.html](../知识节点/01_理解/2026/逐篇研究.html)。例如，在源码目录内按下方步骤准备好 Python 和开发目录后执行以下命令。

```powershell
$studyPage = (Resolve-Path '..\知识节点/01_理解/2026\逐篇研究.html').Path
.\build.ps1 -Python $pythonPath -OutputDirectory (Join-Path $Work 'integrated') -StudyPage $studyPage
```

[export_study.py](export_study.py) 仅提取研究字段、行情、章节和导读。文章正文、留言、配图均不参与打包。构建后无需携带独立 HTML。下一轮研究更新后需重新构建快照并打包。源码调试可将导出的 study.json 放在调试副本的 reader.py 旁。当前研究导出格式限一个年度且一天一篇研究，扩展时需先把报告内部日期链接改为唯一文章标识。不要把正式数据库与研究快照混入独立分发的测试源码。

## 从哪里读起

| 想了解的部分 | 源文件与阅读顺序 |
| --- | --- |
| 启动和参数 | [launch.py](src/launch.py) → [reader.py](src/reader.py) 的 `main()`。同一个 EXE 负责阅读和更新，更新入口只是传入 `--update`。 |
| 页面和本地服务 | [reading.html](src/reading.html) 的 `init`、`openPost`、`renderArticle`、`renderComments`，对应 [reader.py](src/reader.py) 的 `Handler.route`、`get_post`、`image`。 |
| 增量写入 | [increment.py](src/increment.py) 的 `run → archive → collect → prepare → persist`。先识别收录范围，再组装内容，每篇一个事务。 |
| 目录和留言 | [wxnav.py](src/wxnav.py) 负责翻页、等待、折叠回复和关标签，[wxdata.py](src/wxdata.py) 负责文章标识、日期和留言标签。 |
| 微信界面 | [WeChatReader.cs](src/components/WeChatReader.cs) 负责 Windows UI Automation，[ImageCapture.cs](src/components/ImageCapture.cs) 负责图像区域识别和截图。两个文件一起编译成内置组件。 |
| 图片与数据 | [wximages.py](src/wximages.py) 获取图片，[assets.py](src/assets.py) 去重、打包、校验。文章、留言和概览三张表的定义见 [schema.sql](schema.sql)。 |
| 测试和示例 | [test_portable.py](tests/test_portable.py) 提供离线回归，[sample.py](tests/sample.py) 生成虚构测试数据。 |
| 构建及对照 | [build.ps1](build.ps1)、[依赖清单](requirements.txt)、[PyInstaller 钩子](hooks/hook-reader.py)、[更新入口模板](一键更新.cmd.in)、[verify_source.py](verify_source.py)。 |

## 在没有正式库的电脑上运行

适用 Windows x64、PowerShell 7、CPython 3.12 x64。本次验证的解释器为 3.12.14。构建 EXE 还需要 Windows 的 .NET Framework 64 位编译器和 WPF UI Automation 引用。只运行离线测试不要求微信或 C# 编译器。

在 **源码** 目录打开 PowerShell。以下示例使用 Python 启动器。没有 `py` 命令时，直接给 `$pythonPath` 赋值为已安装的 Python 3.12 解释器完整路径。

```powershell
$ErrorActionPreference = 'Stop'
$pythonPath = & py -3.12 -c "import sys; print(sys.executable)"
$Work = Join-Path ([IO.Path]::GetTempPath()) ('GS_S-dev-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $Work | Out-Null
$env:PYTHONUTF8 = '1'
$env:PYTHONPATH = Join-Path $Work 'tools'
& $pythonPath -m pip install --only-binary=:all: --target $env:PYTHONPATH -r .\requirements.txt
if ($LASTEXITCODE) { throw '安装开发依赖失败' }
& $pythonPath -B -m unittest discover -s .\tests -v
if ($LASTEXITCODE) { throw '离线测试失败' }
```

测试使用临时 SQLite 文件和模拟微信列表，覆盖跨三页新增 24 篇、重复执行、留言补录、回复缩进、检索、配图读取、缺图重试、写入回滚和拒绝覆盖已有数据库。

### 从源码直接看网页

继续在同一窗口执行。先将程序文件复制到独立调试目录，因为源码模式默认从 `reader.py` 所在目录读取数据库。

```powershell
$Preview = Join-Path $Work 'preview'
Copy-Item -LiteralPath .\src -Destination $Preview -Recurse
& $pythonPath -B .\tests\sample.py $Preview
if ($LASTEXITCODE) { throw '演示数据生成失败' }
& $pythonPath -B "$Preview\launch.py" --serve-only --port 18764
```

打开 [本机演示页](http://127.0.0.1:18764/)，应看到两篇模拟文章。演示图使用纯色色块，原文按钮留在本地。按 Ctrl+C 结束。此方式无需编译微信组件，调试网页时修改预览副本后记得将改动同步回源码。

### 构建 Windows 单文件程序

```powershell
$Output = Join-Path $Work 'release'
& .\build.ps1 -Python $pythonPath -OutputDirectory $Output -Demo
```

- 输出目录须为新目录。默认不传 `-OutputDirectory` 时自动选择新的系统临时目录。每次构建前自动运行离线测试。
- `-Demo` 会生成两个运行入口及只含虚构数据的 `candidate\GS_S.sqlite3`，并执行 `--status` 和 `--check`。**不要用演示库替换正式库，也不要在演示目录运行微信更新。**
- 不传 `-Demo` 时只生成程序及更新入口。验证正式数据兼容性时，将另行准备的数据库副本放入 candidate，再运行核验。构建脚本不会读取或覆盖正式库。
- 如需在源码模式下测试微信组件，构建后把输出目录下的 `WeChatReader.exe` 复制到独立调试目录的 `launch.py` 旁边。真实更新会操作微信并写入同目录数据库，应使用独立的真实资料副本且先确认目标公众号。
- `reader.py` 文件开头有一条早期 `--build` 的旧注释，为保留原件没有改动。当前参数以 `--help` 为准，重新打包用 `build.ps1`。

## 来源和一致性

- 初版从项目正式版 EXE 逐字节取出 6 个 Python 业务模块、1 个 HTML 文件、2 个 C# 源文件。保留原编码和换行方式。更新入口模板与根目录 CMD 字节相同。
- `launch.py` 按构建时的入口恢复，已比对 Python 3.12 的启动指令、常量、名称和异常表。构建脚本、钩子、测试及示例工具为交接整理，`schema.sql` 仅含正式库表结构和索引。
- 这份代码覆盖当前阅读和增量更新功能。合并版已在初版基础上修改页面、服务、构建脚本和离线测试。早期整理历史数据的一次性工具不属于当前程序。只执行 schema.sql 不会生成可更新的正式库，增量器要求已有文章和概览。
- 本项目采用 PyInstaller。每次构建的时间、环境及依赖可能不同，重建后整个 EXE 的哈希可以不同。核对应用源码时，使用以下命令检查可信的项目程序及同目录的 CMD。

```powershell
# 完整项目中，从「源码」目录比对正式程序
& $pythonPath -B .\verify_source.py '..\展示\打开阅读.exe'
# 独立交接时可改为比对自己生成的程序
& $pythonPath -B .\verify_source.py "$Output\candidate\打开阅读.exe"
```

核对工具会读取程序包内的 Python 启动对象，只应用于可信构建。它不验证第三方依赖或编译器的来源，也不要求整个二进制文件相同。后续新增业务模块时，请同时检查打包钩子、核对清单、测试和文档。
