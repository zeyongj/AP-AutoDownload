<a id="readme-top"></a>

<!-- LANGUAGE SWITCH -->
<div align="center">

[![English][lang-en-off]](README.md) [![中文][lang-zh-on]](README.zh-CN.md)

</div>

<!-- PROJECT SHIELDS -->
<div align="center">

[![License: MIT][license-shield]][license-url]
[![Python 3.12][python-shield]][python-url]
[![Version 0.19.1][version-shield]][version-url]
[![Tests][tests-shield]][tests-url]
[![Platform][platform-shield]](#zh-getting-started)
[![UI: 中文 | English][ui-shield]](#zh-language)
[![Read-only][readonly-shield]](#zh-about)

</div>

<!-- PROJECT HEADER -->
<br />
<div align="center">
  <h1 align="center">Auto Download</h1>

  <p align="center">
    本机只读处理应付账款邮件，拆分发票、核对报销收据并生成 PDF。
    <br />
    <br />
    <a href="https://zeyongj.github.io/AP-AutoDownload/demo/"><strong>查看演示 »</strong></a>
    <br />
    <br />
    <a href="https://github.com/zeyongj/AP-AutoDownload/issues/new?labels=bug">报告问题</a>
    &middot;
    <a href="https://github.com/zeyongj/AP-AutoDownload/issues/new?labels=enhancement">功能建议</a>
  </p>
</div>

---

**[内网团队指南](docs/TEAM.md#zh) · [外网扫描员入口](https://zeyongj.github.io/AP-AutoDownload/pilot/) · [外网主管仪表盘](https://zeyongj.github.io/AP-AutoDownload/supervisor/) · [使用与交接说明](pilot/README.md#zh)**

**[下载 v0.19.1](https://github.com/zeyongj/AP-AutoDownload/releases/download/v0.19.1/Auto-Download-v0.19.1.zip)** · [工程与财务审查](docs/REVIEW-v0.6.md) · [中文操作手册](docs/AP-AutoDownload_User-Manual_ZH.pdf)

![使用虚构样本的 Auto Download 仪表盘](docs/dashboard.zh-CN.png)

**首次试用**　启动本机程序，在仪表盘点 **运行 26 封样本**。空台账应显示 26 封邮件、10 份 PDF、29 页、11 封待复核，其中 1 封因薪资复核暂缓。打开成品可逐页查看并下载。

<details>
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
    <li><a href="#zh-external">扫描员与主管仪表盘</a></li>
    <li><a href="#zh-demo">演示</a></li>
    <li><a href="#zh-docs">文档（PDF）</a></li>
    <li>
      <a href="#zh-usage">使用方法</a>
      <ul>
        <li><a href="#zh-conversion">HTML、Word 和 Excel</a></li>
        <li><a href="#zh-claims">核对申请表与收据</a>
        <li><a href="#zh-payroll">薪资复核名单</a>
        <li><a href="#zh-team">不接入 Microsoft 365 时使用网页版</a>
        <li><a href="#zh-language">界面语言</a></li>
        <li><a href="#zh-data">本地数据与输出</a></li>
        <li><a href="#zh-m365">稍后接入 Microsoft 365</a></li>
        <li><a href="#zh-options">高级选项</a></li>
      </ul>
    </li>
    <li><a href="#zh-tests">运行测试</a></li>
    <li><a href="#zh-size">代码规模</a></li>
    <li><a href="#zh-samples">26 封样本的验收结果</a></li>
    <li><a href="#zh-files">项目文件</a></li>
    <li><a href="#zh-roadmap">路线图与限制</a></li>
    <li><a href="#zh-license">许可</a></li>
    <li><a href="#zh-contact">联系方式</a></li>
    <li><a href="#zh-ack">致谢</a></li>
  </ol>
</details>

---

<a id="zh-about"></a>
## 关于项目

Auto Download 在浏览器中为应付账款邮件分类，按票拆分发票，并检查申请表与收据。默认服务仅监听 `127.0.0.1`，本机导入无需连接邮箱。多人试用可另行配置[内网团队模式](#zh-team)。

| 邮件内容 | 程序处理 |
| --- | --- |
| 发票 | 每张发票生成一份 PDF，以发票页开头 |
| 发票 + 报价 + 工单 | 只有邮件或文件明确指向该发票时才关联支持文件 |
| 一封邮件多张发票 | 每张发票一份 PDF，末尾都附完整邮件正文 |
| 零用金、员工报销、支票申请 | 核对收据完整性、逐笔金额和总额，检查薪资复核名单 |
| 对账单 / 付款查询 | 只显示分类结果，本版本不会转发 |
| 损坏、加密或归属不明的附件 | 进入待复核，在人工决定前不生成 |
| 重复邮件或重复发票 | 依据本机台账识别，不重复生成 PDF |
| 涉及收款账户变更的表述 | 提示通过独立渠道核实 |
| 宣传单、通知、语音留言 | 分类并记录 |

> [!IMPORTANT]
> 本版本**不提供**过账、付款、真实发信、自动转发、移动、删除、标记已读等功能。

<p align="right">(<a href="#readme-top">回到顶部</a>)</p>

<a id="zh-built-with"></a>
### 技术栈

* [![Python][python-badge]][python-url]
* [![SQLite][sqlite-badge]][sqlite-url]
* [![pypdf][pypdf-badge]][pypdf-url] [![pypdfium2][pypdfium2-badge]][pypdfium2-url] [![ReportLab][reportlab-badge]][reportlab-url] [![Pillow][pillow-badge]][pillow-url]
* [![Microsoft Graph][graph-badge]][graph-url]（只读，委托权限 `Mail.Read.Shared` 或 `Mail.Read`）
* [![Apple Vision][vision-badge]][vision-url]（macOS 文字识别）· Tesseract（Windows 可选文字识别）

<p align="right">(<a href="#readme-top">回到顶部</a>)</p>

---

<a id="zh-getting-started"></a>
## 快速开始

使用外网版无需安装本机程序，请直接查看[扫描员与主管仪表盘](#zh-external)。

<a id="zh-prerequisites"></a>
### 环境要求

* **Python 3.12**，以及 `requirements.txt` 中的全部依赖，包括 cryptography、msoffcrypto-tool 和 olefile。升级时请重新安装依赖。
* **macOS**（已测试）或 **Windows 11**（尚未实机验收）。
* 可选文字识别：Mac 上有本地开发工具时，启动器会编译 Vision 识别助手；Windows 上需有 `tesseract` 命令。
* 支持硬链接的本地磁盘，如 APFS 或 NTFS。

<a id="zh-installation"></a>
### 安装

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

---

<a id="zh-external"></a>
### 扫描员与主管仪表盘

每名扫描员各用一份独立凭证，管理者自己导入时使用 **General**。每个席位固定一个 Chrome 或 Edge 普通浏览器配置。无需安装本机版或登录 Microsoft 365。受管凭证仅用于联网验证权限的网页版。

| 访问文件 | 打开位置 | 权限 |
| --- | --- | --- |
| `Scanner-1.scanner`、`Scanner-2.scanner`、`Scanner-3.scanner` | [Scanner](https://zeyongj.github.io/AP-AutoDownload/pilot/) | 每人只领一份，在本机独立归档，各自上报工作量。 |
| `General.scanner` | [Scanner](https://zeyongj.github.io/AP-AutoDownload/pilot/) | 由管理者自己导入邮件、下载 PDF，工作量记入 General。 |
| `Owner.supervisor` | [主管仪表盘](https://zeyongj.github.io/AP-AutoDownload/supervisor/) | 比较工作量、新增扫描员、导出 CSV 和管理权限。不能查看邮件、下载扫描员的 PDF 或解除暂缓。 |

**新增外网扫描员。** 用 `Owner.supervisor` 打开主管仪表盘，依次点 **Add scanner** 和 **Choose General.scanner**，选择已启用的 General 文件，再点 **Create & download**。关闭下载提示前请确认已保存新凭证。若未自动下载，请点 **Save**。只将新文件和扫描员网址私下交给指定人员。General 占用第 4 席，因此新增文件从 `Scanner-5.scanner` 开始。含 General 在内最多 100 席，撤销会保留席位。[新增及补救说明](pilot/README.md#zh-add-scanner)

**单独撤销。** 在 **Work by scanner** 核对席位，点 **Revoke** 并确认 **Revoke access**。服务立即拒绝该席位新的解锁和上报请求。正常运行的 Scanner 每 30 秒及导入、下载前复查权限，验证失败时需恢复连接后再继续。其他席位照常使用。点 **Restore** 并确认 **Restore access** 即可恢复原文件。若文件丢失或泄露，请保持撤销并联系 IT 更换。撤销保留已有数字，无法清除已复制或下载的文件。

**旧版独立保留。** 原 `.scanner` 仍在原浏览器配置打开旧档案，可选择是否启用 **Share totals**。原 `.supervisor` 只能查阅该旧版汇总。两份文件仍需保密。Owner 仪表盘单列旧版汇总，无法撤销旧版离线副本。[旧版主管仪表盘示例](docs/supervisor.zh-CN.png)

**打开扫描员页面。** 网页一打开即可选择原 `.scanner` 文件。处理引擎在后台下载，期间可查阅历史、下载已归档的 PDF 或导出 CSV。首次导入邮件时，浏览器先加载 PDF 组件，再读取邮件内容。若浏览器允许，校验通过的加密组件可缓存供后续使用。请勿清除网站数据，以免丢失本机档案。

**有密码的 Office 附件。** 启动引擎已移除 Office 密码组件。首次为加密的 Word 或 Excel 文件点击 **Open attachment（打开附件）** 时才会加载该组件。打开加密 PDF、处理普通 Office 文件或使用 OCR 都不会触发这次下载。若下载中断，请恢复网络后[从邮件记录重试](pilot/README.md#zh-protected)。原有访问文件继续有效。

**从 Outlook 导入。** 解锁 Scanner 后，直接把邮件拖到页面任意位置。浏览器须接收到邮件原文。若只收到链接或没有收到文件，请先保存邮件，再拖入或粘贴文件，也可点 **Choose emails**。支持 `.eml` 和符合条件的 Unicode `.msg`，每批最多 50 封，每封最多 32 MiB。MSG 须有纯文本或 HTML 正文，附件须保存在邮件内。只有 RTF 正文时，请导出带可读正文的 EML。[查看 Outlook 导入说明](pilot/README.md#zh-outlook)

**全局极速模式**可直接下载带标记的核对副本，无需逐封打开复核。在外网 Scanner 开启 **Global Express mode**，到 **Email history** 选择 **Download ZIP** 或单封下载。刷新后可点 **Choose originals**，一次选多封完全相同的原件，在本机匹配。桌面及内网也可在**历史记录**开启。副本保留待复核状态，不改变归档或工作量计数。[历史记录批量下载说明](pilot/README.md#全局极速模式)

**无需复核，直接下载发票。** 在 Scanner 先开启 **Express merge（极速合并）**，再拖入原始邮件。在 **Email history（邮件记录）** 点 **Download PDF（下载 PDF）**，无需进入 **Review** 或勾选确认。每张可明确区分的发票各生成一份未核验 PDF，依次包含发票、已匹配的附页和邮件正文。

**发票附有照片。** 请保留原邮件中的照片。极速合并会先放一份符合条件的发票 PDF，再按附件顺序每页放一张照片，最后附上邮件正文。邮件明确说明附有发票和照片时，单页扫描件也可能直接出件。[查看照片处理条件](pilot/README.md#zh-photos)。

**发票和邮件对话都是附件。** 请保留两个附件，直接拖入外层原始邮件一次。极速合并会按发票、随附邮件中的对话、外层邮件正文的顺序生成一份 PDF。[查看支持的格式和限制](pilot/README.md#zh-thread)。

**同一封邮件附有发票、估价单和另一封邮件。** 在 **Email history（邮件历史）** 找到原记录，点 **Review（复核）**。旧版提示格式不支持的记录也可这样打开。如有提示，请选择当初导入的原始邮件文件。符合条件时点 **Download review copy（下载核对副本）**。即使开启极速模式，[核对副本](pilot/README.md#zh-review-copy)也不会解除复核。请核对主题和附件票号是否一致，检查发票是否已另发，切勿把估价金额加到应付额中。

**紧凑排版。** 新版 Scanner PDF 带有书签，可搜索邮件正文。系统隐藏重复的跟踪链接，保留符合条件的静态发票页文字，其他页转为图像。页数按内容变化。在符合条件的旧极速记录点 **Compact PDF（紧凑版 PDF）** 并选择原来导入的同一文件，即可下载新版式。仅增加下载计数，归档原件和原页数不变。

**已有待复核记录。** 请保留原浏览器配置、站点数据和 `.scanner` 文件。即使旧版已试过极速合并，也可打开开关后重新拖入完全相同的原邮件。若该条记录出现 **Express PDF（极速出件）**，也可直接点击，按提示选择原件。发票出件成功后更新原记录，待复核数相应减少。已有 PDF 时请从记录中直接下载。

**常规复核。** 保持极速合并关闭。在 **Email history（邮件历史）** 找到对应邮件，点 **Review（复核）**。如有提示，只选取或拖入对应的一封原始邮件，浏览器会核对文件内容是否与原记录一致。逐页查看原件和邮件。若只有一张清晰可读的发票，仅缺少部分字段，请核实发票编号、确认总额为正，检查买卖双方、日期、金额和币种并勾选确认，再依次点 **Create PDF**、**Download PDF**。生成的归档副本不代表金额获批或付款授权。

常规复核仍会拦截扫描件、页面冲突或归属不明、修订件、申请异常、薪资暂缓和收款警告。处理方法见[外网复核说明](pilot/README.md#zh-review)。

**本机 OCR。** 扫描件可先关闭极速模式，再打开 **On-device OCR** 导入邮件。英文与简体中文识别均在本机执行，每封最多处理 8 个文字不足的页面。打开 **OCR 文字** 对照原件。即使置信度很高，扫描件仍需复核。[试用虚构扫描件](pilot/README.md#zh)。

**自动共享。** 各受管席位自动上报 12 项计数，涵盖邮件、处理结果、未结复核、重复跳过、PDF、页数、极速副本和下载请求。邮件头、正文、附件、PDF、姓名、发票号码、金额、薪资标记及分类均留在本机。服务处理常规网络和授权信息，记录最后变化时间。练习请使用虚构演示。

**查看工作量。** 主管仪表盘在前台每 10 秒检查一次。点席位名称可查阅全部 12 项计数。团队合计含 General 和已撤销席位的历史工作量，旧版汇总单列。只使用最新一份累计 CSV。同步时间不能证明人员在岗。同一原件在两个席位处理会计两次，请仅分配一次。

**固定浏览器配置。** 访问文件标识席位。任何持有副本的人都可使用该权限，请私下交付、另存分配记录。更换浏览器配置无法带走原档案，并可能造成上报冲突。清理网站数据可能丢失本机历史和 PDF，服务端统计仍保留。更换设备或凭证前请查阅[试用与 IT 交接说明](pilot/README.md#zh)。

**极速合并的限制。** 极速模式跳过 OCR、字段完整性检查、收据匹配和金额核算。新副本注明 **EXPRESS MODE**，文件名为 `EXPRESS_MODE_*.pdf`，仍属未核验副本，单列统计并计入 PDF 总数。若页面损坏或缺失、归属不明、同号修订内容冲突、命中薪资暂缓或检测到收款资料变更，仍会暂停出件。图片中的姓名和付款指示可能漏检。生成副本不代表批准付款。

**费用申请。** 本机版、内网团队版和外网 Scanner 均支持零用金、员工报销和支票申请的极速合并。须至少附一份可读 PDF 或受支持的 DOCX、XLSX 文件。按原顺序合并申请附件，最后附邮件正文。原有申请复核保持待处理。

<a id="zh-demo"></a>
## 演示

[打开在线演示](https://zeyongj.github.io/AP-AutoDownload/demo/) 或 [下载单文件离线演示](https://github.com/zeyongj/AP-AutoDownload/releases/download/v0.19.1/Auto-Download-demo.html)。两者均为静态演示，仅回放虚构数据。邮箱连接、真实文件导入、成品下载和名单管理均已禁用。

1. 运行 26 封样本，比较左侧复核数和仪表盘。累计邮件和 PDF 来自完整台账。本次待核仅统计当前会话。分类标签可重叠。
2. 在 **PDF 文件库** 搜索 `000817`。两家不同供应商用了同一票号，一张欧元，一张加元。点开后用左右键或翻页按钮查看原件和最后的邮件正文。
3. 在 **复核工作台** 搜索 `AM-0058`，对照原件、重发和修订。重发关联已有文件，修订待核。切换语言不会翻译业务原文。

修改程序后，用 `python docs/build_demo.py` 从指定虚构样本重建。发布前检查样本目录和录制内容。

<p align="right">(<a href="#readme-top">回到顶部</a>)</p>

---

<a id="zh-docs"></a>
## 文档（PDF）

为不做软件工作的人写的通俗文档，不需要任何技术背景。

| 文档 | 中文 | 英文 |
| --- | --- | --- |
| 说明文档：它是什么、怎么工作 | [PDF](https://github.com/zeyongj/AP-AutoDownload/blob/main/docs/AP-AutoDownload_Documentation_ZH.pdf) | [PDF](https://github.com/zeyongj/AP-AutoDownload/blob/main/docs/AP-AutoDownload_Documentation_EN.pdf) |
| 操作手册：逐步使用 | [PDF](https://github.com/zeyongj/AP-AutoDownload/blob/main/docs/AP-AutoDownload_User-Manual_ZH.pdf) | [PDF](https://github.com/zeyongj/AP-AutoDownload/blob/main/docs/AP-AutoDownload_User-Manual_EN.pdf) |
| 管理层报告：收益、控制、风险和下一步 | [PDF](https://github.com/zeyongj/AP-AutoDownload/blob/main/docs/AP-AutoDownload_Report_for_Management_ZH.pdf) | [PDF](https://github.com/zeyongj/AP-AutoDownload/blob/main/docs/AP-AutoDownload_Report_for_Management.pdf) |

源文件在 `docs/src/`。修改源文件或版本号后，运行 `python docs/build_pdfs.py` 重新生成。

<p align="right">(<a href="#readme-top">回到顶部</a>)</p>

---

<a id="zh-usage"></a>
## 使用方法

1. **启动。** Mac 上在 Finder 中打开程序文件夹，双击“Start-Auto-Download.command”；Windows 11 上双击“Start-Auto-Download.bat”。保留终端窗口。若浏览器没有自动打开，把终端显示的完整本地链接粘贴到本机浏览器。不要转发这个带有临时会话凭证的链接。
2. **运行样本。** 在“导入邮件”点“运行样本”。对照[26 封样本的验收结果](#zh-samples)检查每封邮件。重复运行同一批会沿用已有文件。
3. **导入自己的邮件。** 选择、拖入或粘贴 `.eml` 或受支持的 Unicode `.msg` 文件。每批最多 50 封，单封最大 32 MiB。若 Outlook 只传来链接，请先保存原信。只有 RTF 正文时，导出含可读正文的 EML。一次只运行一个实例。
4. **生成 PDF。** “生成试用 PDF”默认开启。常规模式下，仅当资料完整、归属明确且无未解决的警告或暂缓时才会自动生成。申请类邮件还需通过[三项收据核对](#zh-claims)。关闭后可先复核再生成。切换设置不会重跑已处理的邮件。
5. **复核。** 在“复核工作台”核对邮件头、正文、附件原页与页序。点击“核对与生成”编辑字段，或用“手动指定一张发票”处理未知版式。使用全信统一页码。若 1、2 是第一张发票的正反页，4 是报价，5 是工单，发票填 `1,2`，支持页填 `4,5`。正文会自动附上。明确共用的支持页可以被多张发票引用。
6. **正文中的发票。** 如果发票直接写在正文内，打开“核对与生成”，展开“仅当发票写在邮件正文时展开”，清空发票原页编号，把原文的连续发票区块粘贴进去。程序先输出该区块，最后保留邮件头和完整文字。不得用一句普通附言替代缺失的发票。
7. **退出。** 完成后点击导航栏的“退出”。仅关网页不会立即关闭后台进程，本机进程闲置约 60 分钟后退出（开着定时读取时不会自动退出）。正常退出会清理临时原信与附件。强制结束或断电可能留下操作系统临时文件。

**本机及内网极速合并。** 导入前先启用 PDF 生成并勾选 **EXPRESS MODE**。普通发票按归属明确的票据分件，先放发票，再放支持页，最后附外层邮件正文。一份发票 PDF 可附多张照片，也可附一封不含其他单据的邮件对话。照片按附件顺序排列。归属不明时请保留原件待复核。三类费用申请保持原附件顺序。

极速合并跳过 OCR 和财务核对，副本不代表付款获批。薪资暂缓、识别到的收款变更及受损凭据可能阻止出件。邮箱读取和样本仍按常规流程处理。共享复核队列内的待办仍须主管办结。

<a id="zh-conversion"></a>
### HTML、Word 和 Excel

将邮件连同附件完整保存，照常导入 EML 或支持的 MSG 即可。常规和极速模式都会自动转换支持的格式。本机在电脑上处理，内网由内部主机处理，外网在 Scanner 浏览器内处理。文件导入无需 Graph 授权、安装 Office 或使用云端转换服务。外网统计仍只共享计数。

| 来源 | PDF 保留的内容 | 核对重点 |
|---|---|---|
| HTML 邮件 | 支持的样式、表格、列表、引用回复和通过内容标识符 (CID) 关联的信内图片 | 对照表头和金额。程序不会执行邮件脚本，也不会加载远程图片、字体或样式。 |
| Word `.docx` | 段落、列表、表格、显式分页符及内嵌 PNG 或 JPEG 图片 | 简单页眉和页脚各显示一次。分页和换行位置可能变化。 |
| Excel `.xlsx` | 按顺序排入可见工作表，保留合并单元格、常用数字格式及支持的静态标志图 | 检查日期、币种、正负号和小数位。公式仅显示上次保存的结果，该结果可能过时，请独立验算总额。 |
| Word 97–2003 `.doc` | 支持的正文、简单表格与分页 | 核对原件内容，排版可能变化。 |
| Excel 97–2003 `.xls` | 支持的 BIFF8 工作表、保存值和基本格式 | 请逐表核对缓存的公式结果。程序不执行宏。 |

**有密码的附件。** 开启 **Global Express mode（全局极速模式）**。外网导入原件或在历史记录中创建核对副本。本机与内网点击 **Download copy（下载副本）** 或 ZIP 批量下载。按提示逐个输入已获授权的文件打开密码。外网只在当前设备上处理密码，内网通过团队的安全连接交给已登录的内网主机。可选择仅在当前会话为相同附件记住密码，关闭全局极速模式或刷新即可清除。请勿输入邮箱或账户密码。

受支持的加密 PDF、Word 和 Excel 会生成**未加密的核对副本**。请妥善保管下载文件，副本保留原复核状态，禁止据此付款。缺少密码、密码错误、PDF 限制导出、不支持的加密格式或内容不完整时，整封邮件跳过，其他邮件可以继续处理。程序不恢复未知密码，不处理需要额外权限管理授权的文件。

例如，一张发票附有明确对应的报价单，请核对成品依次为发票、报价单和邮件正文。常规核对照旧，极速模式跳过财务核对。请保留原件。归属不明、含宏或不支持的加密格式、缺少公式结果及不支持的对象均需复核。凭据不完整时，请索取可读 PDF 或受支持的完整文件。

详见[外网 Scanner 说明](pilot/README.md#zh-conversion)和[内网团队流程](docs/TEAM.md#zh-conversion)。

<a id="zh-claims"></a>
### 核对申请表与收据

收到**零用金（Petty Cash）**、**员工报销（Employee Reimbursement）**或**支票申请（Cheque Request）**时，在“复核工作台”打开邮件，对照原件查看三项自动检查的结果。

| 检查项目 | 核对方法 |
| --- | --- |
| 收据是否齐全 | 按编号逐笔匹配表单明细和收据，核对预期张数。一页可能有多张收据。多出的收据或重复编号也需查明。 |
| 逐笔金额是否相符 | 逐项比较申请金额和对应收据的同币种实付金额。两笔金额对调时，总额仍可能正确。 |
| 申请总额是否准确 | 分别加总表单明细和收据实付金额，两者均须等于申请总额。 |

扫描件可在**核对凭证**窗口切换和放大原图。原件存在明确差异时请索取更正件并重新导入。请分别录入表单明细和收据实付金额，标明编号与原页，再重新核对。缺件、混合币种或差额未查清时请暂缓。仅当申请表唯一明确、字段完整、三项检查均通过且无其他待核事项时，程序才会自动生成 PDF。成品依次包含申请表、收据和邮件正文。

<a id="zh-payroll"></a>
### 维护薪资复核名单

1. 在“复核名单”按 `姓, 名 中间名` 粘贴，每行一人。复姓请在完整姓氏之后加逗号。新安装的名单为空。第 22 封样本用虚构姓名演示暂缓，不会把该姓名写入名单。
2. 程序检查收款人、邮件头、正文、文件名和提取到的原页文字。即使金额完全吻合，匹配到姓名也会提示“请与薪资管理员核实”。转发内容中的同名人员可能与本次申请无关，请独立确认人员身份和付款途径。
3. 薪资管理员确认后，勾选已核实并填写 3 至 80 个字符的内部核对编号。编号中请勿包含个人资料或薪酬信息。解除暂缓后仍需另行决定是否生成文件，付款审批另行办理。

修改名单会重新检查当前会话中已分析的邮件。历史邮件需重新导入并点“重新分析”才能应用新名单。删除姓名不会解除已记录的暂缓。

<a id="zh-team"></a>
### 不接入 Microsoft 365 时使用网页版

可在本机浏览器导入获准导出的 EML 或受支持的 MSG。只需跨设备查看统计时，请使用[外网主管仪表盘](#zh-external)。需要多人共享历史记录、复核名单与 PDF 归档时，请参阅[内网团队试用指南](docs/TEAM.md#zh)。团队模式需要获批的 HTTPS 身份验证网关和一台有受限存储的主机。安装包不会自动部署服务。

**同一工作区的所有成员都能查看当前邮件、附件、历史记录和已生成的 PDF。** 团队模式会把邮件传到内网主机。扫描员（`scanner`）可导入、核对、暂缓、预览及下载。主管（`supervisor`）还可维护名单、解除暂缓及手动生成 PDF。团队模式禁用邮箱连接和样本运行。无权互看资料的团队请分设工作区。

内网的仪表盘、复核队列、扫描员页及审计页在前台每 5 秒检查一次变更。先领取任务再处理。主管可指派、按原因办结、重开及导出筛选后的审计 CSV。办结不代表付款授权。[团队操作指南](docs/TEAM.md#zh)介绍冲突处理、重启恢复和审计留存。

**管理内网扫描员。** 主管登录后打开**扫描员**，在**新增扫描员**处填写获准使用的**网关用户 ID**。选择**撤销访问**可停止该账号的访问，并将其已领取的待办归还队列。选择**恢复访问**后，该人员可重新打开网站。其他人员、暂缓状态、已归档 PDF 和审计记录不受影响。公司登录和主管角色由 IT 配置。外网凭证不能用于登录内网。

**比较工作量。** 不重复的邮件归首次导入者，重复导入另计。PDF、页数、极速副本及下载请求计入实际操作人名下。待复核表示该人员导入的邮件中仍未办结的任务。已领取表示当前分配给该人员的任务，两项可能重叠。工作区总计还可能包含早期数据和主管操作。[查看统计口径](docs/TEAM.md#zh-scanner-access)。

<a id="zh-language"></a>
### 界面语言（中文 / English）

* 每次打开或刷新页面均先显示英文，包括外网扫描员页面、主管仪表盘和演示。浏览器语言及以前的选择不会改变默认值。
* 点 **中文** 可在本次使用中切换为中文，也可随时切回英文。
* 程序提示（警告、复核说明、处理记录）一起切换。邮件内容、文件名和票据数据不会被翻译。
* 终端提示默认英文，可用 `python app.py --lang zh` 改成中文，也可设置 `AP_LANG=zh`。

<a id="zh-data"></a>
### 本地数据与输出

* **升级与隔离。** 启动前备份原台账和归档。新版本不搬动旧文件。沿用旧 `--state` 时原路径仍有效。首次运行样本会写入所选台账。真实测试和样本请使用不同的 `--state` 与 `--out`。切换个人 Microsoft 账户时也要分开存放。
* **预览与下载。** 在“复核工作台”或“PDF 文件库”打开成品，在预览窗口点“下载 PDF”。程序按台账中的 SHA-256 校验文件，暂停、丢失或被替换的文件无法下载。请保护浏览器另存的副本，后续暂缓无法撤回已下载的文件。仪表盘累计数含生成后暂缓的文件，不能用于统计已审批或已付款数量。
* **输出目录。** 默认输出为项目内的 `test/` 目录，例如 `AP-AutoDownload/test`，点“打开文件夹”可直接查看。目录及台账应放在仅授权人员可访问的本机磁盘，并核实该目录未被云盘同步。程序不控制操作系统的同步、备份、默认浏览器插件及设备策略。
* **文件名。** 按开票日、物业或购方、供应商、票号、币种、金额、业务键短摘要、版本排列，例如 `20261210_Harbour-Court-P017_Northline-Mechanical_NM-1048_CAD_1260.00_2157e927_R01.pdf`。无法判断的非关键字段可能显示 `NO-DATE`、`XXX`、`NA`。发票号中的前导零保留。PDF 名称含业务信息。
* **台账。** `.state/history.sqlite3` 是持久台账，保留原信摘要、处理动作、归档路径、文件指纹、页码及状态，不会将完整原文和附件存入台账。不要删除或重置 `.state` 来解决重复问题。需连同 PDF 一并保护和备份。程序未自行加密磁盘，请使用组织批准的受限位置和设备加密。 复核名单姓名和解除暂缓的核对编号以明文存入台账。请勿将台账、真实名单或下载件提交至代码仓库。
* **防重。** 跨信防重使用购方、供应商、票号及附件和页次证据。字节相同的原信跳过自动分析。重发旧票会保留独立的邮件记录，证据一致时关联原文件，内容冲突暂停。重新扫描、不同法人简称等近似重发仍可能需要人工核查。
* **出错与修复。** 程序不会覆盖现有文件，不会在重启后自动重跑暂停项。出现错误可点“暂缓此信”。修复后重新导入原信，点“重新分析”，检查后对单票选择“核对与生成”。原件本身损坏或加密时请提供完整、经授权可读的替换件。成品丢失或被修改时请先核查原归档记录。同号更正版在本版仅提示冲突，不能自动覆盖或生成新版本。
* **本机及内网团队版的 PDF。** 发票在前，随后放入对应的报价、工单，最后附邮件正文。请保留源文件以便核对数字签名、交互表单和原文，并对照原信检查排版及缺字。
* **支持的输入与文字识别。** 支持文本 PDF、常见单帧图片及符合条件的 Word 和 Excel 附件。Mac 有本地开发工具时启动器会编译 Apple Vision 识别助手。Windows 如已有可用的 `tesseract` 命令则调用该本机程序，缺省语言 `eng`，可设置 `AP_OCR_LANG`。识别扫描件时仍需人工确认。语音仅分类，不转写。除极速合并可处理的随附对话外，嵌套邮件、口令保护、超限、不支持的 Office 附件等交人工处理。每封上限 60 个附件、80 张源页，有转换时间和尺寸上限。

<a id="zh-m365"></a>
### 稍后接入 Microsoft 365

等公司 IT 完成桌面应用注册后，打开“Microsoft 365”，在本机填租户 ID、客户端 ID 和共享 AP 邮箱地址（例如 `ap@example.com`；留空则读取本人邮箱）。这三项设置只保存在本机的 `.state` 文件夹里，不会上传。确认后再点“登录 Microsoft 并读取本批”，在 Microsoft 页面完成组织登录和 MFA。每次读取该邮箱的收件箱及其全部子文件夹。首次读取最近 50 封；之后每次读取上次之后收到的全部新邮件，从最早的开始，单次最多 1000 封，超出部分下次接着读。按收件时间和处理台账挑选邮件，不看已读/未读，所以在 Outlook 里已点开的邮件照样会被处理；本程序也不会把邮件标为已读或移动邮件。从不把密码、密钥或令牌写入磁盘。

**读取在后台进行。** 点按钮后页面仍可使用：读取期间可以继续核对其他邮件，进度显示在页面底部。同一时间只进行一轮读取；定时读取遇到正在进行的读取时，会等一分钟再读。

**每周回扫。** 每周有一轮读取会另外回看收件箱及全部子文件夹里过去 7 天的邮件，补上程序读过之后才被人移进子文件夹、或拖回收件箱的邮件。已经导入过的邮件会被认出来，不会重复处理。

**开着时定时读取（可选）。** 在同一页选好间隔（5、10、15、30 或 60 分钟），点“登录并开启定时读取”。登录并做一次 MFA 后，程序立即读一轮，之后程序开着期间按间隔自动读取，最长 12 小时。登录只保存在内存中，点“停止定时读取”或“退出”即清除。组织要求重新验证时，定时读取会暂停，页面变红，等你重新登录。开启后主按钮变为“立即读取一轮”，关掉浏览器标签页不会停止程序，请用“退出”。此功能需要 IT 批准 `offline_access` 权限（见 [IT-Graph.zh-CN.md](IT-Graph.zh-CN.md)）。不开定时读取时，后台不会自动运行，每次读取都由你点按钮开始。

只读能力由当前程序和组织应用注册共同限定。`Mail.Read.Shared` 和 `Mail.Read` 授权范围比应用实际读取的更宽，只读收件箱及其子文件夹、单次上限都由应用代码执行。读取共享邮箱还需要 Exchange 管理员给你的账户该邮箱的读取（完全访问）权限。这条路径只用模拟响应测试过，未连接真实租户。注册说明见 [IT-Graph.zh-CN.md](IT-Graph.zh-CN.md)。无需把密码、验证码、密钥、访问令牌或邮件内容交给开发者。

**邮箱对账。** 每次读取先拿到整批邮件列表，再逐封下载。列表里的每封邮件都会留下一条结果：已导入、已跳过（例如超过 32 MiB 或已被移走）、失败，或因读取中断而未读完。读完后页面会显示邮箱列出了几封、已记录几封。数量对不上、读取中途停止，或者新邮件超过单次上限时，提示条会变成红色。结果也会写进“处理记录”。

程序会记住读到了哪里，只有本批列出的每封邮件都有记录后，才把这个位置往后移。读取中途停止时，下次会重新读这一段（前后多读 15 分钟），已处理过的邮件会被识别，不会重复生成。遇到限流或网络、服务暂时故障时自动重试，最多 3 次，按 Microsoft 要求的时间等待，每次重试都写进“处理记录”。重试后仍下载不到的邮件记为失败待核，其余邮件继续读取。

无法保证的部分：程序只读收件箱及其子文件夹，垃圾邮件、存档、已删除邮件或收件箱以外文件夹里的邮件不会被看到。收到超过 7 天后才被移进收件箱或子文件夹的邮件，每周回扫也找不到。首次读取之前就已在收件箱、又早于最近 50 封的邮件不会被读取。读到哪里是按每个程序文件夹里的每个邮箱分别记录的，所以一个程序文件夹请只用一个 Microsoft 账户。

**复核读取异常。** 优先处理未导入的新邮件，回扫达到上限时保留起点。跳过、失败和延期重试均需对照 Outlook。旧版批次没有邮箱范围标识，升级后在重叠窗口可能再次下载，仍按邮件内容防重。

<a id="zh-options"></a>
### 高级选项

* `python app.py --out "指定目录"` 指定输出目录。
* `python app.py --sample` 不开网页，单独运行虚构样本。
* `python app.py --no-browser` 只显示本机地址。
* `AP_FONT=<TrueType 字体路径>` 指定支持正文字符的本地字体。

<p align="right">(<a href="#readme-top">回到顶部</a>)</p>

---

<a id="zh-tests"></a>
## 运行测试

```sh
.venv/bin/python -B -m unittest -q
```

Windows PowerShell：

```powershell
.\.venv\Scripts\python.exe -B -m unittest -q
```

自动化测试覆盖收据核对、薪资暂缓、团队权限、分析、PDF 装订、台账、Microsoft Graph 读取、中英文界面，以及 PDF 文档和演示（版本号正确、没有真实邮箱地址）。提交 PR、更新 main 或发布版本标签时，会在 macOS、Windows 和 Ubuntu 上自动运行。版本变化见 [CHANGELOG.md](CHANGELOG.md)。

---

<a id="zh-size"></a>
## 代码规模

在 Git 克隆目录中运行 `python docs/count_lines.py` 查看当前版本统计。实现细节、风险及验证方法见[代码审查](docs/REVIEW-v0.6.md)。

| 类别 | 文件 | 行数 | 不含空行 |
| --- | ---: | ---: | ---: |
| 程序（Python） | 22 | 8,704 | 7,964 |
| 界面（HTML、CSS、JavaScript） | 41 | 9,164 | 8,887 |
| macOS 文字识别（Objective-C） | 1 | 21 | 21 |
| 启动器（macOS、Windows） | 2 | 115 | 113 |
| 自动测试（Python） | 29 | 5,589 | 4,982 |
| PDF、演示和样本生成（Python） | 7 | 1,019 | 899 |
| 文档（Markdown） | 14 | 3,233 | 2,221 |
| **程序合计** | **66** | **18,004** | **16,985** |

---

<a id="zh-samples"></a>
## 26 封样本的验收结果

| 输入 | 预期 |
| --- | --- |
| `example.eml` | NM-1048 为第 1、2 原页和第 4、5 支持页，再加原信，共 5 页。NM-1049 为第 3 原页、第 4 支持页和原信，共 3 页 |
| `2-oak.eml` | 同时识别对账单与付款查询，不转发 |
| `3-coast.eml` | 附件故意损坏，需复核，不产生 PDF |
| `4-garden.eml` | HTML 宣传单，不访问其中的外链 |
| `5-bay.eml` | 中文付款查询，不发信 |
| `6-office.eml` | 中文通知，不生成人工票据 |
| 7–8 | 工单在前仍先装订发票。同号不同供应商分别归档。 |
| 9 | 同名附件含两张不同发票，生成两份。 |
| 10–12 | 原件生成一份，重发关联旧件，修订待核。 |
| 13–15 | 收款资料变更、正文票、工单归属不清，均待核。 |
| 16 | 对账单与发票同信，仅发票和邮件正文进入成品。 |
| 17–20 | 币种含糊和缺页待核，贷项与语音仅分类。 |
| 21 · PC-101 | 零用金，两张收据合计 CAD 23.10，生成 4 页 PDF。 |
| 22 · ER-102 | 员工报销，CAD 54.60 核对无误，虚构姓名触发薪资复核暂缓。 |
| 23 · CQ-103 | 支票申请，两张收据合计 CAD 59.85，生成 4 页 PDF。 |
| 24 · PC-104 | 只收到两张中的一张，缺少 CAD 25.20 的收据。 |
| 25 · ER-105 | CAD 26.25 和 42.00 对调，合计仍为 CAD 68.25，逐笔检查不通过。 |
| 26 · CQ-106 | 收据合计 CAD 42.00，申请 CAD 43.00，总额相差 CAD 1.00。 |

重复运行不增加 PDF。样本通过仅证明以上测试情形，不能推断真实供应商的识别准确率。首批真实来信建议先检查全部分票建议、税额、物业归属和正文完整性。

---

<a id="zh-files"></a>
## 项目文件

| 文件 | 用途 |
| --- | --- |
| `app.py` | 本机网页服务（仅 127.0.0.1）和命令行 |
| `ui.html` | 网页界面，中英文 |
| `i18n.py` | 界面和终端的中英文提示 |
| `documents.py` | 邮件解析、附件、OCR、PDF 装订 |
| `analyze.py` | 分类、分票、报价和工单匹配 |
| `pilot/rich_html.py`、`pilot/office.py`、`pilot/docx.py`、`pilot/xlsx.py`、`pilot/rich_layout.py` | 各版本共用的邮件与附件解析、打印排版 |
| `claims.py`、`review.py` | 识别申请、核对收据、处理人工复核 |
| `payroll.py` | 薪资复核名单和姓名匹配 |
| `team_scanners.py` | 内网扫描员权限及工作量统计 |
| `team_work.py` | 内网复核队列、分配检查及操作审计 |
| `team.py`、[`docs/TEAM.md`](docs/TEAM.md#zh) | 内网团队配置、角色和部署说明 |
| [`pilot/`](pilot/README.md#zh) | 浏览器处理、加密归档与分席位工作量统计 |
| `supervisor/`、`relay/` | 主管仪表盘、席位访问控制与统计服务 |
| `tools/build_claim_examples.py` | 生成第 21 至 26 封虚构样本 |
| `store.py`、`ledger.py` | 处理流程、防重和 SQLite 台账 |
| `graph_reader.py` | 只读 Microsoft Graph 来源 |
| `worker.py` | 每个进程一个受限转换任务 |
| `ocr.m` | macOS Vision OCR 助手 |
| `Start-Auto-Download.command`、`Start-Auto-Download.bat` | macOS 和 Windows 启动器 |
| `IT-Graph.zh-CN.md`、`IT-Graph.md` | 给 IT 的 Microsoft 365 应用注册说明（中文、英文） |
| `docs/` | 说明文档、操作手册和管理层报告的 PDF；源文件在 `docs/src/`，由 `docs/build_pdfs.py` 生成 |
| `README.zh-CN.md`、`README.md` | 本说明的中文版和英文版 |
| `example.eml`、`examples/` | 26 封虚构样本邮件 |
| `test_*.py` | 测试 |

<p align="right">(<a href="#readme-top">回到顶部</a>)</p>

---

<a id="zh-roadmap"></a>
## 路线图与限制

- [x] 每张发票一份 PDF，附报价、工单和邮件正文
- [x] 本机台账与防重
- [x] 中英文界面
- [x] 26 封虚构样本验收通过
- [x] 申请表与收据三项核对、薪资复核名单和成品下载
- [x] 外网主管仪表盘可跨设备查看汇总统计
- [x] 新增外网扫描员，比较各席位与 General 的工作量，单独撤销及恢复权限
- [x] 外网 Scanner 可拖入 EML 或支持的 Outlook MSG，在邮件历史中复核符合条件的发票
- [x] 新增、撤销或恢复内网扫描员，按人查看工作量
- [ ] 在获批的内网环境验证团队访问权限与备份恢复
- [ ] 用真实供应商版式测试
- [ ] 用真实租户测试 Microsoft 365 登录
- [ ] Windows 实机验收
- [x] 还原支持的 HTML 版式及信内图片，不加载远程资源
- [x] 自动转换支持的 DOCX 和 XLSX 附件并合并到 PDF
- [x] 支持常见 Word、Excel 97–2003 文档及用授权密码生成 PDF、Office 核对副本
- [ ] 同号更正版自动生成新版本

首批真实邮件建议先关闭“生成试用 PDF”，核对建议后再逐张生成。

---

<a id="zh-license"></a>
## 许可

采用 MIT 许可证发布，详见 [`LICENSE`](LICENSE)。样本邮件和 PDF 均为虚构演示数据。

---

<a id="zh-contact"></a>
## 联系方式

[@zeyongj](https://github.com/zeyongj)

项目地址：[https://github.com/zeyongj/AP-AutoDownload](https://github.com/zeyongj/AP-AutoDownload)

---

<a id="zh-ack"></a>
## 致谢

* [UI UX Pro Max](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill) 用于设计参考，界面不从第三方网站加载素材。
* [Best-README-Template](https://github.com/othneildrew/Best-README-Template)：本 README 的版式参考
* [Shields.io](https://shields.io)：徽章
* [pypdf](https://github.com/py-pdf/pypdf)、[pypdfium2](https://github.com/pypdfium2-team/pypdfium2)、[ReportLab](https://www.reportlab.com/) 和 [Pillow](https://python-pillow.org/)

<p align="right">(<a href="#readme-top">回到顶部</a>)</p>

<!-- MARKDOWN LINKS & IMAGES -->
[license-shield]: https://img.shields.io/badge/license-MIT-green.svg?style=for-the-badge
[license-url]: LICENSE
[python-shield]: https://img.shields.io/badge/python-3.12-3776AB.svg?style=for-the-badge&logo=python&logoColor=white
[version-shield]: https://img.shields.io/badge/version-0.19.1-informational.svg?style=for-the-badge
[version-url]: https://github.com/zeyongj/AP-AutoDownload/releases/tag/v0.19.1
[tests-shield]: https://img.shields.io/github/actions/workflow/status/zeyongj/AP-AutoDownload/tests.yml?branch=main&label=tests&style=for-the-badge
[tests-url]: https://github.com/zeyongj/AP-AutoDownload/actions/workflows/tests.yml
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
[lang-en-off]: https://img.shields.io/badge/English-view-lightgrey.svg?style=for-the-badge
[lang-zh-on]: https://img.shields.io/badge/%E4%B8%AD%E6%96%87-%E5%BD%93%E5%89%8D-1f6feb.svg?style=for-the-badge
