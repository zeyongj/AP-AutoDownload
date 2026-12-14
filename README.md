<a id="readme-top"></a>

<!-- PROJECT SHIELDS -->
<div align="center">

[![License: MIT][license-shield]][license-url]
[![Python 3.12][python-shield]][python-url]
[![Tests: 67 passing][tests-shield]][tests-url]
[![Platform][platform-shield]](#en-getting-started)
[![UI: 中文 | English][ui-shield]](#en-language)
[![Read-only][readonly-shield]](#en-about)

</div>

<!-- PROJECT HEADER -->
<br />
<div align="center">
  <h1 align="center">AP AutoDownload</h1>

  <p align="center">
    A local, read-only trial tool that turns accounts payable emails into one PDF per invoice.
    <br />
    本机运行的应付账款邮件只读试用工具，为每张发票生成一份 PDF。
    <br />
    <br />
    <a href="#en"><strong>English</strong></a>
    &middot;
    <a href="#zh"><strong>中文</strong></a>
    <br />
    <br />
    <a href="https://github.com/zeyongj/AP-AutoDownload/issues/new?labels=bug">Report Bug · 报告问题</a>
    &middot;
    <a href="https://github.com/zeyongj/AP-AutoDownload/issues/new?labels=enhancement">Request Feature · 功能建议</a>
  </p>
</div>

---

<a id="en"></a>

## English

<details open>
  <summary>Table of Contents</summary>
  <ol>
    <li>
      <a href="#en-about">About The Project</a>
      <ul>
        <li><a href="#en-built-with">Built With</a></li>
      </ul>
    </li>
    <li>
      <a href="#en-getting-started">Getting Started</a>
      <ul>
        <li><a href="#en-prerequisites">Prerequisites</a></li>
        <li><a href="#en-installation">Installation</a></li>
      </ul>
    </li>
    <li>
      <a href="#en-usage">Usage</a>
      <ul>
        <li><a href="#en-language">Interface language</a></li>
        <li><a href="#en-data">Local data and output</a></li>
        <li><a href="#en-m365">Microsoft 365 (later)</a></li>
        <li><a href="#en-options">Advanced options</a></li>
      </ul>
    </li>
    <li><a href="#en-tests">Running the tests</a></li>
    <li><a href="#en-samples">Expected results for the six samples</a></li>
    <li><a href="#en-files">Project files</a></li>
    <li><a href="#en-roadmap">Roadmap and limits</a></li>
    <li><a href="#en-license">License</a></li>
    <li><a href="#en-contact">Contact</a></li>
    <li><a href="#en-ack">Acknowledgments</a></li>
  </ol>
</details>

<a id="en-about"></a>
### About The Project

AP AutoDownload is a local, read-only trial tool for an accounts payable mailbox. It classifies vendor emails, splits invoices and builds one PDF per invoice, with the related quote, service order and the original email body. Everything runs on your own computer, through a small web page served only on `127.0.0.1`.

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

> [!IMPORTANT]
> This version does **not** post, pay, send mail, forward, move, delete or mark emails as read.

<p align="right">(<a href="#readme-top">back to top</a>)</p>

<a id="en-built-with"></a>
#### Built With

* [![Python][python-badge]][python-url]
* [![SQLite][sqlite-badge]][sqlite-url]
* [![pypdf][pypdf-badge]][pypdf-url] [![pypdfium2][pypdfium2-badge]][pypdfium2-url] [![ReportLab][reportlab-badge]][reportlab-url] [![Pillow][pillow-badge]][pillow-url]
* [![Microsoft Graph][graph-badge]][graph-url] (read-only, delegated `Mail.Read`)
* [![Apple Vision][vision-badge]][vision-url] (OCR on macOS) · Tesseract (optional OCR on Windows)

<p align="right">(<a href="#readme-top">back to top</a>)</p>

<a id="en-getting-started"></a>
### Getting Started

<a id="en-prerequisites"></a>
#### Prerequisites

* **Python 3.12** with the packages in `requirements.txt`: Pillow, pypdf, pypdfium2 and reportlab.
* **macOS** (tested) or **Windows 11** (not yet tested on a real machine).
* Optional OCR: Apple's developer tools on a Mac (the launcher compiles the Vision helper), or a `tesseract` command on Windows.
* A local disk that supports hard links, such as APFS or NTFS.

<a id="en-installation"></a>
#### Installation

1. Get the code: clone the repository, or download and unzip the whole package on your computer.
   ```sh
   git clone https://github.com/zeyongj/AP-AutoDownload.git
   cd AP-AutoDownload
   ```
2. Create a virtual environment named `.venv` inside the program folder and install the packages. The launchers look there first.
   ```sh
   python3.12 -m venv .venv
   .venv/bin/python -m pip install -r requirements.txt
   ```
   On Windows PowerShell:
   ```powershell
   py -3.12 -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   ```
3. On company devices, IT should prepare the environment from an approved offline package folder with `--no-index --find-links <folder>`. The program itself never installs packages from the internet.

<p align="right">(<a href="#readme-top">back to top</a>)</p>

<a id="en-usage"></a>
### Usage

1. **Start it.** On a Mac, open the program folder in Finder and double-click `启动只读试用.command` ("start read-only trial"). On Windows 11, double-click `启动只读试用.bat`. Keep the Terminal window open. If the browser does not open, paste the full local link shown in Terminal into a browser on this computer. Do not share that link: it carries a temporary session key.
2. **Run the samples.** Click **Run samples** first. You should see 6 emails, 2 PDFs and 1 email that needs review. All samples are fictional. A batch that was already accepted reuses its existing files.
3. **Load your own email.** Click **Choose local email** or drag in `.eml` files: 1 to 50 per batch, up to 32 MiB each. Run one instance on one computer at a time. Save `.msg` and other formats as original EML first with an approved app on this computer.
4. **Generate PDFs.** **Create trial PDFs** is on by default. Only invoices with no recognition warnings, clear attachments and all required fields are generated automatically. Turn it off to see the suggested split only. Changing the setting does not re-run emails that were already processed.
5. **Review.** In **Review**, check the headers, body, original attachment pages and page order. Use **Check and generate** to edit fields, or **Specify one invoice by hand** for unknown layouts. Page numbers are counted across the whole email. Example: pages 1 and 2 are the front and back of the first invoice, 4 is a quote and 5 a service order: enter invoice pages `1,2` and supporting pages `4,5`. The email body is added automatically. Supporting pages that clearly belong to several invoices can be used by each of them.
6. **Invoices in the email body.** If the invoice is written in the email body, open **Check and generate**, expand **Open only if the invoice is written in the email body**, clear the invoice page numbers and paste the continuous invoice block there. The program outputs that block first and keeps the headers and full text at the end. A short covering note cannot stand in for a missing invoice.
7. **Exit.** Click **Exit** at the top when done. Closing the tab alone does not stop the background process right away; it stops after about 60 idle minutes. A normal exit cleans up the temporary copies of emails and attachments. A forced stop or power loss may leave operating system temporary files.

<a id="en-language"></a>
#### Interface language (中文 / English)

* The first time it opens, the web page follows your browser or system language (Chinese if it starts with `zh`, otherwise English).
* Click **EN** / **中文** at the top right to switch. The choice is remembered on this computer.
* Program messages (warnings, review notes, history) switch too. Email content, file names and invoice data are never translated.
* The console follows the system language. Override it with `python app.py --lang en` (or `zh`), or set `AP_LANG=en`.

<a id="en-data"></a>
#### Local data and output

* **Output folder.** PDFs go to the `试用PDF` ("trial PDF") folder next to the program folder by default. **Open folder** shows it. Keep it, and the ledger, on a local disk that only authorized people can reach, and check that it is not synced to a cloud drive. The program does not control the operating system's sync, backup, default browser extensions or device policies.
* **File names.** Invoice date, property or buyer, vendor, invoice number, currency, amount, a short business key, version, for example `20261210_Harbour-Court-P017_Northline-Mechanical_NM-1048_CAD_1260.00_2157e927_R01.pdf`. Non-critical fields that cannot be determined may show `NO-DATE`, `XXX` or `NA`. Leading zeros in invoice numbers are kept. PDF names contain business information.
* **Ledger.** `.state/history.sqlite3` is the permanent ledger: email digests, actions, archive paths, file fingerprints, page numbers and status. It does not store full email text or attachments. Do not delete or reset `.state` to "fix" duplicates. Protect and back it up together with the PDFs. The program does not encrypt the disk itself; use an approved restricted location and device encryption.
* **Duplicates.** Checks across emails use the buyer, vendor, invoice number and attachment and page evidence. Emails with identical bytes skip automatic analysis. A resent old invoice keeps its own email record and links to the original file when the evidence matches; conflicting content is paused. Near-duplicates such as rescans or different short company names may still need a manual check.
* **Errors and fixes.** The program never overwrites existing files and does not re-run paused items after a restart. When something goes wrong, click **Hold this email**. After fixing it, import the original email again, click **Re-analyze**, check, then choose **Check and generate** for the single invoice. If the original itself is damaged or encrypted, supply a complete, authorized, readable replacement. If an output file is missing or changed, check the original archive record first. A corrected invoice with the same number is only flagged as a conflict in this version; it cannot overwrite or create a new version automatically.
* **PDF contents.** Each PDF contains the invoice pages, then the quote and service order, then the email body. Attachment pages are rendered as images so active content is not carried over; digital signatures, interactive forms and text selection from the source are not kept. The email body is re-typeset as selectable text, preferring plain text; HTML is reduced to text and external images are never loaded, so complex tables, signatures and inline images may not be fully reproduced. If characters are missing or key information is absent, check the original email and wait for the vendor to send it.
* **Supported input and OCR.** Text PDFs and common single-frame images. On macOS the launcher compiles an Apple Vision OCR helper when developer tools exist. On Windows an installed `tesseract` command is used (`AP_OCR_LANG`, default `eng`). Scanned results always need a person to check. Voice messages are classified, not transcribed. Nested emails, password protection, oversized items and Office attachments go to manual handling. Each email is limited to 60 attachments and 80 source pages, with conversion time and size limits.

<a id="en-m365"></a>
#### Microsoft 365 (later)

When IT has registered a desktop app, open **Microsoft 365**, enter the tenant ID and client ID on this computer, confirm, then click **Sign in to Microsoft and read this batch** and finish the organization sign-in and MFA on Microsoft's page. Each run reads only the signed-in user's own inbox: the latest 50 emails by received time, with skipped items counting toward the 50. Shared mailboxes and subfolders are not read. There is no background polling or automatic re-sign-in. No password, secret or token is stored.

Read-only behaviour comes from both this program and the organization's app registration. The `Mail.Read` permission is broader than 50 emails; the 50-email limit is enforced by the app's code. This path has only been tested with simulated responses, not a real tenant. See [IT-Graph.md](IT-Graph.md) for the registration request. Never give the developer passwords, codes, keys, access tokens or email content.

<a id="en-options"></a>
#### Advanced options

* `python app.py --out "<folder>"` sets the output folder.
* `python app.py --sample` runs the fictional samples without the web page.
* `python app.py --no-browser` only prints the local address.
* `AP_FONT=<path to a TrueType font>` sets a local font for characters missing from the default font.

<p align="right">(<a href="#readme-top">back to top</a>)</p>

<a id="en-tests"></a>
### Running the tests

```sh
.venv/bin/python -B -m unittest -q
```

On Windows PowerShell:

```powershell
.\.venv\Scripts\python.exe -B -m unittest -q
```

67 tests cover analysis, PDF building, the ledger, the Microsoft Graph reader, and the Chinese/English interface.

<a id="en-samples"></a>
### Expected results for the six samples

| Input | Expected |
| --- | --- |
| `example.eml` | NM-1048: original pages 1 and 2, supporting pages 4 and 5, then the email, 5 pages. NM-1049: original page 3, supporting page 4, then the email, 3 pages |
| `2-oak.eml` | Recognized as both a statement and a payment inquiry; nothing forwarded |
| `3-coast.eml` | Attachment is damaged on purpose; needs review, no PDF |
| `4-garden.eml` | HTML flyer; its external links are not opened |
| `5-bay.eml` | Chinese payment inquiry; no mail sent |
| `6-office.eml` | Chinese notice; no invoice generated |

Running again adds no PDFs. Passing the samples proves only these cases, not recognition accuracy on real vendors. For the first real emails, check every suggested split, the tax amounts, the property and the completeness of the body.

<a id="en-files"></a>
### Project files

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
| `启动只读试用.command`, `启动只读试用.bat` | Launchers for macOS and Windows |
| `IT-Graph.md` | Microsoft 365 app registration request for IT |
| `example.eml`, `examples/` | Six fictional sample emails |
| `test_*.py` | Tests |

<p align="right">(<a href="#readme-top">back to top</a>)</p>

<a id="en-roadmap"></a>
### Roadmap and limits

- [x] One PDF per invoice with quote, service order and email body
- [x] Local ledger with duplicate checks
- [x] Chinese/English interface
- [x] Accepted on the six fictional samples
- [ ] Test with real vendor layouts
- [ ] Test Microsoft 365 sign-in with a real tenant
- [ ] Test Windows on a real machine
- [ ] Handle complex HTML, Office attachments and encrypted files without manual steps
- [ ] Create new versions for corrected invoices with the same number

For the first real batch, turn off **Create trial PDFs**, review the suggestions, then generate invoices one by one.

<a id="en-license"></a>
### License

Distributed under the MIT License. See [`LICENSE`](LICENSE) for details. The sample emails and PDFs are fictional demo data.

<a id="en-contact"></a>
### Contact

Zeyong Jin · [@zeyongj](https://github.com/zeyongj)

Project link: [https://github.com/zeyongj/AP-AutoDownload](https://github.com/zeyongj/AP-AutoDownload)

<a id="en-ack"></a>
### Acknowledgments

* [Best-README-Template](https://github.com/othneildrew/Best-README-Template) for the layout of this README
* [Shields.io](https://shields.io) for the badges
* [pypdf](https://github.com/py-pdf/pypdf), [pypdfium2](https://github.com/pypdfium2-team/pypdfium2), [ReportLab](https://www.reportlab.com/) and [Pillow](https://python-pillow.org/)

<p align="right">(<a href="#readme-top">back to top</a>)</p>

---

<a id="zh"></a>

## 中文

<details open>
  <summary>目录</summary>
  <ol>
    <li>
      <a href="#zh-about">关于项目</a>
      <ul>
        <li><a href="#zh-built-with">技术栈</a></li>
      </ul>
    </li>
    <li>
      <a href="#zh-getting-started">快速开始</a>
      <ul>
        <li><a href="#zh-prerequisites">环境要求</a></li>
        <li><a href="#zh-installation">安装</a></li>
      </ul>
    </li>
    <li>
      <a href="#zh-usage">使用方法</a>
      <ul>
        <li><a href="#zh-language">界面语言</a></li>
        <li><a href="#zh-data">本地数据与输出</a></li>
        <li><a href="#zh-m365">稍后接入 Microsoft 365</a></li>
        <li><a href="#zh-options">高级选项</a></li>
      </ul>
    </li>
    <li><a href="#zh-tests">运行测试</a></li>
    <li><a href="#zh-samples">六封样本的验收结果</a></li>
    <li><a href="#zh-files">项目文件</a></li>
    <li><a href="#zh-roadmap">路线图与限制</a></li>
    <li><a href="#zh-license">许可</a></li>
    <li><a href="#zh-contact">联系方式</a></li>
    <li><a href="#zh-ack">致谢</a></li>
  </ol>
</details>

<a id="zh-about"></a>
### 关于项目

AP AutoDownload 是一款在本机运行的应付账款邮件只读试用程序。它对供应商来信分类、按票拆分，并为每张发票生成一份 PDF，附上相关报价单、工单和原邮件正文。所有处理都在本机完成，界面是一个只在 `127.0.0.1` 上提供的小网页。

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

> [!IMPORTANT]
> 本版本**不提供**过账、付款、真实发信、自动转发、移动、删除、标记已读等功能。

<p align="right">(<a href="#readme-top">回到顶部</a>)</p>

<a id="zh-built-with"></a>
#### 技术栈

* [![Python][python-badge]][python-url]
* [![SQLite][sqlite-badge]][sqlite-url]
* [![pypdf][pypdf-badge]][pypdf-url] [![pypdfium2][pypdfium2-badge]][pypdfium2-url] [![ReportLab][reportlab-badge]][reportlab-url] [![Pillow][pillow-badge]][pillow-url]
* [![Microsoft Graph][graph-badge]][graph-url]（只读，委托权限 `Mail.Read`）
* [![Apple Vision][vision-badge]][vision-url]（macOS 文字识别）· Tesseract（Windows 可选文字识别）

<p align="right">(<a href="#readme-top">回到顶部</a>)</p>

<a id="zh-getting-started"></a>
### 快速开始

<a id="zh-prerequisites"></a>
#### 环境要求

* **Python 3.12**，以及 `requirements.txt` 中的依赖：Pillow、pypdf、pypdfium2 和 reportlab。
* **macOS**（已测试）或 **Windows 11**（尚未实机验收）。
* 可选文字识别：Mac 上有本地开发工具时，启动器会编译 Vision 识别助手；Windows 上需有 `tesseract` 命令。
* 支持硬链接的本地磁盘，如 APFS 或 NTFS。

<a id="zh-installation"></a>
#### 安装

1. 获取代码：克隆仓库，或下载整个压缩包并完整解压到本机。
   ```sh
   git clone https://github.com/zeyongj/AP-AutoDownload.git
   cd AP-AutoDownload
   ```
2. 在程序文件夹内建立名为 `.venv` 的虚拟环境并安装依赖，启动器会优先使用它。
   ```sh
   python3.12 -m venv .venv
   .venv/bin/python -m pip install -r requirements.txt
   ```
   Windows PowerShell：
   ```powershell
   py -3.12 -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   ```
3. 公司设备请由 IT 使用批准的离线 Python 包目录（`--no-index --find-links <目录>`）准备虚拟环境。程序本身不会联网安装依赖。

<p align="right">(<a href="#readme-top">回到顶部</a>)</p>

<a id="zh-usage"></a>
### 使用方法

1. **启动。** Mac 上在 Finder 中打开程序文件夹，双击“启动只读试用.command”；Windows 11 上双击“启动只读试用.bat”。保留终端窗口。若浏览器没有自动打开，把终端显示的完整本地链接粘贴到本机浏览器。不要转发这个带有临时会话凭证的链接。
2. **运行样本。** 先点“运行样本”。预期 6 封邮件、2 份 PDF、1 封待复核。样本完全虚构。已验收的同一批次会沿用已有文件。
3. **导入自己的邮件。** 点“选择本地邮件”或拖入 .eml 文件。每批 1 至 50 封，单封最大 32 MiB。一次只在一台电脑、一个实例运行。请将 .msg 等格式先在获准的本机应用中另存为原始 EML。
4. **生成 PDF。** “生成试用 PDF”默认开启。没有识别警告、归属明确且必要字段完整的发票才会自动生成。可先关闭这个选项，只看分票建议。切换设置不会重跑曾经处理过的邮件。
5. **复核。** 在“复核工作台”核对邮件头、正文、附件原页与页序。点击“核对与生成”编辑字段，或用“手动指定一张发票”处理未知版式。使用全信统一页码。若 1、2 是第一张发票的正反页，4 是报价，5 是工单，发票填 `1,2`，支持页填 `4,5`。正文会自动附上。明确共用的支持页可以被多张发票引用。
6. **正文中的发票。** 如果发票直接写在正文内，打开“核对与生成”，展开“仅当发票写在邮件正文时展开”，清空发票原页编号，把原文的连续发票区块粘贴进去。程序先输出该区块，最后保留邮件头和完整文字。不得用一句普通附言替代缺失的发票。
7. **退出。** 完成后点击页顶“退出”。仅关网页不会立即关闭后台进程，本机进程闲置约 60 分钟后退出。正常退出会清理临时原信与附件。强制结束或断电可能留下操作系统临时文件。

<a id="zh-language"></a>
#### 界面语言（中文 / English）

* 首次打开时网页跟随浏览器或系统语言（以 `zh` 开头为中文，否则为英文）。
* 点右上角 **EN** / **中文** 切换，本机会记住选择。
* 程序提示（警告、复核说明、处理记录）一起切换。邮件内容、文件名和票据数据不会被翻译。
* 终端提示跟随系统语言，可用 `python app.py --lang zh`（或 `en`）指定，也可设置 `AP_LANG=zh`。

<a id="zh-data"></a>
#### 本地数据与输出

* **输出目录。** 默认输出为程序文件夹同级的“试用PDF”目录，点“打开文件夹”可直接查看。目录及台账应放在仅授权人员可访问的本机磁盘，并核实该目录未被云盘同步。程序不控制操作系统的同步、备份、默认浏览器插件及设备策略。
* **文件名。** 按开票日、物业或购方、供应商、票号、币种、金额、业务键短摘要、版本排列，例如 `20261210_Harbour-Court-P017_Northline-Mechanical_NM-1048_CAD_1260.00_2157e927_R01.pdf`。无法判断的非关键字段可能显示 `NO-DATE`、`XXX`、`NA`。发票号中的前导零保留。PDF 名称含业务信息。
* **台账。** `.state/history.sqlite3` 是持久台账，保留原信摘要、处理动作、归档路径、文件指纹、页码及状态，不会将完整原文和附件存入台账。不要删除或重置 `.state` 来解决重复问题。需连同 PDF 一并保护和备份。程序未自行加密磁盘，请使用组织批准的受限位置和设备加密。
* **防重。** 跨信防重使用购方、供应商、票号及附件和页次证据。字节相同的原信跳过自动分析。重发旧票会保留独立的邮件记录，证据一致时关联原文件，内容冲突暂停。重新扫描、不同法人简称等近似重发仍可能需要人工核查。
* **出错与修复。** 程序不会覆盖现有文件，不会在重启后自动重跑暂停项。出现错误可点“暂缓此信”。修复后重新导入原信，点“重新分析”，检查后对单票选择“核对与生成”。原件本身损坏或加密时请提供完整、经授权可读的替换件。成品丢失或被修改时请先核查原归档记录。同号更正版在本版仅提示冲突，不能自动覆盖或生成新版本。
* **PDF 内容。** PDF 先按顺序放入发票原页、报价、工单，再附邮件正文。输入附件按页渲染成图像，防止将源附件的活动内容带入成品，原附件的数字签名、交互表单和文字可选性不会保留。邮件正文用可选文字重新排版，优先用纯文本，HTML 仅提取文字，不加载外链图片，复杂表格、签名和内嵌图片可能无法完整还原。遇到缺字或关键资料缺失应核对原信并等候补件。
* **支持的输入与文字识别。** 支持文本 PDF、常见单帧图片。Mac 有本地开发工具时启动器会编译 Apple Vision 识别助手。Windows 如已有可用的 `tesseract` 命令则调用该本机程序，缺省语言 `eng`，可设置 `AP_OCR_LANG`。识别扫描件时仍需人工确认。语音仅分类，不转写。嵌套邮件、口令保护、超限、Office 附件等交人工处理。每封上限 60 个附件、80 张源页，有转换时间和尺寸上限。

<a id="zh-m365"></a>
#### 稍后接入 Microsoft 365

等公司 IT 完成桌面应用注册后，打开“Microsoft 365”，在本机填租户 ID 和客户端 ID。确认后再点“登录 Microsoft 并读取本批”，在 Microsoft 页面完成组织登录和 MFA。每次仅针对当前登录者的收件箱，按收到时间取最近 50 封，跳过项也计入配额。不会读取共享邮箱和子文件夹。不会后台定时读取或自动续登。不保存密码、密钥或令牌。

只读能力由当前程序和组织应用注册共同限定。`Mail.Read` 授权范围比 50 封宽，50 封限制由应用代码执行。这条路径只用模拟响应测试过，未连接真实租户。注册说明见 [IT-Graph.md](IT-Graph.md)。无需把密码、验证码、密钥、访问令牌或邮件内容交给开发者。

<a id="zh-options"></a>
#### 高级选项

* `python app.py --out "指定目录"` 指定输出目录。
* `python app.py --sample` 不开网页，单独运行虚构样本。
* `python app.py --no-browser` 只显示本机地址。
* `AP_FONT=<TrueType 字体路径>` 指定支持正文字符的本地字体。

<p align="right">(<a href="#readme-top">回到顶部</a>)</p>

<a id="zh-tests"></a>
### 运行测试

```sh
.venv/bin/python -B -m unittest -q
```

Windows PowerShell：

```powershell
.\.venv\Scripts\python.exe -B -m unittest -q
```

共 67 项测试，覆盖分析、PDF 装订、台账、Microsoft Graph 读取以及中英文界面。

<a id="zh-samples"></a>
### 六封样本的验收结果

| 输入 | 预期 |
| --- | --- |
| `example.eml` | NM-1048 为第 1、2 原页和第 4、5 支持页，再加原信，共 5 页。NM-1049 为第 3 原页、第 4 支持页和原信，共 3 页 |
| `2-oak.eml` | 同时识别对账单与付款查询，不转发 |
| `3-coast.eml` | 附件故意损坏，需复核，不产生 PDF |
| `4-garden.eml` | HTML 宣传单，不访问其中的外链 |
| `5-bay.eml` | 中文付款查询，不发信 |
| `6-office.eml` | 中文通知，不生成人工票据 |

重复运行不增加 PDF。样本通过仅证明以上测试情形，不能推断真实供应商的识别准确率。首批真实来信建议先检查全部分票建议、税额、物业归属和正文完整性。

<a id="zh-files"></a>
### 项目文件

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
| `启动只读试用.command`、`启动只读试用.bat` | macOS 和 Windows 启动器 |
| `IT-Graph.md` | 给 IT 的 Microsoft 365 应用注册说明 |
| `example.eml`、`examples/` | 六封虚构样本邮件 |
| `test_*.py` | 测试 |

<p align="right">(<a href="#readme-top">回到顶部</a>)</p>

<a id="zh-roadmap"></a>
### 路线图与限制

- [x] 每张发票一份 PDF，附报价、工单和邮件正文
- [x] 本机台账与防重
- [x] 中英文界面
- [x] 六封虚构样本验收通过
- [ ] 用真实供应商版式测试
- [ ] 用真实租户测试 Microsoft 365 登录
- [ ] Windows 实机验收
- [ ] 复杂 HTML、Office 附件和加密文件无需人工处理
- [ ] 同号更正版自动生成新版本

首批真实邮件建议先关闭“生成试用 PDF”，核对建议后再逐张生成。

<a id="zh-license"></a>
### 许可

采用 MIT 许可证发布，详见 [`LICENSE`](LICENSE)。样本邮件和 PDF 均为虚构演示数据。

<a id="zh-contact"></a>
### 联系方式

Zeyong Jin · [@zeyongj](https://github.com/zeyongj)

项目地址：[https://github.com/zeyongj/AP-AutoDownload](https://github.com/zeyongj/AP-AutoDownload)

<a id="zh-ack"></a>
### 致谢

* [Best-README-Template](https://github.com/othneildrew/Best-README-Template)：本 README 的版式参考
* [Shields.io](https://shields.io)：徽章
* [pypdf](https://github.com/py-pdf/pypdf)、[pypdfium2](https://github.com/pypdfium2-team/pypdfium2)、[ReportLab](https://www.reportlab.com/) 和 [Pillow](https://python-pillow.org/)

<p align="right">(<a href="#readme-top">回到顶部</a>)</p>

<!-- MARKDOWN LINKS & IMAGES -->
[license-shield]: https://img.shields.io/badge/license-MIT-green.svg?style=for-the-badge
[license-url]: LICENSE
[python-shield]: https://img.shields.io/badge/python-3.12-3776AB.svg?style=for-the-badge&logo=python&logoColor=white
[tests-shield]: https://img.shields.io/badge/tests-67%20passing-brightgreen.svg?style=for-the-badge
[tests-url]: #en-tests
[platform-shield]: https://img.shields.io/badge/platform-macOS%20%7C%20Windows-lightgrey.svg?style=for-the-badge
[ui-shield]: https://img.shields.io/badge/UI-%E4%B8%AD%E6%96%87%20%7C%20English-orange.svg?style=for-the-badge
[readonly-shield]: https://img.shields.io/badge/mailbox-read--only-blue.svg?style=for-the-badge
[python-badge]: https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white
[python-url]: https://www.python.org/
[sqlite-badge]: https://img.shields.io/badge/SQLite-003B57?style=for-the-badge&logo=sqlite&logoColor=white
[sqlite-url]: https://www.sqlite.org/
[pypdf-badge]: https://img.shields.io/badge/pypdf-4B8BBE?style=for-the-badge
[pypdf-url]: https://github.com/py-pdf/pypdf
[pypdfium2-badge]: https://img.shields.io/badge/pypdfium2-306998?style=for-the-badge
[pypdfium2-url]: https://github.com/pypdfium2-team/pypdfium2
[reportlab-badge]: https://img.shields.io/badge/ReportLab-CC0000?style=for-the-badge
[reportlab-url]: https://www.reportlab.com/
[pillow-badge]: https://img.shields.io/badge/Pillow-2D3E50?style=for-the-badge
[pillow-url]: https://python-pillow.org/
[graph-badge]: https://img.shields.io/badge/Microsoft%20Graph-0078D4?style=for-the-badge&logo=microsoft&logoColor=white
[graph-url]: https://learn.microsoft.com/graph/
[vision-badge]: https://img.shields.io/badge/Apple%20Vision-000000?style=for-the-badge&logo=apple&logoColor=white
[vision-url]: https://developer.apple.com/documentation/vision
