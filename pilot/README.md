# Auto Download · Scanner pilot / 外网单扫描员评估

[Open the pilot](https://zeyongj.github.io/AP-AutoDownload/pilot/) · [中文说明](#zh) · [Fictional demo](https://zeyongj.github.io/AP-AutoDownload/demo/) · [Private team setup](../docs/TEAM.md)

## Windows handoff and supervision

On an approved Windows computer, open the [pilot URL](https://zeyongj.github.io/AP-AutoDownload/pilot/) in current Chrome or Edge and select the original private `.scanner` file. No desktop installation, Python or Microsoft 365 sign-in is required. The pilot opens in English on every load. Select **中文** for Chinese until the next reload or lock.

The access file unlocks the application. A new browser profile starts with its own empty ledger. A supervisor on a different computer cannot monitor this profile live. Send the latest **Export summary CSV** for periodic reporting. A deployed [private team workspace](../docs/TEAM.md) lets a supervisor refresh shared totals for work imported into that service.

## Operating guide

1. Have the pilot owner deliver one private `.scanner` file directly to the designated scanner through an approved channel. Keep this file private and unchanged. Never put it in Git, a public link, a screenshot or a ticket. Anyone with a copy can unlock the same build. It does not establish a person's identity or enforce a single device.
2. Use an approved device and one regular Chrome or Edge profile. Open the exact HTTPS pilot URL above and choose the file. Keep only one pilot tab open. The static site supplies the application. The browser loads the bundled runtime, decrypts the workspace and processes mail locally. Test with fictional records in a separate browser profile before starting the measured evaluation.
3. Drop authorized exported `.eml` files or use **Choose emails**. Up to 50 files per batch, 32 MiB each and 80 attachment pages per message. The browser reads text PDFs and supported single-frame images. It never connects to a mailbox. Save Outlook messages as EML first. MSG files, encrypted PDFs, nested mail and some image formats need separate handling.
4. Standard processing splits clearly identified invoices and checks eligible claims. For **Petty Cash**, **Employee Reimbursement** and **Cheque Request**, optionally enable **Express merge** before importing. It needs a readable PDF, appends the attachment pages in message order, then adds the email headers and visible body text. It skips OCR and receipt checks. Scanned pages may contain names the app cannot detect. Each Express page is marked **EXPRESS - UNVERIFIED**. This copy authorizes no payment or accounting entry.
5. Use **Download PDF** to save a local copy. Files are flattened to pixels, including the email text. Keep the original EML and attachments for signatures, source text and audit. If the app detects a payroll hold, changed payment instructions or an incomplete attachment, ask the supervisor to check the original in a separate approved workspace. No supervisor controls are available here.
6. **Export summary CSV** before ending the evaluation. Lock when leaving. After 20 idle minutes the page reloads and requires the access file again. Clearing pilot data removes the pilot ledger and archived PDFs in this profile. It leaves the original EML and previously downloaded files in place.

## Management measures

Each export is a cumulative snapshot for one browser profile. Share the latest snapshot only. Do not add overlapping snapshots together. It includes a UTC timestamp and fixed metrics, without names, file paths, subjects, invoice numbers or amounts.

| Measure | Interpretation |
| --- | --- |
| Unique emails | Distinct EML byte sequences admitted to processing, including failures. Empty, oversized and non-EML inputs are skipped before admission. |
| With PDF / classified / linked / review / error | The current processing outcome for each unique email. Each email has one outcome. |
| Repeated imports | Byte-identical inputs skipped. Resends with different EML bytes can link to existing evidence. |
| PDF and page counts | New packages and output pages, including the email. One email may yield several PDFs. |
| Express | A subset of PDF count. An Express copy of a previously flagged claim leaves its earlier review open. Prior reviews and payroll holds can overlap other counts. |
| Needs attention | Current reviews, retained prior reviews and processing errors. A fresh Express copy skips receipt checks and remains unverified, even when no review was opened. |
| Downloads | Requests initiated, including repeated downloads. The browser cannot confirm that the operator kept or opened the file. |
| Categories | Overlapping email labels. These are volume measures only. |

## Deployment and handoff

The public page is a sealed, self-contained HTML application. It has no upload API, telemetry or third-party runtime requests. The host sees normal page requests. An initial page load downloads the runtime. Local IndexedDB stores AES-GCM encrypted rows and PDFs, scoped to the site, credential and browser profile. Raw EML is processed in memory. Site-data removal, storage eviction or a lost credential can make local records unavailable. Use a trusted browser profile with approved extensions and sufficient space. Avoid shared or private browsing sessions. Sites on the same origin share a storage boundary. For a continuing service use a dedicated, company-controlled origin.

The access file is a **portable bearer credential**. It unlocks one issued build. It has no remote revocation, account recovery, shared reporting, identity assurance or device binding. Rotating the file requires rebuilding the pilot. Keep the previous archive and credential under the organization's retention controls. Changing the file cannot revoke old offline copies.

Run these commands with Python 3.12, Node 24 and npm on the build host. Use private absolute paths outside the checkout. Only the service owner needs this step. For a fictional-only build, omit the `--state` option. A private roster snapshot uses salted name patterns, which must still be treated as confidential. No names, secrets or hashes from that file are published as part of the site. Never generate a new credential over an existing one.

```sh
python tools/create_scanner.py /private/path/Pilot.scanner --state /private/path/ledger
cd pilot
npm ci --ignore-scripts
node --test test-ledger.mjs
npm run build -- /private/path/Pilot.scanner
```

Publish **only** `pilot/dist/index.html` to the pilot path. The repository contains the build sources. The existing demo path must remain separate. Updates to a review list require a new credential and a rebuilt pilot. The pilot cannot see existing payroll decisions on another machine. A detected match in a readable field stops generation. Screening cannot rule out missed identities. There is no browser OCR. Reimport originals into the [private team service](../docs/TEAM.md) for supervisor work. Use the CSV to reconcile totals, keep evaluation files separate and never copy pilot rows straight into an approved AP ledger.

<a id="zh"></a>
## Windows 交付及主管查看

指定扫描员使用新版 Chrome 或 Edge 打开外网网址，选择私下收到的原始 `.scanner` 文件即可。无需安装本机版、Python 或登录 Microsoft 365。每次打开、刷新或锁定后均显示英文，点击 **中文** 可以切换。

新的浏览器用户配置有独立的空台账。相同访问文件无法在另一台电脑上实时查看已有数据。请将最新一期的汇总 CSV 提供给主管。若 IT 部署了[内网团队版](../docs/TEAM.md#zh)，主管可以刷新查看导入该服务的数据。

## 扫描员操作

1. 用获准设备、同一 Chrome 或 Edge 普通用户配置打开[评估入口](https://zeyongj.github.io/AP-AutoDownload/pilot/)，选择负责人单独交付的 `.scanner` 文件。仅开一个标签页。该文件可以复制，持有人可解锁对应版本。请勿公开、改写或放入代码仓库。它不验证个人身份，也不绑定设备。
2. 拖入导出的 `.eml`，每批最多 50 封、每封 32 MiB、附件共 80 页。支持可读 PDF 及部分单帧图片。若有损坏、加密、无法读取或无法归属的附件，请保留原件转复核。请先在独立浏览器配置用虚构数据试跑，避免污染正式统计。
3. 常规模式拆分明确的发票并核对申请。**极速合并**只用于零用金、员工报销、支票申请，至少需要一份 PDF。按附件顺序装订，最后附邮件头和可见正文。跳过 OCR 和收据核算，逐页标明未核验。图片里的姓名可能漏检。检测到薪资名单或收款资料变更时仍可能拦截。生成副本不代表获批付款或入账。
4. 点击**下载 PDF**。输出以图像保存，保留原始 EML 和附件便于核对签名及原始文字。评估版没有主管权限，需人工处理的邮件交给主管在获准的独立环境中复核。
5. 通过**导出汇总 CSV**交付管理层。同一浏览器配置的累计快照包含导出时间、去重邮件、PDF、页数、极速件、待处理、重复、类别及下载请求等数字，不导出人名、邮件主题、编号和金额。以最新快照为准，避免累加重复期间。下载次数按发起计算，极速件计入 PDF 总数。历史异常在极速出件后仍单列。分类可能重叠。
6. 用完请锁定，空闲 20 分钟自动锁定。站点只提供程序，浏览器内处理邮件。原信不上传，历史和 PDF 以加密形式保存在当前浏览器的 IndexedDB 中。清除浏览器数据、存储空间被回收或丢失访问文件都可能导致历史无法恢复。清除试用数据不会删除原信和已下载文件。

### IT 交接

网页没有云端账户或跨设备数据库。访问文件须通过公司认可的渠道私下交付。名单只取制发时的快照，无法同步其他电脑已有的暂缓决定。更新名单或更换访问文件需重新构建，旧的离线副本无法远程撤销。同源页面共用浏览器存储边界，长期服务建议使用公司专用域名。按[内网部署指南](../docs/TEAM.md#zh)接入企业身份网关、共享台账和主管权限。请以原件核对并重建正式记录，保留评估统计与正式归档的区分。
