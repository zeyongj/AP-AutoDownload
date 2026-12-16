# Auto Download · Live totals / 外网实时统计

[Scanner](https://zeyongj.github.io/AP-AutoDownload/pilot/) · [Supervisor](https://zeyongj.github.io/AP-AutoDownload/supervisor/) · [中文说明](#zh) · [Fictional demo](https://zeyongj.github.io/AP-AutoDownload/demo/) · [Private team setup](../docs/TEAM.md)

## Getting started on two computers

- **Scanner.** In one regular Chrome or Edge profile, open the Scanner link with the original private `.scanner` file. Enable **Share totals** in the evaluation profile only. The switch starts off. This profile remembers the choice when local storage is available. The first submission includes previous activity in this ledger. Keep practice runs in a separate profile with sharing off.
- **Supervisor.** Open the Supervisor link on your own computer with the separate `.supervisor` file. The visible dashboard checks every ten seconds and offers **Refresh** and **Export summary CSV**. Lock the page before leaving. Anyone holding a copy of a file can use its role.
- Both pages open in English and support Chinese. No desktop installation or Microsoft 365 sign-in is needed. Keep the access files separate, unchanged and outside shared folders. They are portable and do not verify employee identity.
- **Last sync** is the server time of the last changed report. **Last successful check** is the last time this dashboard reached the reporting service. Neither proves the operator is online. Background tabs, network loss, browser suspension and processing time can delay updates. Both workspaces lock after 20 idle minutes. Unlock again to resume.
- **Offline.** Processing stays local. An unlocked scanner with sharing enabled retries the latest counts when connectivity returns. Reopening the same profile with sharing still on uses the saved ledger. The supervisor can see a warning and the last available values during a connection problem. An empty dashboard waits for the first nonempty report.

## Scanner operating guide

1. Have the pilot owner deliver one private `.scanner` file directly to the designated scanner through an approved channel. Keep this file private and unchanged. Never put it in Git, a public link, a screenshot or a ticket. Anyone with a copy can unlock the same build. It does not establish a person's identity or enforce a single device.
2. Use an approved device and one regular Chrome or Edge profile. Open the exact HTTPS pilot URL above and choose the file. Keep only one pilot tab open. The static site supplies the application. The browser loads the bundled runtime, decrypts the workspace and processes mail locally. Test with fictional records in a separate browser profile before starting the measured evaluation.
3. Drop authorized exported `.eml` files or use **Choose emails**. Up to 50 files per batch, 32 MiB each and 80 attachment pages per message. The browser reads text PDFs and supported single-frame images. It never connects to a mailbox. Save Outlook messages as EML first. MSG files, encrypted PDFs, nested mail and some image formats need separate handling.
4. Standard processing splits clearly identified invoices and checks eligible claims. For **Petty Cash**, **Employee Reimbursement** and **Cheque Request**, optionally enable **Express merge** before importing. It needs a readable PDF, appends the attachment pages in message order, then adds the email headers and visible body text. It skips OCR and receipt checks. Scanned pages may contain names the app cannot detect. Each Express page is marked **EXPRESS - UNVERIFIED**. This copy authorizes no payment or accounting entry.
5. Use **Download PDF** to save a local copy. Files are flattened to pixels, including the email text. Keep the original EML and attachments for signatures, source text and audit. If the app detects a payroll hold, changed payment instructions or an incomplete attachment, ask the supervisor to check the original in a separate approved workspace. No supervisor controls are available here.
6. **Export summary CSV** before ending the evaluation. Lock when leaving. After 20 idle minutes the page reloads and requires the access file again. Clearing pilot data removes the pilot ledger and archived PDFs in this profile. It leaves the original EML and previously downloaded files in place.

## Management measures

Each export is a cumulative snapshot for one browser profile. The scanner’s local CSV also includes category totals and payroll holds. Use the Supervisor CSV to share just the 12 operational counters. Share the latest snapshot only. Do not add overlapping snapshots together. It includes a UTC timestamp and fixed metrics, without names, file paths, subjects, invoice numbers or amounts.

| Measure | Interpretation |
| --- | --- |
| Unique emails | Distinct EML byte sequences admitted to processing, including failures. Empty, oversized and non-EML inputs are skipped before admission. |
| With PDF / classified / linked / review / error | The current processing outcome for each unique email. Each email has one outcome. |
| Repeated imports | Byte-identical inputs skipped. Resends with different EML bytes can link to existing evidence. |
| PDF and page counts | New packages and output pages, including the email. One email may yield several PDFs. |
| Express | A subset of PDF count. An Express copy of a previously flagged claim leaves its earlier review open. Prior reviews and payroll holds can overlap other counts. |
| Needs attention | Current reviews, retained prior reviews and processing errors. A fresh Express copy skips receipt checks and remains unverified, even when no review was opened. |
| Downloads | Requests initiated, including repeated downloads. The browser cannot confirm that the operator kept or opened the file. |
| Categories and payroll holds | Only in the Scanner’s local CSV. Excluded from the Supervisor API and CSV. |

## What crosses the network

The reporting service receives a strict allowlist of aggregate integers and records the time of the most recent change. It accepts no other reporting data. The Scanner never sends an email, subject, name, address, document, amount, invoice number, mail digest, file path, payroll flag or category. The access file itself stays on the computer. Requests use a separate derived bearer value for each role. Hosting providers can see ordinary HTTPS request metadata, including network address and timing. Totals for a small group can still be sensitive. Limit access accordingly.

The application keeps one active cumulative snapshot. Identical retries do not add counts. A drop in cumulative activity is rejected. If the scanner displays a conflict, return to the original profile and retry. Only one profile should publish. The service cannot combine work from several profiles or identify which person used a file. Do not use a second profile to reset a reporting period.

Turning off sharing stops future updates. It does not erase the last shared snapshot. Clearing site data can erase the local archive but leaves the server snapshot and previously downloaded files in place. Keep original EMLs and downloads under your organization’s retention policy. Before changing computers, export the latest report and arrange a controlled new reporting period with the service owner.

## IT handoff

The browser assets are built from this directory and [supervisor/](../supervisor). Review the [reporting service, installation and rotation procedure](../relay/README.md). Run a separate review build with a new fictional credential, never a production access file. Omitting the reporting endpoint produces the offline-only Scanner, with network requests disabled. The sample demo contains only fictional mail. For shared PDFs, human approvals and corporate login use a separate [private team deployment](../docs/TEAM.md).

<a id="zh"></a>
## 两台电脑的使用方法

1. 指定扫描员使用 Chrome 或 Edge 普通窗口打开[扫描员入口](https://zeyongj.github.io/AP-AutoDownload/pilot/)，选择原有的 `.scanner` 文件。请只在一个正式用户配置中打开 **Share totals（共享统计）**。默认关闭，浏览器可保存这个选择。首次共享会包含该台账的历史活动。练习请使用独立配置并关闭共享。
2. 主管在自己电脑上打开[主管仪表盘](https://zeyongj.github.io/AP-AutoDownload/supervisor/)，选择独立的 `.supervisor` 文件。无需安装程序或连接邮箱。两个页面默认英文，可切换中文。访问文件可以复制，请分别私下交付、妥善保管，不要用编辑器改写。
3. 页面在前台时每 10 秒检查一次。**Last sync** 表示统计最后一次变化的时间。**Last successful check** 表示主管页面最后一次成功连接服务的时间。两者均不能证明扫描员在线。可手动刷新或导出最新汇总 CSV，不要累加多期快照。空闲 20 分钟后页面会锁定。
4. 扫描员拖入导出的 EML，每批最多 50 封，每封 32 MiB，附件合计最多 80 页。常规模式检查收据，三类申请可用极速合并。极速副本跳过核验和 OCR，不能用作付款批准。请保留原件，妥善保管下载的 PDF。外网主管只能读汇总，不能打开凭证或解除暂缓。
5. 同步内容为 12 项整数计数。邮件、主题、人员资料、附件、金额、发票编号、文档摘要、薪资标记及分类均不传送。扫描员本地 CSV 含额外的分类及薪资暂缓计数，对外汇报请用主管端 CSV。服务记录最后一次统计变化时间，托管平台可见网络地址、请求时间等常规连接信息。小样本统计也须保密。
6. 断网期间可继续处理，连接恢复或重新解锁后会补传最新汇总。若出现累计数回退提示，请回到原浏览器配置。关闭共享或清理本机数据不会删除已共享的快照。清理网站数据可能永久丢失本地加密档案。更换电脑或开始新一轮统计前，请联系负责人留存原汇总并安排切换。

[IT 部署说明](../relay/README.md) · [内网团队服务](../docs/TEAM.md#zh)
