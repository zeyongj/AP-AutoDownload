# AP AutoDownload · 应付账款邮件本地只读试用 0.1

[English](#english) · [中文](#中文)

A local, read-only trial tool for an accounts payable mailbox. It classifies vendor emails, splits invoices and builds one PDF per invoice, with the related quote, service order and the original email body. Everything runs on your own computer.

一款在本机运行的应付账款邮件只读试用程序。它对供应商来信分类、按票拆分，并为每张发票生成一份 PDF，附上相关报价单、工单和原邮件正文。所有处理都在本机完成。

---

## English

### What it does

| Email content | What the program does |
| --- | --- |
| Invoice | One PDF per invoice, starting with the invoice pages |
| Invoice + quote + service order | Links the supporting documents only when the email or documents name the invoice clearly |
| Several invoices in one email | One PDF per invoice, each with the full email body at the end |
| Statement / payment inquiry | Shown as a classification only. This version never forwards anything |
| Damaged, encrypted or unclear attachments | Held for review; nothing is generated until a person decides |
| Same email or invoice again | Recognized from the local ledger; no duplicate PDF |
| Change of bank details wording | Flagged for verification through an independent channel |
| Flyers, notices, voice messages | Classified and logged |

This version does **not** post, pay, send mail, forward, move, delete or mark emails as read.

### Interface language (中文 / English)

The web interface works in Chinese and English.

- The first time it opens, it follows your browser or system language (Chinese if it starts with `zh`, otherwise English).
- Click **EN** / **中文** at the top right to switch. The choice is remembered on this computer.
- Program messages (warnings, review notes, history) switch too. Email content, file names and invoice data are never translated.
- The console follows the system language. Override it with `python app.py --lang en` (or `zh`), or set `AP_LANG=en`.

### Start on a Mac

1. In Finder, open the program folder and double-click `启动只读试用.command` ("start read-only trial"). Keep the Terminal window open. If the browser does not open, paste the full local link shown in Terminal into a browser on this computer. Do not share that link: it carries a temporary session key.
2. Click **Run samples** first. You should see 6 emails, 2 PDFs and 1 email that needs review. All samples are fictional.
3. To process your own email, click **Choose local email** or drag in `.eml` files: 1 to 50 per batch, up to 32 MiB each. Run one instance on one computer at a time. Save `.msg` files as original EML first with an approved app.
4. **Create trial PDFs** is on by default. Only invoices with no warnings, clear attachments and all required fields are generated automatically. You can turn it off to see the suggested split only.
5. In **Review**, check the headers, body, original attachment pages and page order. Use **Check and generate** to edit fields, or **Specify one invoice by hand** for unknown layouts. Page numbers are counted across the whole email. Example: pages 1 and 2 are the front and back of the first invoice, 4 is a quote and 5 a service order: enter invoice pages `1,2` and supporting pages `4,5`. The email body is added automatically.
6. If the invoice is written in the email body, clear the invoice page numbers and paste the continuous invoice block into the body box.
7. Click **Exit** at the top when done. Closing the tab alone does not stop the background process right away; it stops after about 60 idle minutes.

On Windows 11, double-click `启动只读试用.bat`. Windows has not been tested on a real machine yet.

### Local data and output

- PDFs go to the `试用PDF` ("trial PDF") folder next to the program folder by default. Keep it, and the ledger, on a local disk that only authorized people can reach, and check it is not synced to a cloud drive.
- File names: invoice date, property or buyer, vendor, invoice number, currency, amount, short key, version, for example `20261210_Harbour-Court-P017_Northline-Mechanical_NM-1048_CAD_1260.00_2157e927_R01.pdf`.
- `.state/history.sqlite3` is the permanent ledger (digests, actions, paths, fingerprints). It does not store full email text or attachments. Do not delete it to "fix" duplicates.
- Each PDF contains the invoice pages, then the quote and service order, then the email body. Attachment pages are rendered as images so active content is not carried over.
- OCR: Apple Vision on macOS (compiled by the launcher when developer tools exist); `tesseract` on Windows if installed (`AP_OCR_LANG`, default `eng`). Scanned results always need a person to check.

### Expected results for the six samples

| Input | Expected |
| --- | --- |
| example.eml | NM-1048: original pages 1 and 2, supporting pages 4 and 5, then the email, 5 pages. NM-1049: original page 3, supporting page 4, then the email, 3 pages |
| 2-oak.eml | Recognized as both a statement and a payment inquiry; nothing forwarded |
| 3-coast.eml | Attachment is damaged on purpose; needs review, no PDF |
| 4-garden.eml | HTML flyer; its external links are not opened |
| 5-bay.eml | Chinese payment inquiry; no mail sent |
| 6-office.eml | Chinese notice; no invoice generated |

Running again adds no PDFs. Passing the samples proves only these cases, not accuracy on real vendors.

### Microsoft 365 (later)

When IT has registered a desktop app, open **Microsoft 365**, enter the tenant ID and client ID, and sign in. The program reads only the latest 50 emails in the signed-in user's own inbox, using the delegated `Mail.Read` permission. No password, secret or token is stored. See [IT-Graph.md](IT-Graph.md) for the registration request. This path has only been tested with simulated responses.

### Run the tests

Requires Python 3.12 and the packages in `requirements.txt`.

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -B -m unittest -q
```

On Windows PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -B -m unittest -q
```

67 tests: analysis, PDF building, ledger, Microsoft Graph reader, and the Chinese/English interface. In company environments, install from an approved offline package folder with `--no-index --find-links <folder>`.

Other options: `python app.py --out "<folder>"`, `python app.py --sample` (run the samples without the web page), `python app.py --no-browser`, `AP_FONT=<path to a TrueType font>` for characters missing from the default font.

### Files

| File | Purpose |
| --- | --- |
| `app.py` | Local web server (127.0.0.1 only) and command line |
| `ui.html` | Web interface, Chinese and English |
| `i18n.py` | Chinese/English messages for the interface and console |
| `documents.py` | Email parsing, attachments, OCR, PDF building |
| `analyze.py` | Classification, invoice grouping, quote and service order matching |
| `store.py`, `ledger.py` | Processing, duplicate checks and the SQLite ledger |
| `graph_reader.py` | Read-only Microsoft Graph source |
| `worker.py` | One limited conversion job per process |
| `ocr.m` | macOS Vision OCR helper |
| `example.eml`, `examples/` | Six fictional sample emails |
| `test_*.py` | Tests |

### Limits

Accepted only on fictional samples. Real vendor layouts, Microsoft 365 sign-in and Windows still need testing. Complex HTML, Office attachments and encrypted files may need manual handling. For the first real batch, turn off **Create trial PDFs**, review the suggestions, then generate invoices one by one.

### License

MIT License. See [LICENSE](LICENSE). The sample emails and PDFs are fictional demo data.

---

## 中文

### 功能

| 邮件内容 | 程序处理 |
| --- | --- |
| 发票 | 每张发票生成一份 PDF，以发票页开头 |
| 发票 + 报价 + 工单 | 只有邮件或文件明确指向该发票时才关联支持文件 |
| 一封邮件多张发票 | 每张发票一份 PDF，末尾都附完整邮件正文 |
| 对账单 / 付款查询 | 只显示分类结果，本版本不会转发 |
| 损坏、加密或归属不明的附件 | 进入待复核，在人工决定前不生成 |
| 重复邮件或重复发票 | 依据本机台账识别，不重复生成 PDF |
| 涉及收款账户变更的表述 | 提示通过独立渠道核实 |
| 宣传单、通知、语音留言 | 分类并记录 |

本版本不提供过账、付款、真实发信、自动转发、移动、删除、标记已读等功能。

### 界面语言（中文 / English）

网页界面支持中文和英文。

- 首次打开时跟随浏览器或系统语言（以 `zh` 开头为中文，否则为英文）。
- 点右上角 **EN** / **中文** 切换，本机会记住选择。
- 程序提示（警告、复核说明、处理记录）一起切换。邮件内容、文件名和票据数据不会被翻译。
- 终端提示跟随系统语言，可用 `python app.py --lang zh`（或 `en`）指定，也可设置 `AP_LANG=zh`。

### 在 Mac 启动

1. 在 Finder 中打开程序文件夹，双击“启动只读试用.command”。保留终端窗口。若浏览器没有自动打开，把终端显示的完整本地链接粘贴到本机浏览器。不要转发这个带有临时会话凭证的链接。
2. 先点“运行样本”。预期 6 封邮件、2 份 PDF、1 封待复核。样本完全虚构。已验收的同一批次会沿用已有文件。
3. 需要处理自己的邮件时，点“选择本地邮件”或拖入 .eml 文件。每批 1 至 50 封，单封最大 32 MiB。一次只在一台电脑、一个实例运行。请将 .msg 等格式先在获准的本机应用中另存为原始 EML。
4. “生成试用 PDF”默认开启。没有识别警告、归属明确且必要字段完整的发票才会自动生成。可先关闭这个选项，只看分票建议。切换设置不会重跑曾经处理过的邮件。
5. 在“复核工作台”核对邮件头、正文、附件原页与页序。点击“核对与生成”编辑字段，或用“手动指定一张发票”处理未知版式。使用全信统一页码。若 1、2 是第一张发票的正反页，4 是报价，5 是工单，发票填 1,2，支持页填 4,5。正文会自动附上。明确共用的支持页可以被多张发票引用。
6. 如果发票直接写在正文内，清空发票原页编号，把原文的连续发票区块复制进“正文发票”框。程序先输出该区块，最后保留邮件头和完整文字。不得用一句普通附言替代缺失的发票。
7. 完成后点击页顶“退出”。仅关网页不会立即关闭后台进程。本机进程闲置约 60 分钟后退出。正常退出会清理临时原信与附件。强制结束或断电可能留下操作系统临时文件。

Windows 11 Enterprise 上双击“启动只读试用.bat”。Windows 尚未实机验收。

### 本地数据与输出

- 默认输出为程序文件夹同级的“试用PDF”目录。点“打开文件夹”可直接查看。目录及台账应放在仅授权人员可访问的本机磁盘。请核实该目录未被云盘同步。程序不控制操作系统的同步、备份、默认浏览器插件及设备策略。
- 文件名按开票日、物业或购方、供应商、票号、币种、金额、业务键短摘要、版本排列。无法判断的非关键字段可能显示 NO-DATE、XXX、NA。发票号中的前导零保留。PDF 名称含业务信息。
- .state/history.sqlite3 是持久台账，保留原信摘要、处理动作、归档路径、文件指纹、页码及状态。不会将完整原文和附件存入台账。不要删除或重置 .state 来解决重复问题。需连同 PDF 一并保护和备份。程序未自行加密磁盘，使用组织批准的受限位置和设备加密。
- 跨信防重使用购方、供应商、票号及附件和页次证据。字节相同的原信跳过自动分析。重发旧票会保留独立的邮件记录，证据一致时关联原文件，内容冲突暂停。重新扫描、不同法人简称等近似重发仍可能需要人工核查。
- 程序不会覆盖现有文件，不会在重启后自动重跑暂停项。出现错误可点“暂缓此信”。修复后重新导入原信，点“重新分析”，检查后对单票选择“核对与生成”。原件本身损坏或加密时请提供完整、经授权可读的替换件。成品丢失或被修改时请先核查原归档记录。同号更正版在本版仅提示冲突，不能自动覆盖或生成新版本。
- PDF 先按顺序放入发票原页、报价、工单，再附邮件正文。输入附件按页渲染成图像，防止将源附件的活动内容带入成品。原附件的数字签名、交互表单和文字可选性不会保留。邮件正文用可选文字重新排版，优先用纯文本，HTML 仅提取文字，不加载外链图片，复杂表格、签名和内嵌图片可能无法完整还原。遇到缺字或关键资料缺失应核对原信并等候补件。
- 支持文本 PDF、常见单帧图片。Mac 有本地开发工具时启动器会编译 Apple Vision 识别助手。Windows 如已有可用的 tesseract 命令则调用该本机程序，缺省语言 eng，可设置 AP_OCR_LANG。识别扫描件时仍需人工确认。语音仅分类，不转写。嵌套邮件、口令保护、超限、Office 附件等交人工处理。每封上限 60 个附件、80 张源页，有转换时间和尺寸上限。

### 六封样本的验收结果

| 输入 | 预期 |
| --- | --- |
| example.eml | NM-1048 为第 1、2 原页和第 4、5 支持页，再加原信，共 5 页。NM-1049 为第 3 原页、第 4 支持页和原信，共 3 页 |
| 2-oak.eml | 同时识别对账单与付款查询，不转发 |
| 3-coast.eml | 附件故意损坏，需复核，不产生 PDF |
| 4-garden.eml | HTML 宣传单，不访问其中的外链 |
| 5-bay.eml | 中文付款查询，不发信 |
| 6-office.eml | 中文通知，不生成人工票据 |

重复运行不增加 PDF。样本通过仅证明以上测试情形，不能推断真实供应商的识别准确率。首批真实来信建议先检查全部分票建议、税额、物业归属和正文完整性。

### 稍后接入 Microsoft 365

等公司 IT 完成注册后，打开“Microsoft 365”，在本机填租户 ID 和客户端 ID。确认后再点“登录 Microsoft 并读取本批”，在 Microsoft 页面完成组织登录和 MFA。每次仅针对当前登录者的收件箱，按收到时间取最近 50 封，跳过项也计入配额。不会读取共享邮箱和子文件夹。不会后台定时读取或自动续登。

只读能力由当前程序和组织应用注册共同限定。Mail.Read 授权范围比 50 封宽，50 封限制由应用代码执行。未连接真实租户测试。注册说明见 [IT-Graph.md](IT-Graph.md)。无需把密码、验证码、密钥、访问令牌或邮件内容交给开发者。

### 运行测试

需 Python 3.12 及 requirements.txt 中的依赖。公司设备请由 IT 使用批准的离线 Python 包目录（`--no-index --find-links <目录>`）准备虚拟环境。

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -B -m unittest -q
```

Windows PowerShell：

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -B -m unittest -q
```

共 67 项测试，覆盖分析、PDF 装订、台账、Microsoft Graph 读取以及中英文界面。

使用支持硬链接的本地磁盘，如 APFS 或 NTFS。高级选项：`python app.py --out "指定目录"`；`python app.py --sample` 单独运行虚构样本；`python app.py --no-browser` 只显示本机地址；`AP_FONT` 可指定支持正文字符的本地 TrueType 字体。

### 文件

| 文件 | 用途 |
| --- | --- |
| `app.py` | 本机网页服务（仅 127.0.0.1）和命令行 |
| `ui.html` | 网页界面，中英文 |
| `i18n.py` | 界面和终端的中英文提示 |
| `documents.py` | 邮件解析、附件、OCR、PDF 装订 |
| `analyze.py` | 分类、分票、报价和工单匹配 |
| `store.py`、`ledger.py` | 处理流程、防重和 SQLite 台账 |
| `graph_reader.py` | 只读 Microsoft Graph 来源 |
| `worker.py` | 每个进程一个受限转换任务 |
| `ocr.m` | macOS Vision OCR 助手 |
| `example.eml`、`examples/` | 六封虚构样本邮件 |
| `test_*.py` | 测试 |

### 限制

仅在虚构样本上验收。真实供应商版式、Microsoft 365 登录和 Windows 仍需测试。复杂 HTML、Office 附件和加密文件可能需要人工处理。首批真实邮件建议先关闭“生成试用 PDF”，核对建议后再逐张生成。

### 许可

采用 MIT 许可证，详见 [LICENSE](LICENSE)。样本邮件和 PDF 均为虚构演示数据。
