# Auto Download · Live totals / 外网实时统计

[Express invoice downloads / 发票极速下载](../docs/scanner-express.png) · [Email history / 邮件记录](../docs/scanner-history.png) · [Review / 发票复核](../docs/scanner-review.png) · [On-device OCR example with a fictional scan / 虚构扫描件的本机识别示例](../docs/ocr-sample.png)

[Scanner](https://zeyongj.github.io/AP-AutoDownload/pilot/) · [Supervisor](https://zeyongj.github.io/AP-AutoDownload/supervisor/) · [中文说明](#zh) · [Fictional demo](https://zeyongj.github.io/AP-AutoDownload/demo/) · [Private team setup](../docs/TEAM.md)

## Assign the initial managed seats

Use the hosted Scanner and Supervisor links above. Each page opens in English and can switch to Chinese. No application installation or mailbox connection is needed. An enabled file can be used by anyone with an exact copy. Deliver files separately through approved private channels, never in Git, a shared folder or a ticket. Keep the assignment record private.

| Who | File | Open |
| --- | --- | --- |
| First operator | `Scanner-1.scanner` | Scanner |
| Second operator | `Scanner-2.scanner` | Scanner |
| Third operator | `Scanner-3.scanner` | Scanner |
| Owner processing mail | `General.scanner` | Scanner |
| Owner managing the team | `Owner.supervisor` | Supervisor |

1. **Choose one working profile per seat.** Use a regular Chrome or Edge profile on an approved device. Unlock with the assigned file and check the seat label before importing. Managed seats require a connection and **Automatic reporting**. Each sends only the 12 workload counts described below. Use the fictional demo for practice.
2. **Compare work.** On your own computer, choose `Owner.supervisor`. In **Work by scanner**, select a seat to view all 12 counters. The team total includes General and previous work from revoked seats. The separate legacy figure is excluded. Export the latest CSV for a cumulative comparison. Assign each email to one person. A message processed on two seats counts twice.
3. **Read the timestamps.** The visible dashboard checks every ten seconds. The last report change and the last successful check can differ. Neither confirms presence or hours worked. Background tabs, suspended devices, connection loss and processing time can delay updates. Lock before leaving. The workspaces lock after 20 idle minutes.
4. **Keep document access local.** The owner can see the reports and manage seats. Open Scanner with `General.scanner` for your own mail. This creates a separate archive. Owner access does not open anyone's mail or PDFs, release holds or change counts.

<a id="add-scanner"></a>
### Add a Scanner on the hosted site

1. Open **Supervisor** with `Owner.supervisor`. Have your own enabled `General.scanner` file ready. The original read-only Supervisor cannot issue seats. Keep both Owner and General private.
2. Select **Add scanner**, then **Choose General.scanner**. Choose your General file and select **Create & download**. The browser uses General as a local template, generates a separate credential and registers the new seat. No one needs to enter an employee name.
3. Verify the file was saved. If the automatic download is blocked, use the save link before dismissing the result, locking the page or revoking the seat. The service cannot return a copy of the file. If you have no saved copy, refresh the dashboard and check for a new seat before trying again. Revoke any issued seat with a missing file.
4. Send only the new file and the [Scanner link](https://zeyongj.github.io/AP-AutoDownload/pilot/) to the assigned person over an approved channel. Ask them to confirm the seat number. Record who received it and verify that their workload appears separately.

Scanner 1 to 3 are the original seats. General occupies slot 4. The first additional file is `Scanner-5.scanner`. The pilot supports 100 slots including General. Revoked numbers remain reserved to preserve history. Restore an existing seat only if the original file is still under the assigned person's control.

### Revoke or restore one seat

- Check the seat against your assignment record. Choose **Revoke**, verify the seat in the confirmation and select **Revoke access**. Check that its status changed. Other seats continue working. If a second owner made a change, refresh the current status before acting again.
- The service rejects further unlocks and reports for that seat immediately. The standard Scanner rechecks every 30 seconds, on return to the page and before imports and downloads. A suspended tab can take longer to respond. If verification fails, the workspace locks. Reconnect and unlock again.
- **Restore** and **Restore access** let every copy of that same file work again. To deal with a lost or exposed file, leave it revoked and ask IT to replace it. Existing counts remain. Revocation cannot erase local data, recall downloads or invalidate a copy of the software someone has already obtained.
- A managed access file cannot open the standalone offline Scanner. Keep older Scanner files and copies separate from staff using managed seats.

### Existing single-browser pilot

Use the original private `.scanner` and its original browser profile to open the existing archive. **Share totals** is optional for this original Scanner only. It starts off, remembers your choice if local storage is available and includes earlier ledger activity when enabled. The original `.supervisor` can read and export only the legacy totals. Neither original file gains management rights. The legacy offline edition has no reporting or remote revocation.

<a id="outlook"></a>
## Drop messages from Outlook

1. Unlock Scanner and drag a message from Outlook onto the workspace. The browser must provide the email file or the complete RFC 822 message. Scanner can also read some files that arrive late or lack an extension.
2. If you get a link or no file, save the original message as `.eml` or `.msg`. Drop the saved file or select **Choose emails**. To paste, copy the file in File Explorer or Finder, click outside text fields in Scanner and press **Ctrl+V** or **Command+V**. The browser must supply the file. Copied text and links do not work. Scanner never follows a shortcut or fetches mail.
3. Use up to 50 messages per batch and 32 MiB per message. Supported Unicode MSG files need a plain text or HTML body and attachments stored in the file. For RTF-only mail, export an EML with readable text. Obtain complete attachments if the email links to cloud files. Renaming the file cannot convert it.
4. Keep the exact original for review or a later download. These Outlook options apply to the hosted and standalone Scanner. Desktop and [private team](../docs/TEAM.md) imports also accept saved EML and supported Unicode MSG files. The private team site uses company sign-in and its own roster.

<a id="conversion"></a>
## Convert HTML, Word and Excel in Scanner

Open **Automatic conversion · HTML, Word and Excel** in the import area for details. Drop or choose the exported EML or supported MSG. Include the actual attachments in the message. A sharing link alone cannot supply a document. Standard and Express modes both convert automatically.

- HTML tables, lists, quoted replies and supported CID images print with the covering email. Remote images, fonts and styles stay blocked.
- Word `.docx` supports lists, tables, explicit page breaks and embedded PNG or JPEG images. Simple headers and footers appear once each.
- Excel `.xlsx` preserves visible sheet order, merged cells, supported numeric formats and static logos. Verify totals independently. Saved formula results can be stale and the renderer never recalculates them.
- Word 97–2003 `.doc` supports main text and simple tables. Excel 97–2003 `.xls` supports basic BIFF8 worksheets and stored formula results. Headers, footnotes, drawings or unsupported cell records can block older formats.

Use **Email history** to preview the PDF or open **Review**. For protected files, see [Open protected attachments](#protected). For macros, missing results or unsupported objects, obtain a complete readable replacement. Keep the original file for comparison.

The hosted Scanner and standalone build process files inside the browser. They need neither a Graph connection nor an Office installation. Existing seat checks still apply. Sharing sends counts only.

<a id="compact"></a>
## Compact PDFs

- Use the PDF bookmarks to find the invoice and emails. Email text is searchable. Scanner reduces excess spacing and hides redundant tracking links. The layout adapts to the content, so the same format can produce seven pages for one email and a different number for another.
- Supported static invoice pages keep their text and vector graphics. Scanner renders other pages as images. Keep the original files for digital signatures and any interactive content.
- For an eligible older Express record, choose **Compact PDF** and reselect the exact original file. The browser downloads a new copy. Only the download counter increases. The archived PDF, existing downloads, email count and recorded page count stay unchanged.

<a id="express"></a>
## Download invoice PDFs without review

1. Open Scanner with your assigned `.scanner` file. Only legacy credentials support the standalone edition. Keep using the same browser profile and workspace as before. Turn on **Express merge** before importing.
2. Drop the original emails onto the workspace. If an invoice is pending with no PDF, drop the exact original again, even if you tried Express in an older version. Alternatively, choose **Express PDF** on the eligible row and supply the original if prompted. A successful invoice retry updates that row and removes it from the review count. If a PDF already exists, use that copy.
3. In **Email history**, click **Download PDF**. For multiple invoices, choose each numbered download. No review or confirmation box is required. Each identifiable invoice gets a separate PDF containing the invoice, its linked supporting pages and the email, in that order.

<a id="photos"></a>
**One invoice PDF with photos.** Drop the original email once with **Express merge** on. Scanner places the invoice first even if a photo was attached first. Each supporting photo gets one page, in attachment order. The email comes last. Use the **Invoice**, **Supporting photos** and **Source email** bookmarks to check each section. Small supported signature graphics stay with the email.

- Include one clearly identifiable invoice PDF and separate supporting photos such as JPEG or PNG files. Scanner looks for camera filenames or a reference to photos in the filename, subject or current message.
- For a one-page scan, the subject, PDF filename or current message must clearly identify the invoice. Express skips OCR. Check the scan and photos against the originals.
- Multiple PDFs with photos, possible extra documents and unclear groupings still need review. Standard mode keeps scans in review. For an eligible scan held in an earlier version, retry once with the same original using **Express PDF** or **Express merge**.

<a id="thread"></a>
**One invoice PDF and one attached email.** Keep both inside the original email and drop it once. Express puts the invoice first, the attached conversation second and the covering email last. If standard import or an older version held the message, turn on **Express merge** and drop the same original again. You can also use **Express PDF** if shown.

Scanner accepts one attached `message/rfc822` email in EML or one embedded message in a supported MSG. The attached email needs plain text or HTML. Small inline signature images are supported within size limits. Additional documents inside that email, multiple attached emails and unclear groupings still need review. Only this workflow drops trailing invoice pages, and only when they have no text and render entirely white.

A single image-only PDF page can qualify when its subject or file name clearly identifies an invoice. Scanner cannot split multiple scanned pages in Express mode.

New Express copies display **EXPRESS MODE** and use `EXPRESS_MODE_*.pdf` filenames. They remain unverified. Express skips OCR, field completion, receipt matching and amount checks. It cannot reliably detect names or payment instructions in images. Damaged or missing pages, unclear grouping, conflicting revisions, payroll holds and detected bank changes still block output. Keep the originals. Copies do not authorize posting or payment.

<a id="review-copy"></a>
## Global Express mode

1. Unlock the same browser profile and switch on **Global Express mode**. The switch starts off and is remembered for this Scanner when local preferences are available. It works independently of **Express merge**, which is for filing eligible invoices and requests.
2. New reviews get a temporary copy when the complete email is readable. In **Email history**, narrow the results by search if needed. Choose **Download copy** or **Create review PDF** for one email. **Download ZIP** processes up to 50 available cases in the results, including those below **Show more**. Keep each ZIP within 128 MiB. Narrow the search or select fewer originals for larger exports.
3. After a lock, reload or cache eviction, use **Choose originals** to match up to 50 files and download that selection. Selecting the wrong email does not import it. You can also drop pending originals back in the main workspace, where new mail is imported normally. A re-export may have different bytes. Keep the originals.
4. Every PDF represents one email, including any recognizable invoice documents first, then estimates, other source pages, one supported attached email and the covering message. Multi-invoice copies stay together. Compare the short reference beside a ready row with the **EXPRESS_REVIEW_** filename. Every page carries a warning. Review status, stored evidence, payment authorization and reported counts stay unchanged. Protect downloaded files.
5. A complete copy means every available source was included. It cannot establish that a sender included a missing page or that a total is correct. No additional OCR is performed for copies. Existing payroll holds, detected changes of payment details, unsupported content, unreadable or restricted documents and size limits can prevent a download. See the row for the reason. Other eligible cases can still be downloaded.

<a id="protected"></a>
### Open protected attachments

1. Confirm you may open the document and save an unencrypted review copy. Enable **Global Express mode** before import or choose **Create review PDF** on the pending row. If prompted, provide the same original email. Regular processing and **Express merge** leave protected items in review.
2. Check the filename and short attachment reference. Enter the authorized file opening password and choose **Open attachment**. Repeat for other protected files. Never enter a mailbox password or sign-in code. The browser can open supported PDF, `.doc`, `.xls`, `.docx` and `.xlsx` files. Some legacy encryption and rights-managed formats remain unsupported. PDFs must permit printing, copying and assembly.
3. Choose **Skip email** if you lack permission or the password. A failed or skipped attachment excludes that entire email. Other eligible cases can proceed. Verify the password through an approved channel before retrying. Request an authorized export for documents that cannot be opened or rendered in full.
4. Choose **Download copy** when ready. Compare against the originals. The PDF and ZIP are unencrypted. Keep downloads in approved storage.

**Office tools unavailable?** Reconnect, keep **Global Express mode** on and return to **Email history**. Choose **Create review PDF** for the pending email. If you see **Choose original**, select the same original EML or MSG. Enter the authorized password again when prompted.

Passwords stay in this browser. The Supervisor receives counts only. Remembering a password is optional and limited to an exact attachment in this tab. **Forget attachment passwords** clears remembered passwords and temporary copies. Locking, reloading or turning off Global Express also clears them. Saved downloads remain on the device.

## Compare an invoice, estimate and attached email

Use this option in the external Scanner when one email contains one invoice PDF, one estimate or quote PDF and one attached email. The attached email may itself contain one PDF. Scanner checks messages attached as `message/rfc822` or as an `.eml` file labelled `application/octet-stream`.

1. In **Email history**, open **Review** on the existing row. This works for older unsupported records too. If prompted, select the exact original covering email with all attachments. Do not import a new copy.
2. Choose **Download review copy** if available. The PDF contains the full invoice, the estimate, the enclosed report if present, the attached conversation and finally the covering email. A warning on every page identifies the copy as unsuitable for payment.
3. If the subject and invoice numbers differ, verify the reference with the sender. Check whether the invoice was also sent separately. Keep the estimate out of the payable total.

Review stays open in both modes. Scanner neither files this copy nor counts it as a PDF or download on the dashboard. Protect the file in your downloads folder. If the button is unavailable, keep the originals and follow your review process. Bank or payroll holds, unreadable files and unsupported combinations can block the copy.

<a id="review"></a>
## Standard import and review

1. Leave **Express merge** off. [Drop emails from Outlook or your computer](#outlook), or click **Choose emails**.
2. Check **Email history** for the message. The banner shows the latest batch. The dashboard counts the whole profile. Two separate imports can therefore show one item in the banner and two in history.
3. Click **Review** on the message. Scanner keeps a limited number of recent file references in memory. After reloading or for an older record, choose or drop **one original EML or MSG file** when prompted. Scanner checks the SHA-256 hash on this device. A forwarded or re-exported copy may fail this check. Keep the original file and the browser history.
4. Read the email and inspect every attachment page. Only a single clearly identified, readable invoice with a positive total and confirmed invoice reference can proceed here when the only issue is missing metadata. Check each value against the source. If anything is unclear, stop and escalate.
5. Confirm the fields, click **Create PDF**, then **Download PDF**. The original history entry is updated in place. The PDF is a filing copy. Creating it does not approve an amount or authorize payment.

If standard creation is blocked, keep the evidence and follow your organization's review process. Scans, conflicting details, multiple invoices requiring manual grouping, unidentified pages, revised invoices, claim exceptions, bank warnings and payroll holds require separate handling. Use the approved local app for detailed review where appropriate. The external dashboard has no document access or hold release control.

## Opening Scanner on a slow connection

- **Unlock right away.** Choose your `.scanner` file while the processing engine downloads. Once unlocked, you can search the current profile’s history, retrieve an archived PDF or export a CSV without waiting for the engine.
- **First import.** Selecting an eligible email starts loading the PDF tools before the browser reads the message. If the download stops and you see **Nothing imported**, reconnect, choose **Retry** by the progress indicator, then select the emails again. If the batch never starts, email counts stay unchanged.
- **Office password tools.** Scanner loads these once per session, only after you select **Open attachment** for a protected Word or Excel file. Skipping the prompt, opening a protected PDF, reading an unencrypted Office file or using OCR does not load these tools. [Retry a pending copy](#protected) if the download fails. The browser can reuse verified, encrypted components across visits. Updates, storage limits or browser settings can require another download.
- **Keep your history.** Clearing site data can also remove the encrypted ledger and archived PDFs. For legacy credentials only, the separate offline HTML file includes all four components and needs no component downloads. It does not share totals and may use a different browser storage area. Stay on the original HTTPS link and profile for the evaluation.

<a id="ocr"></a>
## Read scanned evidence locally

1. Use a separate test deployment or a legacy practice profile with sharing off. With the Python dependencies installed, run `python tools/build_ocr_sample.py OCR-Test.eml` to create a fictional scan. Importing a test in the evaluation profile would affect its totals.
2. Turn off **Express merge** and enable **On-device OCR** before choosing emails. Recognition starts off after each reload. The first eligible batch with OCR enabled fetches an encrypted module of about 6.14 MB before reading the emails. It contains Tesseract and English and Simplified Chinese data. No image, text or email goes to an OCR service.
3. The browser checks up to eight weak-text pages in each email. It uses the results for classification and warning checks. Open **OCR text** in history. A local excerpt of up to 2,400 characters per page is searchable in the encrypted archive. OCR text, scores and names never enter the report or the CSV. Clearing local pilot data also clears these excerpts.
4. Compare names, numbers and totals against the original. A page average can hide a wrong digit. Mixed scripts, handwriting, skew, stamps, faint scans and image-only instructions can cause missed warnings. Blank or skipped scans remain unresolved. Standard mode sends scans to review even at high confidence. Express skips OCR and receipt controls and only creates eligible unverified copies.
5. Import a previously flagged scan without a PDF again with OCR enabled to update the row in place. An existing payroll or payment warning still blocks an Express retry. If a component fails to download, retry it and select the emails again.

## Scanner operating guide

1. Have the pilot owner deliver one private `.scanner` file directly to the designated scanner through an approved channel. Keep this file private and unchanged. Never put it in Git, a public link, a screenshot or a ticket. Anyone with a copy can use that credential while enabled. It does not establish a person's identity or enforce a single device.
2. Use an approved device and one regular Chrome or Edge profile. Open the exact HTTPS pilot URL above and choose the file. Keep only one pilot tab open. The browser unlocks the workspace and processes mail locally. Use a separate test deployment for file-based practice. Managed files report automatically even in a new profile.
3. Drop authorized emails or use **Choose emails**. Up to 50 files per batch, 32 MiB each and 80 attachment pages per message. The browser reads text PDFs and supported single-frame images. It never connects to a mailbox. For [Outlook messages](#outlook), keep an export of each original file. For encrypted PDF and Office attachments, [use Global Express mode](#protected). Request readable replacements for unsupported images.
4. Standard processing splits clearly identified invoices and checks eligible claims. For a quick copy, [use Express for invoices](#express) or turn it on for **Petty Cash**, **Employee Reimbursement** and **Cheque Request**. Requests need a readable PDF or a supported Word or Excel file. Express combines their attachment pages in message order and appends the email headers and visible body text.
5. Use **Download PDF** to save a local copy. Keep the original email and attachments for signatures, source text and audit. If the app detects a payroll hold, changed payment instructions or an incomplete attachment, ask the supervisor to check the original in a separate approved workspace. No supervisor controls are available here.
6. **Export summary CSV** before ending the evaluation. Lock when leaving. After 20 idle minutes the page reloads and requires the access file again. Clearing browser site data removes the pilot ledger and archived PDFs in this profile. It leaves the original messages and previously downloaded files in place.

## Management measures

The Scanner CSV includes local category totals and payroll holds. For workload reporting, use the Owner CSV with seat labels, access status, timing and 12 operational counters. Report only the latest snapshot. Do not add overlapping snapshots, or add the team total to the individual rows. Access files identify seats and cannot establish who used them.

| Measure | Interpretation |
| --- | --- |
| Unique emails | Distinct message byte sequences admitted to processing, including failures. Empty, oversized or unrecognized file types are skipped. Exporting the same email as EML and MSG can produce two records. |
| With PDF / classified / linked / review / error | The current processing outcome for each unique email. Each email has one outcome. |
| Repeated imports | Counts skipped duplicates. A matching retry updates one history entry. Resends with different message bytes can link to existing evidence. |
| PDF and page counts | New packages and output pages, including the email. One email may yield several PDFs. |
| Express | A subset of PDF count. Successful Express invoice retries leave the review queue. Earlier reviews for expense requests stay open. |
| Needs attention | Current reviews, retained prior reviews and processing errors. A fresh Express copy skips receipt checks and remains unverified, even when no review was opened. |
| Downloads | Requests for filed PDFs, including repeat downloads and **Compact PDF** copies. **Download review copy** is excluded. The browser cannot confirm that the operator kept or opened the file. |
| Categories and payroll holds | Only in the Scanner’s local CSV. Excluded from the Supervisor API and CSV. |

## What crosses the network

The Scanner downloads encrypted program components from fixed paths on the same site. The static host can see which component was requested and when, including requests for `office-<sha>.bin`. The hash identifies the program component. These requests carry no email data, attachment names or file passwords. The browser checks each component against its SHA-256 digest before using it, including when reading a cached copy. Component requests do not go to the reporting service.

The service accepts only the 12 defined integers in a workload report. It records the time of the most recent change per seat. Registration sends the new seat number, a verifier hash and an encrypted access grant. A separate Owner action sends the seat number, requested access state and current access version. Requests use derived bearer values. A managed Scanner also requests its own encrypted access grant. Access files stay on the device. No email text, names, addresses, attachments, PDFs, invoice numbers, amounts, mail digests, file paths, payroll flags or categories enter the report. Providers can see ordinary network metadata, including addresses and timing. Limit access to small-group reports.

Identical retries do not add counts. A drop in cumulative activity is rejected. If the Scanner displays a conflict, use the original profile. Two profiles reporting for the same seat cannot be combined. Before changing computers, export the latest report and arrange a controlled transition with the service owner.

Disabling access, stopping legacy sharing or clearing site data leaves the latest server snapshot in place. Clearing site data may erase the local encrypted archive. Retain original messages and saved downloads under the organization's retention policy.

## IT handoff

The build uses Python 3 to run [build_office.py](build_office.py). It verifies SHA-256 hashes for the Office libraries, Pyodide dependencies and license material before bundling them. For an offline build, set `AD_OFFICE_CACHE` to an approved copy of the complete `node_modules/.cache/office` directory from a matching build. A missing or mismatched artifact stops the build. The deployed Scanner uses bundled libraries and does not send documents or passwords to package providers.

The browser assets are built from this directory and [supervisor/](../supervisor). Review the [reporting service, installation and rotation procedure](../relay/README.md). Run a separate review build with a new fictional credential, never a production access file. For HTTPS deployment, publish `pilot/dist/index.html` with its four matching assets in `pilot/dist/assets/` (engine, PDF, OCR and Office). Existing `.scanner` and `.supervisor` files and managed seat grants remain valid. This change requires no reporting service update. Keep the standalone `pilot/dist/offline.html` separate. The sample demo contains only fictional mail. For shared PDFs, human approvals and corporate login use a separate [private team deployment](../docs/TEAM.md).

<a id="zh"></a>
## 分配初始受管席位

使用[扫描员入口](https://zeyongj.github.io/AP-AutoDownload/pilot/)和[主管仪表盘](https://zeyongj.github.io/AP-AutoDownload/supervisor/)。无需安装程序或连接邮箱。页面默认英文，可切换中文。任何持有有效凭证副本的人都能使用该权限。通过获批的私密渠道分别交付原件，勿放入仓库、共享文件夹或工单。人员与席位对应表另行妥善保管。

| 使用者 | 文件 | 打开位置 |
| --- | --- | --- |
| 第一名扫描员 | `Scanner-1.scanner` | Scanner |
| 第二名扫描员 | `Scanner-2.scanner` | Scanner |
| 第三名扫描员 | `Scanner-3.scanner` | Scanner |
| 管理者自己处理邮件 | `General.scanner` | Scanner |
| 管理者查看工作量及管理权限 | `Owner.supervisor` | Supervisor |

1. 每席固定一个获批设备上的 Chrome 或 Edge 普通浏览器配置。用对应文件解锁，导入前检查席位名称。受管席位需联网，会自动上报 12 个计数。练习请用虚构演示，换浏览器配置不会关闭自动上报。
2. 用 `Owner.supervisor` 打开仪表盘。在 **Work by scanner** 点席位名称可查看全部 12 项计数。团队合计含 General 及已撤销席位的历史工作量，旧版汇总单列。只用最新累计 CSV，勿再累加分项或前期快照。各席位独立查重，同一原件在两席处理会计两次。请每封只分配一次。
3. 仪表盘在前台每 10 秒检查一次。上次数据变化与上次成功检查时间可能不同。后台页面、电脑休眠或网络中断会延迟更新。这些时间不能证明员工在岗或实际工时。离开前请锁定，页面空闲 20 分钟后会自动锁定。
4. 管理者自己导入邮件时，在 Scanner 用 `General.scanner` 打开独立档案。主管仪表盘无法读取原件、解除暂缓或改变计数。

<a id="zh-add-scanner"></a>
### 在外网新增扫描员

1. 用 `Owner.supervisor` 打开主管仪表盘，备好自己已启用的 `General.scanner`。旧版只读主管无法发放席位。请单独保管 Owner 和 General 两份文件。
2. 依次选择 **Add scanner** 和 **Choose General.scanner**。选取 General 文件后点 **Create & download**。浏览器以 General 为本机模板，为新席位生成独立凭证并登记。无需输入员工姓名。
3. 检查文件已成功保存。若自动下载受阻，请在关闭结果、锁定页面或撤销席位前点保存链接。服务端无法补发原文件。若未保存，重试前先刷新主管仪表盘，核对是否已新增席位。对已发放但找不到文件的席位，请撤销访问。
4. 通过获批的私密渠道，只将新文件和[扫描员网址](https://zeyongj.github.io/AP-AutoDownload/pilot/)交给指定人员。请对方核对席位编号。另行记录分配关系，并检查仪表盘能独立显示该席位的工作量。

前 3 席为初始扫描员，General 占第 4 席。首份新增凭证为 `Scanner-5.scanner`。含 General 在内最多 100 席。为保留历史，已撤销的编号不会重新分配。仅在原文件仍受指定人员控制时恢复原席位。

### 单独撤销或恢复访问

- 对照分配表核对席位，点 **Revoke**，在确认框核实席位后点 **Revoke access**。检查目标席位状态。其他席位继续工作。若有并发更改，请刷新后再判断。
- 服务立即拒绝该席位后续解锁和上报请求。正常运行的 Scanner 每 30 秒、返回页面时及导入和下载前复查权限。浏览器挂起时可能延后。验证失败会锁定，请联网后重新解锁。
- 点 **Restore** 并确认 **Restore access** 后，原凭证及其副本都将重新有效。若文件丢失或泄露，请保持撤销并联系 IT 更换。原统计保留。撤销无法远程清除本机资料、收回已下载的文件或使他人已取得的程序副本失效。
- 受管文件不能打开单文件离线版。请勿向受管席位的使用者分发旧凭证。

### 原单人试用版

旧版用原 `.scanner` 文件在原浏览器配置打开已有档案。仅原有扫描员可选择是否启用 **Share totals**。默认关闭，浏览器可记住开关，首次共享包含历史活动。原 `.supervisor` 只能查看和导出旧版汇总。两份旧凭证均无团队管理权限。旧版离线副本不共享统计，也无法远程撤销。

### 数据范围与留存

各席位上报 12 个整数，涵盖去重邮件、处理结果、未结复核、重复跳过、PDF、页数、极速副本和下载请求。新增席位时发送新席位号、校验哈希与加密授权。管理者变更权限时仅提交席位号、访问状态及权限版本。受管席位用派生令牌请求自己的加密授权。凭证原件、邮件、姓名、附件、PDF、金额、发票编号、文档摘要、薪资标记及分类留在本机。扫描员本地 CSV 含额外的分类及薪资暂缓计数，对外汇报请用主管端 CSV。服务记录最后一次统计变化时间，托管平台可见网络地址、请求时间等常规连接信息。小样本统计也须保密。

核对副本不计入 PDF 数、页数或下载请求。重复上报不会累加，累计数回退会被拒绝。若有冲突，请回到原浏览器配置。撤销、关闭旧版共享或清理本机数据均不会删除已共享的快照。清理网站数据可能永久丢失本机加密档案。更换电脑或开始新一轮统计前，请联系负责人留存原汇总并安排切换。

### 本机 OCR 和工作流程

关闭极速模式，开启 **On-device OCR** 后再选择邮件。首次使用约需下载 6.14 MB 的加密组件，每封最多识别 8 页英文或简体中文扫描页。展开历史里的 **OCR 文字**，可逐页核对最多 2,400 字的本机加密摘录。识别文字和分数不会写入统计或 CSV。扫描件在常规模式下仍需复核。旧版未出件的扫描异常可用同一原件再导入以补做 OCR，仍只计一封。极速模式不做 OCR。已有薪资暂缓和收款警告继续有效。

如需练习 OCR，请使用隔离测试部署，或关闭共享的旧版练习配置。在已安装 Python 依赖的项目中运行 `python tools/build_ocr_sample.py OCR-Test.eml` 可生成虚构扫描件。

扫描员[从 Outlook 或电脑拖入邮件](#zh-outlook)，每批最多 50 封，每封 32 MiB，附件合计最多 80 页。常规模式检查收据。可用[极速合并](#zh-express)处理普通发票及三类申请。零用金、员工报销和支票申请须含至少一份可读 PDF 或受支持的 Word 或 Excel 文件，附件按原顺序合并，最后附邮件正文。申请原有复核保留。请保留原件，妥善保管下载的 PDF。

<a id="zh-outlook"></a>
### 从 Outlook 拖入邮件

1. 解锁 Scanner，把 Outlook 邮件拖到工作区任意位置。浏览器须提供邮件文件或完整 RFC 822 原文。部分延迟到达或缺少扩展名的邮件文件也可导入。
2. 若只收到链接或没收到文件，将原邮件另存为 `.eml` 或 `.msg`，再拖入或点 **Choose emails**。也可在文件资源管理器或 Finder 中复制该文件，在 Scanner 输入框以外的位置点击，再按 **Ctrl+V** 或 **Command+V**。浏览器须提供文件本身，复制文字或链接无效。Scanner 不跟随快捷方式，也不会连接邮箱取信。
3. 每批最多 50 封，每封最多 32 MiB。支持的 Unicode MSG 须含纯文本或 HTML 正文，附件须保存在文件内。若只有 RTF 正文，请导出带可读正文的 EML。若只有云端链接，请取得完整附件。更改扩展名无法转换格式。
4. 请保留当初导入的原始文件。同一封邮件导出为 EML 和 MSG 后，文件内容不同，可能计为两封。以上功能适用于外网及单文件 Scanner。本机和[内网团队版](../docs/TEAM.md#zh)也可导入已保存的 EML 或受支持的 Unicode MSG。内网使用公司身份认证及独立的人员名单。

<a id="zh-conversion"></a>
### 在 Scanner 转换 HTML、Word 和 Excel

在导入区展开 **自动转换 HTML 正文、Word 及 Excel 附件** 可查看说明。拖入或选择完整的 EML 或支持的 MSG，确保附件保存在邮件内。仅有共享链接时请先取得完整文件。常规和极速模式均自动转换。

- HTML 表格、列表、引用回复和支持的 CID 图片随邮件正文排版。程序不加载远程图片、字体或样式。
- Word `.docx` 支持列表、表格、显式分页符及内嵌 PNG 或 JPEG 图片。简单页眉、页脚各显示一次。
- Excel `.xlsx` 保留可见工作表顺序、合并单元格、支持的数字格式和静态标志图。公式只显示上次保存的结果，可能过时。程序不重算，请独立核对总额。
- Word 97–2003 `.doc` 支持主文档正文和简单表格。Excel 97–2003 `.xls` 支持基本 BIFF8 工作表及已保存的公式结果。旧文件中的页眉、脚注、图形或不支持的单元格类型可能阻止转换。

在 **邮件历史** 预览 PDF 或打开 **复核**。受保护文件请参阅[打开受保护附件](#zh-protected)。遇到宏、缺少公式结果或不支持的对象，请索取可读的完整补件，并保留原件核对。

外网及单文件 Scanner 都在浏览器内转换，无需接入 Graph 或安装 Office。原有席位验证照常生效。共享统计只发送计数。

<a id="zh-compact"></a>
### 紧凑排版

- 可用 PDF 书签定位发票和邮件，正文可搜索。Scanner 压缩多余空行并隐藏重复的跟踪链接。七页是排版示例，实际页数取决于内容。
- 符合条件的静态发票页保留文字和矢量图形，其他页面转为图像。请保留原件，以便核对数字签名和交互内容。
- 在符合条件的旧极速记录点 **Compact PDF（紧凑版 PDF）**，重新选择当初导入的同一文件，即可下载紧凑版。只增加下载计数。原归档 PDF、已下载文件、邮件数和原页数保持不变。

<a id="zh-express"></a>
### 无需复核，直接下载发票 PDF

1. 使用固定浏览器配置和对应 `.scanner` 文件打开 Scanner。单文件离线版仅支持旧凭证。请继续使用原工作区，先开启 **Express merge（极速合并）**。
2. 拖入原始邮件文件。若发票已在待复核列表且尚无 PDF，即使旧版已试过极速合并，仍可重新拖入完全相同的原邮件。也可点对应记录旁的 **Express PDF（极速出件）**，按提示选择原件。成功后更新原记录，待复核数相应减少。已有 PDF 时直接下载原副本。
3. 在 **Email history（邮件记录）** 点 **Download PDF（下载 PDF）**，无需进入复核或勾选确认。若有多张发票，请按编号分别下载。每张可明确区分的发票各生成一份 PDF，依次包含发票、已匹配的附页和邮件正文。

<a id="zh-photos"></a>
**一份发票 PDF 和多张照片。** 开启 **Express merge（极速合并）**，拖入原邮件一次。即使照片排在附件列表最前面，成品也会先放发票，再按原附件顺序每页放一张照片，最后附邮件正文。可用 **Invoice**、**Supporting photos** 和 **Source email** 三个书签逐项核对。符合条件的内嵌签名小图保留在邮件中。

- 邮件应含一份可明确识别的发票 PDF 和独立的照片附件，例如 JPEG 或 PNG。Scanner 会检查文件名是否符合相机命名习惯，或文件名、主题、本次来信是否提到照片。
- 对于单页扫描件，邮件主题、PDF 文件名或本次来信须明确指出所附文件是发票。极速合并跳过 OCR，请对照原件检查扫描件和照片。
- 照片配有多份 PDF、疑似另有单据或归属不明时仍需复核。常规模式下扫描件仍会进入复核。旧版暂缓的扫描件若符合条件，可用同一原件通过 **Express PDF（极速出件）** 或 **Express merge（极速合并）** 重试一次。

<a id="zh-thread"></a>
**一份发票 PDF 和一封邮件作为附件。** 保留两个附件，直接拖入外层原邮件一次。成品依次包含发票、随附邮件中的对话和外层邮件正文。若常规导入或旧版将该邮件暂缓，开启 **Express merge（极速合并）** 后重拖同一原件。若记录旁显示 **Express PDF（极速出件）**，也可直接点击。

支持一封 EML 内的 `message/rfc822` 邮件或符合条件的 MSG 内的一封嵌入邮件。随附邮件须有纯文本或 HTML 正文。支持尺寸符合限制的内嵌签名图片。随附邮件中另有文件、附有多封邮件或归属不明时仍需复核。只有此流程会略去发票末尾没有文字且渲染后全白的页面。

纯图片 PDF 只有一页且主题或文件名明确标示为发票时，也可能直接出件。极速模式无法拆分多页扫描件。

新极速副本标示 **EXPRESS MODE**，文件名为 `EXPRESS_MODE_*.pdf`，仍属未核验副本。极速模式跳过 OCR、字段完整性检查、收据匹配及金额核算。图片中的姓名和付款指示可能漏检。页面损坏或缺失、归属不明、同号修订内容冲突、薪资暂缓或检测到收款资料变更时仍会暂停出件。请保留原件。副本不能用作入账或付款批准。

<a id="zh-review-copy"></a>
### 全局极速模式

1. 在原浏览器配置中开启 **Global Express mode**。开关初始关闭，浏览器允许时会为当前 Scanner 记住选择。原来的 **Express merge** 仍负责为符合条件的发票或申请出件。
2. 导入后自动为可完整读取的待复核邮件准备临时副本。在**邮件记录**中可搜索缩小范围。点**下载核对副本**或**生成核对 PDF** 单封下载，点 **Download ZIP** 可打包当前结果中本机可用的前 50 封，包括尚未展开的记录。每批上限 128 MiB，超出时请缩小范围。
3. 锁定、刷新或缓存清理后，点 **Choose originals** 可一次选最多 50 封原邮件，匹配后只打包这批原件，误选文件不会导入。也可重新拖入主工作区，未导入过的邮件仍按新邮件处理。重新导出可能改变文件内容，请保留最初的原件。
4. 每封一份 PDF，可识别的发票在前，其次是估价单、其余附件页、受支持的一封随附邮件及外层正文。多张发票保留在同一核对副本中。文件名 **EXPRESS_REVIEW_** 后的编号对应就绪记录旁的短编号。每页带有禁止付款标记。复核状态、归档、付款权限和上报统计不变。请妥善保管已下载的文件。
5. 副本只能保留发件人实际提供的内容，无法证明缺页已补齐或金额正确。生成副本不另做 OCR。薪资暂缓、收款资料变更、格式不支持、文件损坏、限制导出或超限可能阻止生成。请查看对应记录的提示，其他可用邮件仍能下载。

<a id="zh-protected"></a>
### 打开受保护附件

1. 确认获准打开文件并保存未加密核对副本。在导入前开启 **全局极速模式**，或在待复核记录旁点 **生成核对 PDF**。如有提示，请选择最初的原邮件。常规处理及 **极速合并** 会保留此类邮件的待复核状态。
2. 检查文件名与附件短编号，输入获授权的文件打开密码，点 **打开附件**。多个受保护文件请逐个操作。切勿输入邮箱密码或登录验证码。浏览器可打开受支持的 PDF、`.doc`、`.xls`、`.docx` 和 `.xlsx` 文件。部分旧式加密与权限管理文件仍不受支持。PDF 须允许打印、复制及组合页面。
3. 若没有权限或密码，点 **跳过邮件**。任一附件打开失败或被跳过时，整封邮件不生成副本。其他符合条件的邮件可继续处理。请通过获批渠道核实密码后再试。无法完整打开或转换的文件请索取获准导出的补件。
4. 就绪后点 **下载核对副本**，并与原件逐一比对。下载的 PDF 和 ZIP 未加密，请保存在获准位置。

**Office 组件加载失败时**，请恢复网络，保持 **全局极速模式** 开启，在 **邮件记录** 中找到待复核邮件，点 **生成核对 PDF**。若显示 **选择原邮件**，请选取最初的 EML 或 MSG 文件。按提示重新输入授权密码。

文件密码留在浏览器内。主管只收统计计数。可选记住密码，仅对本标签页中完全相同的附件有效。点 **清除附件密码** 可清除已记住的密码及临时副本。锁定、刷新或关闭全局极速模式也会清除这些内容，已下载的文件仍会保留。

### 核对发票、估价单和随附邮件

外网 Scanner 可核对同一封原信中的一份发票 PDF、一份估价或报价 PDF 和一封随附邮件。随附邮件内还可包含一份 PDF。支持 `message/rfc822` 邮件及标为 `application/octet-stream` 的 `.eml` 文件。

1. 在 **Email history（邮件历史）** 的原记录旁点 **Review（复核）**。旧版提示不支持的记录也可打开。若有提示，选择当初导入的外层原信，保留全部附件，无需重新导入。
2. 符合条件时点 **Download review copy（下载核对副本）**。PDF 依次包含完整发票、估价单、随附邮件中的报告（如有）、随附邮件对话及外层邮件正文。每页均标明不得用于付款。
3. 若主题与发票票号不同，请向发件人核实，并确认同一发票是否已另发。估价单金额不能计入应付总额。

常规和极速模式都会保留待复核状态。核对副本不归档，不增加仪表盘的 PDF 或下载计数。请妥善保管下载文件。薪资暂缓、收款变更警告、文件无法读取或附件组合不受支持时可能没有下载按钮，请保留原件并按公司流程复核。

<a id="zh-review"></a>
### 常规导入、复核与下载

1. 保持 **Express merge** 关闭。可[从 Outlook 或电脑拖入邮件](#zh-outlook)，也可点 **Choose emails** 选择文件。
2. 在 **Email history（邮件历史）** 找到邮件。提示条只显示最近一批的结果，仪表盘统计当前浏览器配置中的全部记录。若分两次各导入一封，提示条可以显示 1 封，历史中则有 2 封。
3. 点击该邮件旁的 **Review（复核）**。浏览器只在内存中临时保留最近少量待复核文件的引用。页面刷新后或打开旧记录时，如有提示，请只选择或拖入**对应的一封原始 EML 或 MSG 文件**。浏览器在本机校验 SHA-256 摘要。转发或重新导出的副本可能与原件不一致。请保留原邮件文件和浏览器历史。
4. 阅读邮件，逐页查看附件。只有一张可明确识别且清晰可读的发票、总额为正、发票编号已核实且仅缺少部分字段时，才能在此复核归档。请逐项对照原件，如有疑问应暂停并上报。
5. 确认全部字段后，依次点 **Create PDF（生成 PDF）** 和 **Download PDF（下载 PDF）**。原历史记录会就地更新。归档副本不代表金额获批或付款授权。

常规模式下若仍不能生成 PDF，请保留凭据并按公司流程处理。扫描件、内容冲突、需要人工拆分的多张发票、归属不明的页面、修订件、申请异常、收款警告与薪资暂缓均需另行复核。必要时可使用获准的本机版查看详情。外网主管仪表盘无法打开凭据或解除暂缓。

### 网速较慢时怎样操作

- 进入页面即可选择原 `.scanner` 文件。解锁后，处理引擎仍在后台下载时也能查阅历史、下载已归档的 PDF 或导出 CSV。
- 首次导入符合要求的邮件时，浏览器先加载 PDF 组件，再读取邮件内容。若下载中断并提示“本批尚未导入”，请恢复网络，点进度条旁的 **Retry（重试）**，待工具就绪后重新选择邮件。未开始导入的批次不会增加邮件计数。请勿通过清除网站数据排障，以免丢失本机档案。
- Office 密码组件在每次会话中按需加载一次。首次为受保护的 Word 或 Excel 文件点击 **打开附件** 后才会加载。跳过提示、打开加密 PDF、处理未加密 Office 文件或使用 OCR 均不会触发加载。若下载中断，请[从邮件记录重试](#zh-protected)。
- 加密程序组件来自本站固定路径。静态网站可见所请求的组件及时间，例如 `office-<sha>.bin` 中的摘要标识程序组件。请求不含邮件内容、附件名或文件密码，也不发往统计服务。浏览器使用前会核验 SHA-256 摘要，包括缓存的副本。版本更新、存储空间或浏览器设置都可能导致重新下载。
- 仅适用于旧凭证的单文件离线版内含全部四个组件，无需另行下载，不共享统计，存储区域可能与网页不同。正式评估请继续使用原网址和同一个浏览器配置。

构建时通过 Python 3 运行 [build_office.py](build_office.py)，核对 Office 读取库、Pyodide 依赖及许可文件的 SHA-256 摘要后打包。离线构建可将 `AD_OFFICE_CACHE` 指向同一版本获批的完整 `node_modules/.cache/office` 副本。文件缺失或摘要不符时会停止构建。部署后的扫描员使用已打包的程序库，不会将文件或密码发送给依赖提供方。

HTTPS 部署时，请将 `pilot/dist/index.html` 与 `pilot/dist/assets/` 中配套的邮件引擎、PDF、OCR 和 Office 四个组件一起发布。原有 `.scanner` 和 `.supervisor` 文件及受管席位授权继续有效，无需更新统计服务。

[IT 部署说明](../relay/README.md) · [内网团队服务](../docs/TEAM.md#zh)
