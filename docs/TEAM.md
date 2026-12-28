# Auto Download · Private team pilot / 内网团队试用

[中文说明](#zh) · [Local setup](../README.md) · [本机启动](../README.zh-CN.md)

[Dashboard / 仪表盘](team110-dashboard.png) · [Review queue / 复核队列](team110-queue.png) · [Audit log / 审计日志](team110-audit.png) · Fictional cases / 虚构示例

## Choose the workspace

| Mode | Where work happens | What persists |
| --- | --- | --- |
| Local | One operator drops EML or supported MSG files into a browser on the same computer. | That installation's ledger and PDFs. |
| Private team pilot | Approved staff use a private HTTPS site backed by one host. Each message travels to that host for processing. | One shared SQLite ledger, review list and PDF archive. |
| [External pilot](../pilot/README.md) | Each Scanner and General has a .scanner file. Owner.supervisor can add and manage seats. | Documents stay in each browser profile. Managed seats automatically share 12 counts. Legacy sharing remains optional. |
| Public demo | A standalone page replays fictional examples. | No shared database or real-file uploads. |

The release includes code for a private pilot. It does not deploy a live service or provide employee sign-in. Team mode needs an **approved identity proxy** and private storage. It needs no Graph registration. Each operator still needs authorization to export and process the source mail. Management sponsorship and IT controls have separate purposes.

**Everyone admitted to a workspace can see its active emails, attachments, history and finished PDFs.** Use distinct instances, identities, state and output directories for teams that cannot share records. The interface has no per-mailbox or per-person document partition.

| Role | Operations |
| --- | --- |
| `scanner` | Import EML or supported MSG files, review pages, check receipts, place holds, reanalyze, view shared totals and history, preview and download archived PDFs. |
| `supervisor` | All operations available to a scanner, plus Scanner management, workload comparisons, review assignments, audit export, payroll list changes, hold release and manual PDF publication. |

<a id="scanner-access"></a>
## Manage Scanners on the private site

1. Sign in with your **Supervisor** account and open **Scanners**. Check the ID with IT. The gateway must already authenticate this person and pass the exact, stable ID. Reusing an ID for a different person would mix their history.
2. Under **Add scanner**, enter the **Gateway user ID**, for example `staff-003`. Use the exact case passed by the gateway. New IDs that differ from existing ones only by case are refused. Adding the ID grants access to this workspace. IT manages company accounts and Supervisor roles separately. The person signs in at your internal URL without any external pilot file.
3. Choose **Revoke access** for the correct account and confirm. The application blocks subsequent requests, invalidates the prior session and returns that person's claimed tasks to the unassigned queue. Other users, completed work, holds, PDF archives and prior counts remain. Previously displayed content and downloaded files cannot be recalled. Follow the company offboarding process as well.
4. To readmit the same person, choose **Restore access**, confirm, and ask them to reopen the internal URL. Reassign outstanding tasks as needed. If a colleague changed the account first, refresh and check its new state before acting.
5. Check **Audit log** for the change. **Export CSV** in the Scanners view exports pseudonymous workload records. Protect the file and the separately held mapping between pseudonyms and identities.

### Read the counts

| Measure | Attribution |
| --- | --- |
| Emails and duplicates | The first operator to register a distinct message gets the import. A repeated import counts separately for the operator repeating it. Re-exporting mail in another format can change its digest. |
| PDFs and pages | Credit follows the operator generating the output. One email can produce multiple PDFs. Express copies are included in PDFs. |
| Downloads | Count requests for a file. Repeated requests may be legitimate. The count cannot establish whether a file was opened or saved. |
| Review | Outstanding work on this operator's imports, including tasks assigned to someone else. |
| Claimed | Tasks currently assigned to this operator, including other people's imports. This can overlap Review. |

For example, if Scanner A imports an email and Scanner B claims the resulting review, A has one import and one outstanding review. B has one claim. There is only one task. If a Supervisor later creates a PDF, that output is part of the workspace total. Scanner rows alone can exclude Supervisor activity and older unattributed work. Compare cumulative snapshots over time by taking differences. Never add successive exports or infer attendance, approval or payment.

### Download a review copy

In **Import email** or **History**, turn on **Global Express mode**. Scanners and Supervisors can download an open case or ZIP batches of up to 20 available originals. If an original is unavailable, import the identical file again. Keep the original subject to your retention policy. Each copy combines the supplied evidence for one message and is marked on every page. Missing source documents, payroll and bank holds, incomplete rendering and size limits can block a copy. Check the ZIP skip report.

The team host checks access on each request, records export attempts in the audit log and leaves assignments, resolutions and filing counters unchanged. The export does not grant approval authority. Treat downloaded copies as sensitive.

在导入邮件或历史记录开启**全局极速模式**。扫描员与主管可下载单项或每批最多 20 封的 ZIP。原件不可用时，请重新导入完全相同的文件。每封生成一份带标记的核对副本。对缺原件、薪资或收款变更拦截、无法完整转换、超出限制的记录，请查看跳过清单。内网逐次验证权限并保留导出审计。领取、结案及归档统计不变。请按内部规定保管下载文件。

### Import mail and use Express

Choose, drop or paste the exported EML or supported Unicode MSG. Save the original first when Outlook supplies only a link. MSG needs a text or HTML body and stored attachments. Keep the exact file for later review. Enable PDF creation and **EXPRESS MODE** before importing to make unverified copies. For a single eligible invoice PDF, supporting photos follow the invoice in attachment order, or a single attached conversation without further documents follows it. The covering email comes last. Express skips OCR and financial checks. Check unclear groupings, payment changes, damaged evidence and holds. For a pending standard import that has no filing, hold or assignment, reimport the same file with Express enabled to try once. Existing review tasks still require a Supervisor decision.

<a id="conversion"></a>
### Review converted evidence on the private site

Import the complete EML or supported MSG. The team host converts formatted HTML, supported Word (`.doc`, `.docx`) and Excel (`.xls`, `.xlsx`) attachments with the shared renderer. Conversion runs automatically in regular and Express modes. No Office application or Graph permission is needed for these file imports.

Compare the invoice and supporting pages with the source. Check table labels, embedded images and workbook totals. Excel displays the last saved formula results, which can be stale. The renderer never runs macros or retrieves remote email content.

Word 97–2003 supports basic text and simple tables. Excel 97–2003 supports basic BIFF8 worksheets and saved values. Older files with drawings, hidden data, macros or unsupported objects can stop conversion.

When missing results or unclear relationships prevent a complete copy, leave the task in the shared queue. Obtain a readable replacement and compare it with the prior evidence during review. Supervisor controls, centralized filing and the audit log still apply.

### Open protected attachments in Global Express mode

1. Confirm you may open the document and save an unencrypted copy. In **History**, enable **Global Express mode** and choose **Download review copy** or **Download ZIP**. Ordinary import leaves protected items in review.
2. Check the attachment name and message reference. Enter the authorized file opening password for each protected PDF, Word or Excel file and choose **Open attachment**. Never enter a mailbox password, sign-in code or gateway secret.
3. Choose **Skip email** if you lack authorization or the password. A wrong password, blocked export or unsupported file excludes the entire email. Other eligible items in the ZIP can proceed. Check `skips.txt` and retry separately after obtaining the correct password or a complete permitted replacement. PDF export requires print, copy and assembly rights. Some older encryption methods and rights-managed files remain unsupported.
4. Store unencrypted PDF and ZIP downloads in approved locations. Review tasks, assignments and filing totals are unchanged.

**Data flow.** The private server receives the file password in an HTTPS request and opens the document in its worker. The desktop app uses its local service. Only the [external Scanner](../pilot/README.md#protected) loads Office password tools from its own site when the operator chooses **Open attachment** for a protected Word or Excel file. The external browser keeps the file and password on the device. Passwords stay out of audit entries and reports. Remembering a password is optional and scoped to that exact attachment in this tab. Reload or turn off Global Express mode to clear it.

**IT checks.** Install the updated `requirements.txt` on the host. Keep request and response bodies out of gateway logs and tracing, including `/express-copy`. Restrict the worker's temporary storage because it may contain readable documents during conversion. Test with fictional attachments before processing live data.

## Work together

1. Use **Dashboard** for whole-workspace totals. While visible, the dashboard, review queue, Scanners and audit views check every five seconds. A slow import, open dialog, background tab or interrupted connection can delay updates. Check the status before deciding.
2. Filter for open items and claim a task. The owner uses the pseudonym shown on their team page. Filter to your tasks to continue. Release a task to return it to the pool. A supervisor can assign it to a member or reassign it when someone is away. If a record changed, refresh and check its new state before retrying.
3. Inspect the original, compare receipts and use the hold workflow where appropriate. Manual holds and payroll exceptions can overlap claimed work. Do not sum held and claimed counts. Releasing ownership only changes who can work on the item. Payroll release has a separate control.
4. Only supervisors can close or reopen tasks. Choose a reason after reviewing evidence. An open payroll hold or unresolved output conflict must be handled separately first. Closing a task changes follow-up status only. It cannot change a document, clear a payroll restriction, create a PDF, approve a payment or post an entry.
5. Tasks, decisions, audit events and completed PDFs survive restart. Subjects and previews depend on the live session. If a source is missing, locate and import the exact original file again. Re-analyze for source pages if needed. A re-saved or forwarded copy may be a different record.

## Supervisor audit

Filter by action, result, record reference or operator pseudonym. Export matching events to CSV. Each export request is logged. UTC timestamps, sequence numbers, roles, operator and target aliases, reference prefixes, outcomes and controlled reasons support reconciliation. A download event cannot prove that an operator saved or opened the file.

The private host stores queue and audit tables in the existing SQLite ledger. Take a consistent backup of the state and PDF directories before first start. The app prevents ordinary updates and deletions to the event table. A database administrator can still change the database. Restrict exports and place periodic backups under separate administrative control. Gateway logs handle unsuccessful sign-in attempts. Upgrades import eligible older exceptions without inventing past events.

**External evaluation.** The [external Scanner](https://zeyongj.github.io/AP-AutoDownload/pilot/) and [external Supervisor dashboard](https://zeyongj.github.io/AP-AutoDownload/supervisor/) use separate credentials and statistics. The Owner can add and manage seats, with the visible page checking roughly every ten seconds. Access to the external dashboard grants no private workspace permissions. See the [pilot guide](../pilot/README.md).

No team role can connect a mailbox, run samples, open folders on the server or stop the server through the UI. A hold release or PDF is never authorization to pay or post.

Existing v0.8.0 configuration files still work. The service maps the former role names to the current roles at startup. Use the names above for new configurations.

## Configuration for the internal service owner

1. Choose a dedicated, organization-controlled HTTPS **origin** and a trusted company identity proxy on the same host as the app. Use one backend process, one private local disk for SQLite and PDF output, and a restricted temporary directory. Avoid shared network drives and cloud sync. Keep the deployment separate from public websites.
2. Outside the checkout and the web root, create a private UTF-8 JSON file. The following example contains fictional IDs and a deliberately invalid placeholder. Replace it with a new random secret from a trusted generator such as Python `secrets.token_urlsafe(32)` and provision it only to the backend and proxy. Never paste the secret in the browser, chat or logs.
3. On macOS and other POSIX systems restrict the file to the service account, for example mode `0600` inside a `0700` directory. The app rejects group or other access bits and symbolic links. On Windows, use a private NTFS ACL for the service account and authorized administrators. Do not publish this file or put a production roster in the code.

```json
{
  "origin": "https://ap.example.invalid",
  "gatewayKey": "<replace-with-private-random-value>",
  "users": {
    "staff-001": "scanner",
    "staff-002": "supervisor"
  }
}
```

Use exactly these three properties, with no duplicate keys. The origin contains a hostname and optional port, with no path, trailing slash, credentials, query or fragment. The gateway value must have at least 43 URL-safe characters and 10 distinct characters. Generate it randomly. User IDs are case-sensitive opaque identifiers of 1–128 ASCII letters, digits or `_.:-`, starting with a letter or digit. Every user must have one of the two roles.

With the [runtime dependencies installed](../README.md), run the following on the **service host**. Replace all path placeholders with approved, separate private paths.

```sh
python app.py --team-config "<private-config-path>" --team-port 8765 --state "<ledger-dir>" --out "<archive-dir>"
```

The process listens only on `127.0.0.1`. Port 8765 is the default. Do not expose the backend port to staff or the internet. An operator can stop the host with Ctrl+C. Team mode stays up when tabs close. A staff member leaving the tab does not clear other users' active work. End the identity proxy session when leaving a shared computer.

### Upgrade and continuity

Back up the SQLite state and matching archive together before upgrading. Keep both off public sites. The `team_scanners` table in `history.sqlite3` holds exact gateway IDs. Protect it like the gateway configuration. The configuration supplies initial accounts, including Supervisors. Removing a configured Scanner from that file removes its authorization on restart. IDs added in **Scanners** persist in the ledger. Revoke added accounts through the page. After a restore from backup, verify every grant and revocation against current personnel records before reopening the service.

The app uses pseudonyms to link work, queue assignments and audit events. Changing a gateway secret or reassigning IDs can disrupt that link. Plan the migration with IT, release active claims, record authorized mappings and preserve workload reports first. Past figures are not guessed or automatically reassigned.

## Proxy contract and acceptance

- Authenticate requests at the proxy, including page loads, API requests and downloads. Apply company identity and session policies. Strip incoming `X-AP-User` and `X-AP-Gateway` headers case-insensitively. On every forwarded request, overwrite them with **one** approved immutable user ID from the authenticated session and **one** private gateway secret. Do not trust client-provided identities, roles or forwarded origin values.
- Send requests to the loopback service. Preserve the external `Host` and browser `Origin` values. Preserve the application's per-user `X-AP-Key` on POST. Require an exact external origin on POST. Disable caching, body logging and secret-bearing request logs. Handle the app's 32 MiB per-message limit and allow time for local OCR. Keep downloads on managed devices.
- Start with fictional EMLs. Check that anonymous, unknown and duplicate-header requests fail. Verify that Scanners cannot manage users, read individual workloads, release holds, access the payroll roster or manually publish. Check the supervisor flow, visibility across two authorized accounts, duplicate prevention, download integrity and restart recovery. Test the deployed proxy, access policy and traffic limits before entering real data.
- With fictional accounts, add a Scanner, import a file twice and compare the distinct and duplicate counts. Claim a task, then revoke that Scanner. Check denial in the old tab, reassignment eligibility and uninterrupted access by another user. Restore the account, require a fresh page, and verify retained counts and audit entries after restart.
- Restart after configuration changes. Session tokens change at restart. The keyed audit ID is a pseudonym, stable only while the user ID and gateway secret are unchanged. Gateway key rotation changes these identifiers. Keep the proxy's restricted identity logs for any authorized correlation. Restrict backups, retention and access to downloads, ledger, temporary files and PDFs.
- The shared dashboard and archive survive a normal restart. Original emails and attachment previews are session data. Keep authorized originals for reopening or reanalysis. A single process serializes ledger changes. Measure performance with representative files before expanding the pilot.

---

<a id="zh"></a>
## 内网团队试用

本版本提供内网试用代码，尚未部署真实服务。**公开演示仅回放虚构数据**。本机模式由一名操作员在自己的电脑上处理导出的 EML 或受支持的 MSG，台账与 PDF 留在该电脑。内网模式下，用户从浏览器拖入的原信会传到指定的内部主机，由主机处理并保存归档。无需 Graph 注册，仍需获准导出、传输和处理邮件，并由公司提供身份认证代理及受控存储。

**同一工作区内所有获准成员均可查看当前会话的邮件、附件、历史记录及归档 PDF。** 若团队之间需要隔离，请分别配置独立实例、账号、台账和输出目录。程序没有按个人或邮箱划分文档权限。

| 角色 | 操作范围 |
| --- | --- |
| `scanner` 扫描员 | 导入 EML 或受支持的 MSG、查看原页、核对收据、暂缓、重新分析、查阅仪表盘及历史记录、预览和下载已归档 PDF。 |
| `supervisor` 主管 | 包含扫描员权限，另可管理扫描员、查看工作量、指派复核、导出审计记录、管理薪资复核名单、解除暂缓及手动生成 PDF。 |

<a id="zh-scanner-access"></a>
### 管理内网扫描员

1. 使用主管账号登录内网站点，打开**扫描员**。先与 IT 核对公司网关认证后传入的稳定 ID。不同人员沿用同一 ID 会混合工作记录。
2. 在**新增扫描员**处输入**网关用户 ID**，例如 `staff-003`。大小写须与网关完全一致。仅大小写不同的重复 ID 不能新增。格式见下文。该操作授予内网工作区权限。公司登录账号及主管角色由 IT 另行配置，扫描员通过内网地址登录，无需外网凭证文件。
3. 核对账号后选择**撤销访问**并确认。系统阻止该账号的后续请求、废止原会话，并把该人员领取的待办归还未分配队列。其他人员、已办事项、暂缓、归档 PDF 及历史统计保留。已显示的内容和下载文件无法收回。人员离职还须办理公司规定的停权手续。
4. 恢复同一人员时，选择**恢复访问**并确认，让对方重新打开内网地址。按需重新分配任务。若其他主管已更改该账号，请刷新并核对后再操作。
5. 在**操作审计**中检查变更记录。扫描员页面的**导出 CSV**使用人员化名。请限制导出文件的访问权限，另行保管化名与人员的对应关系。

### 解读工作量

| 项目 | 归属口径 |
| --- | --- |
| 邮件及重复导入 | 不重复的邮件归首次登记人，重复导入另计给本次操作人。同一邮件另存为其他格式可能改变摘要值。 |
| PDF 和页数 | 归实际生成该文件的人。一封邮件可生成多个 PDF，极速副本已计入 PDF 总数。 |
| 下载 | 按下载请求计数，可重复。不能据此确认文件已打开或保存。 |
| 待复核 | 该人员导入的邮件中仍未办结的任务，含已分给他人的任务。 |
| 已领取 | 当前分给该人员的任务，含其他人导入的邮件。可能与待复核重叠。 |

例如，甲导入一封需复核的邮件，乙领取后，甲有一封导入、一项待复核，乙有一项已领取。实际只有一个任务。若主管随后出件，PDF 计入工作区总数。主管操作和无法可靠归属的早期记录可能不在扫描员行内。跨期统计请对累计值求差，避免叠加多份快照。工作量不能用于证明出勤、审批或付款。

### 邮件导入与极速合并

选择、拖入或粘贴已导出的 EML 或受支持的 Unicode MSG。若 Outlook 只传来链接，请先保存原信。MSG 须含文本或 HTML 正文及完整附件。请保留原始文件以备核对。导入前启用 PDF 生成并勾选 **EXPRESS MODE**，可直接生成未核验副本。一份符合条件的发票 PDF 在最前，随后按附件顺序放支持照片，或放一封不含其他单据的随附对话，最后附外层邮件。极速合并跳过 OCR 和财务核对。遇到归属不明、收款变更、受损文件及暂缓时请核实。若常规导入待复核且未出件、未暂缓、未分配，可开启极速合并后重新导入同一原件尝试一次。已有待办仍须主管办结。

<a id="zh-conversion"></a>
### 在内网复核转换后的凭据

导入完整 EML 或支持的 MSG。内网主机使用共用排版程序转换复杂 HTML 正文、支持的 Word（`.doc`、`.docx`）和 Excel（`.xls`、`.xlsx`）附件。常规与极速模式都会自动转换。导入文件无需安装 Office 或取得 Graph 权限。

对照原件检查发票及支持页，留意表头、信内图片和工作簿总额。Excel 仅显示上次保存的公式结果，可能已过时。程序不执行宏或加载远程邮件内容。

Word 97–2003 支持基本正文和简单表格。Excel 97–2003 支持基本 BIFF8 工作表及已保存的值。含图形、隐藏数据、宏或不支持对象的旧文件可能无法转换。

遇到缺少公式结果或归属不明时，将任务留在共享队列。请先取得可读补件，再按原复核流程与先前凭据核对。主管权限、集中归档和操作审计继续生效。

### 使用全局极速模式处理受保护附件

1. 确认获准打开附件并保存未加密副本。在 **历史记录** 中开启 **全局极速模式**，点 **下载核对副本** 或 **下载 ZIP**。普通导入会将受保护的邮件保留在待复核列表。
2. 检查附件名和邮件短编号。对每份受保护的 PDF、Word 或 Excel 文件，输入授权的文件打开密码，点 **打开附件**。请勿输入邮箱密码、登录验证码或网关密钥。
3. 若缺少权限或密码，点 **跳过邮件**。密码错误、限制导出或文件不受支持时，整封邮件不生成副本。其他符合条件的邮件可继续打包。请检查 `skips.txt`，取得正确密码或获准导出的完整补件后再单独处理。PDF 必须允许打印、复制和组合页面。部分早期加密方式及权限管理文件仍不受支持。
4. 下载的 PDF 和 ZIP 未加密，请保存在获准位置。复核任务、分配及归档统计保持不变。

**密码流向。** 内网通过 HTTPS 将文件密码发送给内网主机，由工作进程打开文件。桌面版交给本机服务。仅[外网扫描员](../pilot/README.md#zh-protected)在操作员为受保护的 Word 或 Excel 文件点击 **打开附件** 后，从本站按需加载 Office 密码组件，文件和密码均留在本机浏览器内。密码不写入审计记录或统计报告。可选择在当前标签页为同一附件记住密码，刷新页面或关闭全局极速模式即可清除。

**IT 检查。** 请在主机上安装最新的 `requirements.txt` 所列依赖。禁止网关日志和追踪系统记录请求及响应正文，包括 `/express-copy`。请限制工作进程临时目录的访问权限，转换期间可能存在可读文件。先用虚构附件验收，再处理实际业务邮件。

### 多人复核

1. 在前台打开仪表盘、复核队列、扫描员或主管审计页，每 5 秒检查最新变更。后台标签、对话框、网络中断或耗时任务可推迟更新。操作前请核对上次检查时间。
2. 选择未领取任务并领取，按“我的”筛选继续处理。人员使用页面上的化名标识。归还后其他人可以领取。主管可指派或重新分配。遇到版本冲突时先刷新并核对最新状态。
3. 查看原页及收据。已领取任务也可能处于暂缓状态，不能将两类计数相加。归还任务只释放归属。薪资暂缓必须单独办理解除。
4. 主管复核后按原因办结，必要时可以重开。薪资暂缓及未解决的归档冲突须先另行处理。办结只更新跟进状态，不能代替出件、入账或付款审批。
5. 重启后任务、处理决定、审计记录及成品仍保留。邮件主题和原页预览依赖当前会话。如原件不可用，请重新导入完全相同的原始文件，必要时重新分析。转发或另存的新副本可能形成新记录。

### 主管审计

按操作、结果、关联编号或人员化名查询，导出对应 CSV。记录含 UTC 时间、序号、角色、操作员及目标化名、关联编号前缀、结果及规定原因。系统记录导出请求。下载记录不能证明文件已在用户电脑上保存或打开。

团队首次启动前请一致地备份台账及归档。新表与原台账保存在同一 SQLite 数据库中，应用限制对审计行的修改和删除。有数据库管理权限的人仍可影响记录。请限制导出文件权限，并将备份交由独立人员按制度留存。认证失败由身份网关记录。升级可载入既有异常，不补造升级前的操作记录。

**外网评估。** [外网扫描员入口](https://zeyongj.github.io/AP-AutoDownload/pilot/)和[外网主管仪表盘](https://zeyongj.github.io/AP-AutoDownload/supervisor/)使用单独的凭证及统计。Owner 可新增及管理席位，前台约每 10 秒刷新一次。外网仪表盘凭证没有内网工作区权限。详见[试用与交接说明](../pilot/README.md#zh)。

团队模式下无法接入邮箱、运行样本、打开服务器文件夹或通过网页关停服务。解除暂缓和生成 PDF 均不构成入账或付款授权。

v0.8.0 的配置可继续使用。服务启动时自动映射旧角色名。新配置请使用上表的角色名。

### 配置和验收

1. 选用专用内网 HTTPS 域名，由公司批准的身份代理负责登录和会话管理。代理与应用部署在同一台主机，单个后端进程使用本地专用磁盘保存 SQLite 台账和 PDF。限制临时目录权限，避免网络共享盘及云同步。
2. 参照上面的 JSON，在代码仓库和网站根目录以外建立 UTF-8 配置文件。示例含无效占位符。请用安全随机生成器，例如 Python 的 `secrets.token_urlsafe(32)`，产生独立密钥，仅提供给代理与后端。密钥需至少 43 位 URL 安全字符，至少 10 个字符互不相同。禁止写入代码、浏览器、聊天或日志。
3. 配置仅含 `origin`、`gatewayKey` 和 `users` 三项，不得重名。`origin` 为 HTTPS 域名，可带端口，不含尾部斜线、路径、凭据、查询或片段。使用区分大小写的稳定内部 ID，由 1 至 128 个 ASCII 字母、数字及 `_.:-` 组成，以字母或数字开头。每人只指定一个角色。
4. macOS 等 POSIX 主机可采用目录 `0700`、配置文件 `0600` 的权限。程序拒绝符号链接以及组或其他用户有权访问的文件。Windows 应配置 NTFS 权限，仅允许服务账号和指定管理员访问。安装项目依赖后按上面的命令启动，替换三个私有路径。
5. 后端只监听 `127.0.0.1`，默认端口为 8765。不得将后端端口对外开放。代理对所有页面、接口及下载请求执行认证，移除客户端提供的同名头，再向每个请求写入唯一的 `X-AP-User` 与 `X-AP-Gateway`，分别取自已验证的账号和受保护的密钥。保留外部 `Host`、浏览器原始 `Origin` 和应用 POST 的 `X-AP-Key`，不得用固定值伪造来源。关闭缓存及包含正文、身份头和密钥的日志。单封邮件上限 32 MiB，需预留 OCR 时间。
6. 先用虚构数据核验两种角色、未授权和重复头拒绝、共享可见范围、防重、暂缓、下载和重启恢复。在获准环境验证代理、会话策略及实际负载后再引入真实资料。仅下载到受控设备，限制台账、备份及归档目录的访问与保留期限。
7. 关闭浏览器不会清空团队工作区或关停服务。离开共用电脑时退出公司身份会话。主机管理员可按 Ctrl+C 停止服务。修改配置后需重启，届时每人临时请求令牌更新。审计使用带密钥的化名标识，账号 ID 或网关密钥变化会改变标识。如需获准的审计关联，请保管受限的代理身份日志。
8. 正常重启后仍保留共享台账、仪表盘累计数和归档文件。原信和附件预览属于会话数据，请按制度保留原始文件，以备重新导入核对。写入台账的操作依次进行，扩大试用前需评估高峰处理能力。

### 升级与验收

- 升级前一致地备份 SQLite 台账与 PDF 归档。历史库 `history.sqlite3` 内的 `team_scanners` 表保存完整网关 ID。请按配置文件同等要求限制访问。配置文件提供初始人员及主管。从配置中移除的扫描员会在重启后失去配置授权。页面新增的账号随台账保留，请在页面上撤销。恢复备份后，先核对全部授权及撤销记录，再重新开放服务。
- 网关密钥或账号 ID 变化可能影响人员化名、历史工作量、复核归属及操作审计的关联。请与 IT 制订迁移方案，提前归还任务、按授权留存映射并导出工作量。系统不会推测或自动转移历史工作量。
- 先用虚构身份验收。新增扫描员，重复导入同一原件，检查首次与重复计数。领取待办后撤销账号，检查原页面被拒、任务可重新分配及其他人仍可使用。恢复后通过新页面登录，重启后核对工作量、授权及审计。扫描员应无法管理账号、查看其他人员的工作量或解除暂缓。
