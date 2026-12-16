# Auto Download · Live totals / 外网实时统计

[Express invoice downloads / 发票极速下载](../docs/scanner-express.png) · [Email history / 邮件记录](../docs/scanner-history.png) · [Review / 发票复核](../docs/scanner-review.png) · [On-device OCR example with a fictional scan / 虚构扫描件的本机识别示例](../docs/ocr-sample.png)

[Scanner](https://zeyongj.github.io/AP-AutoDownload/pilot/) · [Supervisor](https://zeyongj.github.io/AP-AutoDownload/supervisor/) · [中文说明](#zh) · [Fictional demo](https://zeyongj.github.io/AP-AutoDownload/demo/) · [Private team setup](../docs/TEAM.md)

## Getting started on two computers

- **Scanner.** In one regular Chrome or Edge profile, open the Scanner link with the original private `.scanner` file. Enable **Share totals** in the evaluation profile only. The switch starts off. This profile remembers the choice when local storage is available. The first submission includes previous activity in this ledger. Keep practice runs in a separate profile with sharing off.
- **Supervisor.** Open the Supervisor link on your own computer with the separate `.supervisor` file. The visible dashboard checks every ten seconds and offers **Refresh** and **Export summary CSV**. Lock the page before leaving. Anyone holding a copy of a file can use its role.
- Both pages open in English and support Chinese. No desktop installation or Microsoft 365 sign-in is needed. Keep the access files separate, unchanged and outside shared folders. They are portable and do not verify employee identity.
- **Last sync** is the server time of the last changed report. **Last successful check** is the last time this dashboard reached the reporting service. Neither proves the operator is online. Background tabs, network loss, browser suspension and processing time can delay updates. Both workspaces lock after 20 idle minutes. Unlock again to resume.
- **Connection loss.** Archived files remain available in the unlocked workspace. New imports need the processing components to be ready. An unlocked scanner with sharing enabled retries the latest counts when connectivity returns. Reopening the same profile with sharing still on uses the saved ledger. The supervisor can see a warning and the last available values during a connection problem. An empty dashboard waits for the first nonempty report.

<a id="express"></a>
## Download invoice PDFs without review

1. Open the hosted or standalone Scanner with your original `.scanner` file. Keep using the same browser profile and workspace as before. Turn on **Express merge** before importing.
2. Drop the original `.eml` files onto the workspace. If an invoice is pending with no PDF, drop the exact original again, even if you tried Express in an older version. Alternatively, choose **Express PDF** on the eligible row and supply the original if prompted. A successful invoice retry updates that row and removes it from the review count. If a PDF already exists, use that copy.
3. In **Email history**, click **Download PDF**. For multiple invoices, choose each numbered download. No review or confirmation box is required. Each identifiable invoice gets a separate PDF containing the invoice, its linked supporting pages and the email, in that order.

<a id="thread"></a>
**One invoice PDF and one attached email.** Keep both inside the original .eml and drop it once. Express puts the invoice first, the attached conversation second and the covering email last. If standard import or an older version held the message, turn on **Express merge** and drop the same original again. You can also use **Express PDF** if shown.

The attached email must be a readable `message/rfc822` part with a plain text or HTML body. Small inline signature images are supported within size limits. Additional documents inside that email, multiple attached emails and unclear groupings still need review. Only this workflow drops trailing invoice pages, and only when they have no text and render entirely white.

A single image-only PDF page can qualify when its subject or file name clearly identifies an invoice. Scanner cannot split multiple scanned pages in Express mode.

Express marks copies **EXPRESS · UNVERIFIED**. It skips OCR, field completion, receipt matching and amount checks. It cannot reliably detect names or payment instructions in images. Damaged or missing pages, unclear grouping, conflicting revisions, payroll holds and detected bank changes still block output. Keep the originals. Copies do not authorize posting or payment.

<a id="review"></a>
## Standard import and review

1. Leave **Express merge** off. Drag up to 50 exported `.eml` files anywhere in the workspace, up to 32 MiB each, or click **Choose emails**. If Outlook provides a shortcut or a `.msg` file, export the message as `.eml` and drag that file from Finder or File Explorer. Renaming a file does not convert it.
2. Check **Email history** for the message. The banner shows the latest batch. The dashboard counts the whole profile. Two separate imports can therefore show one item in the banner and two in history.
3. Click **Review** on the message. Scanner keeps a limited number of recent file references in memory. After reloading or for an older record, choose or drop **one original EML** when prompted. Scanner checks the SHA-256 hash on this device. A forwarded or re-exported copy may fail this check. Keep the original file and the browser history.
4. Read the email and inspect every attachment page. Only a single clearly identified, readable invoice with a positive total and confirmed invoice reference can proceed here when the only issue is missing metadata. Check each value against the source. If anything is unclear, stop and escalate.
5. Confirm the fields, click **Create PDF**, then **Download PDF**. The original history entry is updated in place. The PDF is a filing copy. Creating it does not approve an amount or authorize payment.

If standard creation is blocked, keep the evidence and follow your organization's review process. Scans, conflicting details, multiple invoices requiring manual grouping, unidentified pages, revised invoices, claim exceptions, bank warnings and payroll holds require separate handling. Use the approved local app for detailed review where appropriate. The external Supervisor sees totals only and cannot release a hold.

## Opening Scanner on a slow connection

- **Unlock right away.** Choose your `.scanner` file while the processing engine downloads. Once unlocked, you can search the current profile’s history, retrieve an archived PDF or export a CSV without waiting for the engine.
- **First import.** Selecting an eligible EML starts loading the PDF tools before the browser reads the message. If the download stops and you see **Nothing imported**, reconnect, choose **Retry** by the progress indicator, then select the emails again. An interrupted component download leaves email counts unchanged. The browser checks component integrity and can reuse encrypted copies across visits. An update, storage limits or browser settings can require a new download.
- **Keep your history.** Clearing site data can also remove the encrypted ledger and archived PDFs. Use the retry control if a component fails to load. The separate offline HTML file has all components built in. It does not share totals and may use a different browser storage area. Stay on the original HTTPS link and profile for the evaluation.

<a id="ocr"></a>
## Read scanned evidence locally

1. Use a **separate practice profile** with sharing off. With the Python dependencies installed, run `python tools/build_ocr_sample.py OCR-Test.eml` to create a fictional scan. Importing a test in the evaluation profile would affect its totals.
2. Turn off **Express merge** and enable **On-device OCR** before choosing emails. Recognition starts off after each reload. The first eligible batch with OCR enabled fetches an encrypted module of about 6.14 MB before reading the emails. It contains Tesseract and English and Simplified Chinese data. No image, text or email goes to an OCR service.
3. The browser checks up to eight weak-text pages in each email. It uses the results for classification and warning checks. Open **OCR text** in history. A local excerpt of up to 2,400 characters per page is searchable in the encrypted archive. OCR text, scores and names never enter the report or the CSV. Clearing local pilot data also clears these excerpts.
4. Compare names, numbers and totals against the original. A page average can hide a wrong digit. Mixed scripts, handwriting, skew, stamps, faint scans and image-only instructions can cause missed warnings. Blank or skipped scans remain unresolved. Standard mode sends scans to review even at high confidence. Express skips OCR and receipt controls and only creates eligible unverified copies.
5. Import a previously flagged scan without a PDF again with OCR enabled to update the row in place. An existing payroll or payment warning still blocks an Express retry. If a component fails to download, retry it and select the emails again.

## Scanner operating guide

1. Have the pilot owner deliver one private `.scanner` file directly to the designated scanner through an approved channel. Keep this file private and unchanged. Never put it in Git, a public link, a screenshot or a ticket. Anyone with a copy can unlock the same build. It does not establish a person's identity or enforce a single device.
2. Use an approved device and one regular Chrome or Edge profile. Open the exact HTTPS pilot URL above and choose the file. Keep only one pilot tab open. The browser unlocks the workspace and processes mail locally. Test with fictional records in a separate browser profile before starting the measured evaluation.
3. Drop authorized exported `.eml` files or use **Choose emails**. Up to 50 files per batch, 32 MiB each and 80 attachment pages per message. The browser reads text PDFs and supported single-frame images. It never connects to a mailbox. Save Outlook messages as EML first. MSG files, encrypted PDFs, nested mail and some image formats need separate handling.
4. Standard processing splits clearly identified invoices and checks eligible claims. For a quick copy, [use Express for invoices](#express) or turn it on for **Petty Cash**, **Employee Reimbursement** and **Cheque Request**. Requests need at least one readable PDF. Express combines their attachment pages in message order and appends the email headers and visible body text.
5. Use **Download PDF** to save a local copy. Files are flattened to pixels, including the email text. Keep the original EML and attachments for signatures, source text and audit. If the app detects a payroll hold, changed payment instructions or an incomplete attachment, ask the supervisor to check the original in a separate approved workspace. No supervisor controls are available here.
6. **Export summary CSV** before ending the evaluation. Lock when leaving. After 20 idle minutes the page reloads and requires the access file again. Clearing pilot data removes the pilot ledger and archived PDFs in this profile. It leaves the original EML and previously downloaded files in place.

## Management measures

Each export is a cumulative snapshot for one browser profile. The scanner’s local CSV also includes category totals and payroll holds. Use the Supervisor CSV to share just the 12 operational counters. Share the latest snapshot only. Do not add overlapping snapshots together. It includes a UTC timestamp and fixed metrics, without names, file paths, subjects, invoice numbers or amounts.

| Measure | Interpretation |
| --- | --- |
| Unique emails | Distinct EML byte sequences admitted to processing, including failures. Empty, oversized and non-EML inputs are skipped before admission. |
| With PDF / classified / linked / review / error | The current processing outcome for each unique email. Each email has one outcome. |
| Repeated imports | Counts skipped duplicates. A matching retry updates one history entry. Resends with different EML bytes can link to existing evidence. |
| PDF and page counts | New packages and output pages, including the email. One email may yield several PDFs. |
| Express | A subset of PDF count. Successful Express invoice retries leave the review queue. Earlier reviews for expense requests stay open. |
| Needs attention | Current reviews, retained prior reviews and processing errors. A fresh Express copy skips receipt checks and remains unverified, even when no review was opened. |
| Downloads | Requests initiated, including repeated downloads. The browser cannot confirm that the operator kept or opened the file. |
| Categories and payroll holds | Only in the Scanner’s local CSV. Excluded from the Supervisor API and CSV. |

## What crosses the network

The Scanner downloads encrypted program components from fixed paths on the same site. These requests carry no email data. The browser checks each component against its SHA-256 digest before using it, including when reading a cached copy.

The reporting service receives a strict allowlist of aggregate integers and records the time of the most recent change. It accepts no other reporting data. The Scanner never sends an email, subject, name, address, document, amount, invoice number, mail digest, file path, payroll flag or category. The access file itself stays on the computer. Requests use a separate derived bearer value for each role. Hosting providers can see ordinary HTTPS request metadata, including network address and timing. Totals for a small group can still be sensitive. Limit access accordingly.

The application keeps one active cumulative snapshot. Identical retries do not add counts. A drop in cumulative activity is rejected. If the scanner displays a conflict, return to the original profile and retry. Only one profile should publish. The service cannot combine work from several profiles or identify which person used a file. Do not use a second profile to reset a reporting period.

Turning off sharing stops future updates. It does not erase the last shared snapshot. Clearing site data can erase the local archive but leaves the server snapshot and previously downloaded files in place. Keep original EMLs and downloads under your organization’s retention policy. Before changing computers, export the latest report and arrange a controlled new reporting period with the service owner.

## IT handoff

The browser assets are built from this directory and [supervisor/](../supervisor). Review the [reporting service, installation and rotation procedure](../relay/README.md). Run a separate review build with a new fictional credential, never a production access file. For HTTPS deployment, include `pilot/dist/index.html` and the matching `pilot/dist/assets/` directory. Keep the standalone `pilot/dist/offline.html` separate. The sample demo contains only fictional mail. For shared PDFs, human approvals and corporate login use a separate [private team deployment](../docs/TEAM.md).

<a id="zh"></a>
## 两台电脑的使用方法

**可选本机 OCR。** 关闭极速模式，开启 **On-device OCR** 后再选择邮件。每次重新打开页面时默认关闭。首次启用并导入时，会在读取邮件前下载约 6.14 MB 的加密识别组件，英文及简体中文均在扫描员浏览器中识别。每封最多识别 8 个文字不足的页面。文字可辅助分类与风险提示，常规模式下扫描页仍需复核。

在历史中展开 **OCR 文字**，每页可搜索最多 2,400 字的本机加密摘录。识别文字和分数不写入统计或 CSV。须对照原件核实姓名、单号、金额和合计，特别注意混排、手写和模糊图片。旧版未出件的扫描异常可用同一原件重新导入以补做 OCR，仍只计一封。极速模式不做 OCR。已有薪资暂缓和收款警告继续有效。

请在关闭共享的独立练习配置中试用。安装 Python 依赖后可在项目根目录运行 `python tools/build_ocr_sample.py OCR-Test.eml` 生成虚构扫描件。

1. 指定扫描员使用 Chrome 或 Edge 普通窗口打开[扫描员入口](https://zeyongj.github.io/AP-AutoDownload/pilot/)，选择原有的 `.scanner` 文件。请只在一个正式用户配置中打开 **Share totals（共享统计）**。默认关闭，浏览器可保存这个选择。首次共享会包含该台账的历史活动。练习请使用独立配置并关闭共享。
2. 主管在自己电脑上打开[主管仪表盘](https://zeyongj.github.io/AP-AutoDownload/supervisor/)，选择独立的 `.supervisor` 文件。无需安装程序或连接邮箱。两个页面默认英文，可切换中文。访问文件可以复制，请分别私下交付、妥善保管，不要用编辑器改写。
3. 页面在前台时每 10 秒检查一次。**Last sync** 表示统计最后一次变化的时间。**Last successful check** 表示主管页面最后一次成功连接服务的时间。两者均不能证明扫描员在线。可手动刷新或导出最新汇总 CSV，不要累加多期快照。空闲 20 分钟后页面会锁定。
4. 扫描员拖入导出的 EML，每批最多 50 封，每封 32 MiB，附件合计最多 80 页。常规模式检查收据。可用[极速合并](#zh-express)处理普通发票及三类申请。零用金、员工报销和支票申请须含至少一份可读 PDF，附件按原顺序合并，最后附邮件正文。申请原有复核保留。请保留原件，妥善保管下载的 PDF。外网主管只能读汇总，不能打开凭证或解除暂缓。
5. 同步内容为 12 项整数计数。邮件、主题、人员资料、附件、金额、发票编号、文档摘要、薪资标记及分类均不传送。扫描员本地 CSV 含额外的分类及薪资暂缓计数，对外汇报请用主管端 CSV。服务记录最后一次统计变化时间，托管平台可见网络地址、请求时间等常规连接信息。小样本统计也须保密。
6. 断网时可在解锁的工作区查看归档。新导入需要处理组件就绪。共享已开启时，连接恢复或重新解锁后会补传最新汇总。若出现累计数回退提示，请回到原浏览器配置。关闭共享或清理本机数据不会删除已共享的快照。清理网站数据可能永久丢失本地加密档案。更换电脑或开始新一轮统计前，请联系负责人留存原汇总并安排切换。

<a id="zh-express"></a>
### 无需复核，直接下载发票 PDF

1. 使用原来的浏览器配置和 `.scanner` 文件打开外网 Scanner 网页版或单文件离线版。请继续使用原工作区，先开启 **Express merge（极速合并）**。
2. 拖入原始 `.eml` 文件。若发票已在待复核列表且尚无 PDF，即使旧版已试过极速合并，仍可重新拖入完全相同的原邮件。也可点对应记录旁的 **Express PDF（极速出件）**，按提示选择原件。成功后更新原记录，待复核数相应减少。已有 PDF 时直接下载原副本。
3. 在 **Email history（邮件记录）** 点 **Download PDF（下载 PDF）**，无需进入复核或勾选确认。若有多张发票，请按编号分别下载。每张可明确区分的发票各生成一份 PDF，依次包含发票、已匹配的附页和邮件正文。

<a id="zh-thread"></a>
**一份发票 PDF 和一封邮件作为附件。** 保留两个附件，直接拖入外层原始 .eml 一次。成品依次包含发票、随附邮件中的对话和外层邮件正文。若常规导入或旧版将该邮件暂缓，开启 **Express merge（极速合并）** 后重拖同一原件。若记录旁显示 **Express PDF（极速出件）**，也可直接点击。

随附邮件须为可读取的 `message/rfc822`，正文可为纯文本或 HTML。支持尺寸符合限制的内嵌签名图片。随附邮件中另有文件、附有多封邮件或归属不明时仍需复核。只有此流程会略去发票末尾没有文字且渲染后全白的页面。

纯图片 PDF 只有一页且主题或文件名明确标示为发票时，也可能直接出件。极速模式无法拆分多页扫描件。

极速副本注明 **EXPRESS · UNVERIFIED（未核验）**，跳过 OCR、字段完整性检查、收据匹配及金额核算。图片中的姓名和付款指示可能漏检。页面损坏或缺失、归属不明、同号修订内容冲突、薪资暂缓或检测到收款资料变更时仍会暂停出件。请保留原件。副本不能用作入账或付款批准。

<a id="zh-review"></a>
### 常规导入、复核与下载

1. 保持 **Express merge** 关闭。可把导出的 `.eml` 拖到页面任意位置，每批最多 50 封，每封不超过 32 MiB。也可点 **Choose emails**。如果 Outlook 只提供快捷方式或 `.msg`，请先导出为 `.eml`，再从访达或文件资源管理器拖入。修改扩展名无法转换格式。
2. 在 **Email history（邮件历史）** 找到邮件。提示条只显示最近一批的结果，仪表盘统计当前浏览器配置中的全部记录。若分两次各导入一封，提示条可以显示 1 封，历史中则有 2 封。
3. 点击该邮件旁的 **Review（复核）**。浏览器只在内存中临时保留最近少量待复核文件的引用。页面刷新后或打开旧记录时，如有提示，请只选择或拖入**对应的一封原始 EML**。浏览器在本机校验 SHA-256 摘要。转发或重新导出的副本可能与原件不一致。请保留原邮件文件和浏览器历史。
4. 阅读邮件，逐页查看附件。只有一张可明确识别且清晰可读的发票、总额为正、发票编号已核实且仅缺少部分字段时，才能在此复核归档。请逐项对照原件，如有疑问应暂停并上报。
5. 确认全部字段后，依次点 **Create PDF（生成 PDF）** 和 **Download PDF（下载 PDF）**。原历史记录会就地更新。归档副本不代表金额获批或付款授权。

常规模式下若仍不能生成 PDF，请保留凭据并按公司流程处理。扫描件、内容冲突、需要人工拆分的多张发票、归属不明的页面、修订件、申请异常、收款警告与薪资暂缓均需另行复核。必要时可使用获准的本机版查看详情。外网主管只能查看汇总，无法解除暂缓。

### 网速较慢时怎样操作

- 进入页面即可选择原 `.scanner` 文件。解锁后，处理引擎仍在后台下载时也能查阅历史、下载已归档的 PDF 或导出 CSV。
- 首次导入符合要求的 EML 时，浏览器先加载 PDF 组件，再读取邮件内容。若下载中断并提示“本批尚未导入”，请恢复网络，点进度条旁的 **Retry（重试）**，待工具就绪后重新选择邮件。组件下载中断不会增加邮件计数。请勿通过清除网站数据排障，以免丢失本机档案。
- 加密程序组件来自本站固定路径，请求不含邮件内容。浏览器使用前会核验 SHA-256 摘要，包括缓存的副本。版本更新、存储空间或浏览器设置都可能导致重新下载。
- 单文件离线版内含全部组件，不共享统计，存储区域可能与网页不同。正式评估请继续使用原网址和同一个浏览器配置。

[IT 部署说明](../relay/README.md) · [内网团队服务](../docs/TEAM.md#zh)
