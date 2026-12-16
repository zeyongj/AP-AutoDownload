# Auto Download · Private team pilot / 内网团队试用

[中文说明](#zh) · [Local setup](../README.md) · [本机启动](../README.zh-CN.md)

[Dashboard / 仪表盘](team110-dashboard.png) · [Review queue / 复核队列](team110-queue.png) · [Audit log / 审计日志](team110-audit.png) · Fictional cases / 虚构示例

## Choose the workspace

| Mode | Where work happens | What persists |
| --- | --- | --- |
| Local | One operator drops exported EML files into a browser on the same computer. | That installation's ledger and PDFs. |
| Private team pilot | Approved staff use a private HTTPS site backed by one host. Each EML travels to that host for processing. | One shared SQLite ledger, review list and PDF archive. |
| [External pilot](../pilot/README.md) | One scanner uses a .scanner file in Chrome or Edge. A supervisor opens a separate, read-only dashboard with a .supervisor file. | Documents and history stay in the scanner profile. Optional sharing sends only 12 counts. |
| Public demo | A standalone page replays fictional examples. | No shared database or real-file uploads. |

The release includes code for a private pilot. It does not deploy a live service or provide employee sign-in. Team mode needs an **approved identity proxy** and private storage. It needs no Graph registration. Each operator still needs authorization to export and process the source mail. Management sponsorship and IT controls have separate purposes.

**Everyone admitted to a workspace can see its active emails, attachments, history and finished PDFs.** Use distinct instances, identities, state and output directories for teams that cannot share records. The interface has no per-mailbox or per-person document partition.

| Role | Operations |
| --- | --- |
| `scanner` | Import EML, review pages, check receipts, place holds, reanalyze, view shared totals and history, preview and download archived PDFs. |
| `supervisor` | All operations available to a scanner, plus access to and editing of the payroll review list, release of holds and manual PDF publication. |

## Work together

1. Use **Dashboard** for whole-workspace totals. While visible, the dashboard, review queue and supervisor audit view check every five seconds. A slow import, open dialog, background tab or interrupted connection can delay updates. Check the status before deciding.
2. Filter for open items and claim a task. The owner uses the pseudonym shown on their team page. Filter to your tasks to continue. Release a task to return it to the pool. A supervisor can assign it to a member or reassign it when someone is away. If a record changed, refresh and check its new state before retrying.
3. Inspect the original, compare receipts and use the hold workflow where appropriate. Manual holds and payroll exceptions can overlap claimed work. Do not sum held and claimed counts. Releasing ownership only changes who can work on the item. Payroll release has a separate control.
4. Only supervisors can close or reopen tasks. Choose a reason after reviewing evidence. An open payroll hold or unresolved output conflict must be handled separately first. Closing a task changes follow-up status only. It cannot change a document, clear a payroll restriction, create a PDF, approve a payment or post an entry.
5. Tasks, decisions, audit events and completed PDFs survive restart. Subjects and previews depend on the live session. If a source is missing, locate and import the exact original EML again. Re-analyze for source pages if needed. A re-saved or forwarded copy may be a different record.

## Supervisor audit

Filter by action, result, record reference or operator pseudonym. Export matching events to CSV. Each export request is logged. UTC timestamps, sequence numbers, roles, operator and target aliases, reference prefixes, outcomes and controlled reasons support reconciliation. A download event cannot prove that an operator saved or opened the file.

The private host stores queue and audit tables in the existing SQLite ledger. Take a consistent backup of the state and PDF directories before first start. The app prevents ordinary updates and deletions to the event table. A database administrator can still change the database. Restrict exports and place periodic backups under separate administrative control. Gateway logs handle unsuccessful sign-in attempts. Upgrades import eligible older exceptions without inventing past events.

**For counts alone**, the [external Scanner](https://zeyongj.github.io/AP-AutoDownload/pilot/) can enable **Share totals** in one designated browser profile. The [external Supervisor dashboard](https://zeyongj.github.io/AP-AutoDownload/supervisor/) checks for updated totals every 10 seconds while visible. Its access file grants no team service permissions, document access or authority to release a hold. Sharing is off by default. Turning it off leaves the last shared snapshot in place. See the [pilot guide](../pilot/README.md) for setup and retention.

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

## Proxy contract and acceptance

- Authenticate requests at the proxy, including page loads, API requests and downloads. Apply company identity and session policies. Strip incoming `X-AP-User` and `X-AP-Gateway` headers case-insensitively. On every forwarded request, overwrite them with **one** approved immutable user ID from the authenticated session and **one** private gateway secret. Do not trust client-provided identities, roles or forwarded origin values.
- Send requests to the loopback service. Preserve the external `Host` and browser `Origin` values. Preserve the application's per-user `X-AP-Key` on POST. Require an exact external origin on POST. Disable caching, body logging and secret-bearing request logs. Handle the app's 32 MiB per-EML limit and allow time for local OCR. Keep downloads on managed devices.
- Start with fictional EMLs. Check that anonymous, unknown and duplicate-header requests fail. Verify that scanners cannot release a hold, access the full roster or manually publish. Check the supervisor flow, visibility across two authorized accounts, duplicate prevention, download integrity and restart recovery. Test the deployed proxy, access policy and traffic limits before entering real data.
- Restart after configuration changes. Session tokens change at restart. The keyed audit ID is a pseudonym, stable only while the user ID and gateway secret are unchanged. Gateway key rotation changes these identifiers. Keep the proxy's restricted identity logs for any authorized correlation. Restrict backups, retention and access to downloads, ledger, temporary files and PDFs.
- The shared dashboard and archive survive a normal restart. Original emails and attachment previews are session data. Keep authorized originals for reopening or reanalysis. A single process serializes ledger changes. Measure performance with representative files before expanding the pilot.

---

<a id="zh"></a>
## 内网团队试用

本版本提供内网试用代码，尚未部署真实服务。**公开演示仅回放虚构数据**。本机模式由一名操作员在自己的电脑上处理导出的 EML，台账与 PDF 留在该电脑。内网模式下，用户从浏览器拖入的原信会传到指定的内部主机，由主机处理并保存归档。无需 Graph 注册，仍需获准导出、传输和处理邮件，并由公司提供身份认证代理及受控存储。

**同一工作区内所有获准成员均可查看当前会话的邮件、附件、历史记录及归档 PDF。** 若团队之间需要隔离，请分别配置独立实例、账号、台账和输出目录。程序没有按个人或邮箱划分文档权限。

| 角色 | 操作范围 |
| --- | --- |
| `scanner` 扫描员 | 导入 EML、查看原页、核对收据、暂缓、重新分析、查阅仪表盘及历史记录、预览和下载已归档 PDF。 |
| `supervisor` 主管 | 包含扫描员权限，另可管理薪资复核名单、解除暂缓及手动生成 PDF。 |

### 多人复核

1. 在前台打开仪表盘、复核队列或主管审计页，每 5 秒检查最新变更。后台标签、对话框、网络中断或耗时任务可推迟更新。操作前请核对上次检查时间。
2. 选择未领取任务并领取，按“我的”筛选继续处理。人员使用页面上的化名标识。归还后其他人可以领取。主管可指派或重新分配。遇到版本冲突时先刷新并核对最新状态。
3. 查看原页及收据。已领取任务也可能处于暂缓状态，不能将两类计数相加。归还任务只释放归属。薪资暂缓必须单独办理解除。
4. 主管复核后按原因办结，必要时可以重开。薪资暂缓及未解决的归档冲突须先另行处理。办结只更新跟进状态，不能代替出件、入账或付款审批。
5. 重启后任务、处理决定、审计记录及成品仍保留。邮件主题和原页预览依赖当前会话。如原件不可用，请重新导入完全相同的原始 EML，必要时重新分析。转发或另存的新副本可能形成新记录。

### 主管审计

按操作、结果、关联编号或人员化名查询，导出对应 CSV。记录含 UTC 时间、序号、角色、操作员及目标化名、关联编号前缀、结果及规定原因。系统记录导出请求。下载记录不能证明文件已在用户电脑上保存或打开。

团队首次启动前请一致地备份台账及归档。新表与原台账保存在同一 SQLite 数据库中，应用限制对审计行的修改和删除。有数据库管理权限的人仍可影响记录。请限制导出文件权限，并将备份交由独立人员按制度留存。认证失败由身份网关记录。升级可载入既有异常，不补造升级前的操作记录。

**只需查看统计时**，可在指定浏览器用户配置中打开[外网扫描员入口](https://zeyongj.github.io/AP-AutoDownload/pilot/)，选择原 `.scanner` 文件并开启 **Share totals**。主管使用独立的 `.supervisor` 文件进入[外网主管仪表盘](https://zeyongj.github.io/AP-AutoDownload/supervisor/)，页面在前台每 10 秒检查一次更新。共享默认关闭，只发送 12 项计数。关闭共享后仍保留最后一份汇总。外网主管文件不能用于登录内网服务、查阅邮件或解除暂缓。详见[试用与交接说明](../pilot/README.md#zh)。

团队模式下无法接入邮箱、运行样本、打开服务器文件夹或通过网页关停服务。解除暂缓和生成 PDF 均不构成入账或付款授权。

v0.8.0 的配置可继续使用。服务启动时自动映射旧角色名。新配置请使用上表的角色名。

### 配置和验收

1. 选用专用内网 HTTPS 域名，由公司批准的身份代理负责登录和会话管理。代理与应用部署在同一台主机，单个后端进程使用本地专用磁盘保存 SQLite 台账和 PDF。限制临时目录权限，避免网络共享盘及云同步。
2. 参照上面的 JSON，在代码仓库和网站根目录以外建立 UTF-8 配置文件。示例含无效占位符。请用安全随机生成器，例如 Python 的 `secrets.token_urlsafe(32)`，产生独立密钥，仅提供给代理与后端。密钥需至少 43 位 URL 安全字符，至少 10 个字符互不相同。禁止写入代码、浏览器、聊天或日志。
3. 配置仅含 `origin`、`gatewayKey` 和 `users` 三项，不得重名。`origin` 为 HTTPS 域名，可带端口，不含尾部斜线、路径、凭据、查询或片段。使用区分大小写的稳定内部 ID，由 1 至 128 个 ASCII 字母、数字及 `_.:-` 组成，以字母或数字开头。每人只指定一个角色。
4. macOS 等 POSIX 主机可采用目录 `0700`、配置文件 `0600` 的权限。程序拒绝符号链接以及组或其他用户有权访问的文件。Windows 应配置 NTFS 权限，仅允许服务账号和指定管理员访问。安装项目依赖后按上面的命令启动，替换三个私有路径。
5. 后端只监听 `127.0.0.1`，默认端口为 8765。不得将后端端口对外开放。代理对所有页面、接口及下载请求执行认证，移除客户端提供的同名头，再向每个请求写入唯一的 `X-AP-User` 与 `X-AP-Gateway`，分别取自已验证的账号和受保护的密钥。保留外部 `Host`、浏览器原始 `Origin` 和应用 POST 的 `X-AP-Key`，不得用固定值伪造来源。关闭缓存及包含正文、身份头和密钥的日志。单封 EML 上限 32 MiB，需预留 OCR 时间。
6. 先用虚构数据核验两种角色、未授权和重复头拒绝、共享可见范围、防重、暂缓、下载和重启恢复。在获准环境验证代理、会话策略及实际负载后再引入真实资料。仅下载到受控设备，限制台账、备份及归档目录的访问与保留期限。
7. 关闭浏览器不会清空团队工作区或关停服务。离开共用电脑时退出公司身份会话。主机管理员可按 Ctrl+C 停止服务。修改配置后需重启，届时每人临时请求令牌更新。审计使用带密钥的化名标识，账号 ID 或网关密钥变化会改变标识。如需获准的审计关联，请保管受限的代理身份日志。
8. 正常重启后仍保留共享台账、仪表盘累计数和归档文件。原信和附件预览属于会话数据，请按制度保留原始 EML，以备重新导入核对。写入台账的操作依次进行，扩大试用前需评估高峰处理能力。
