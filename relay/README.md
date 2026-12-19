# Aggregate reporting service | IT guide

[Scanner](https://zeyongj.github.io/AP-AutoDownload/pilot/) · [Supervisor](https://zeyongj.github.io/AP-AutoDownload/supervisor/) · [Operator guide](../pilot/README.md) · [中文说明](#zh)

The browser applications run on the project's static Pages paths. A separate HTTPS Worker backed by private D1 stores workload totals and managed seat access. The evaluation endpoint is `https://auto-download-counts.zeyongj.chatgpt.site/api/totals`. Anonymous reads and writes are denied. Use a separate endpoint for tests.

## Roles at the same endpoint

All requests use the configured HTTPS origin and a role-specific bearer token. The Worker authenticates the token independently of CORS and returns no-store responses. The Worker maps the token to a role and, for a managed Scanner, one fixed seat. A workload report contains no seat selector.

| Credential | GET | POST |
| --- | --- | --- |
| Any managed Scanner or General | Only its own seat number and encrypted component grant, while enabled | Its own 12 counts, while enabled |
| Owner | All managed seats with access status, access version, latest counts and timestamps, plus a separate legacy report | Access with `id`, `enabled` and the current `version`, or enrolment with `id`, `hash` and `grant` |
| Legacy Scanner | Denied | Optional legacy report |
| Legacy Supervisor | Legacy report only | Denied |

No role can submit a file, retrieve mail, release an invoice hold or reset a report through this API. The Owner dashboard sums all managed seats, including retained work on revoked seats. It keeps the legacy report separate. A seat with no shared work has null counts and timestamp.

### Enrolment by the Owner

Use **Add scanner** after opening the dashboard with `Owner.supervisor`. Select an enabled `General.scanner` in that same browser. The template provides local screening rules and access to the shared software components. A fresh random secret gives the new operator a separate credential, archive and reporting identity. Only give the new numbered file to its assignee. A file holder can act for that seat. Keep the assignment register privately.

The enrolment POST carries the next numeric ID, a SHA-256 verifier of the new reporting token and an AES-GCM wrapped component grant. The Worker stores these fields with separate versioned access and cumulative counters in `added_scanners`. The template, new credential bytes, payroll screening rules and message contents stay off the service. The Owner response omits both verifier and grant. The original four seats stay in place. IDs 5–100 are allocated sequentially and never recycled. Lost acknowledgements can be retried with the identical unused registration. Parallel conflicting requests cannot overwrite each other.

If the automatic download is blocked, use **Save** before closing or locking the dashboard. Lost credentials cannot be recovered through the service. Leave the affected seat revoked and issue another one. Restoring a seat re-enables every existing copy. New credentials do not migrate older archives. Refresh older dashboards when upgrading.

### Workload reports

| POST keys | Meaning |
| --- | --- |
| unique_emails | Distinct accepted email bytes in one local archive, including processing errors |
| emails_with_pdf, classified_only, needs_review, processing_errors, linked_resends | Mutually exclusive current outcomes, adding up to unique_emails |
| prior_review_open | Earlier exceptions retained after Express processing |
| duplicates_skipped | Repeated byte-identical inputs skipped |
| pdfs_created, pages | Cumulative output file and page counts |
| express_unverified | Unverified Express subset of pdfs_created |
| downloads_requested | Initiated download requests, including repeats |

Each count is a nonnegative integer up to 2,147,483,647. POST bodies are limited to 1,024 bytes. Extra, duplicate, missing or inconsistent fields are rejected. Keep authorization and request bodies out of logs. Providers can see ordinary network metadata and may have separate backup retention.

D1 keeps the latest counts and the server time of the last change in milliseconds. The `snapshot` table retains the original report under ID 1. Its ID 2 remains reserved and inaccessible to the deployed Worker. The independent `scanner_seats` table uses IDs 1–3 for the assigned scanners and 4 for General. New seats start enabled at version zero. Rows are created on first write. Revoking an unused seat also creates its row.

An identical retry preserves the timestamp. A rollback of cumulative counts or a lost conditional write returns a conflict. Use one designated browser profile per seat. Never combine independent archives under one credential or add overlapping snapshots. Processing one submission in multiple seats can count it more than once. These figures describe activity under a credential. They cannot establish employee identity, prove attendance or authorize posting or payment. A holder of a write credential could submit invented counts.

### Access changes

1. In **Work by scanner**, choose **Revoke**, verify the seat, confirm **Revoke access** and check the new status. A version check prevents an outdated dashboard from overwriting a later change. On HTTP 409, reread the dashboard before acting again.
2. The service rejects subsequent unlock and workload requests for that seat. Writes check both the access version and the report timestamp. Other seats retain their access. Counts stay visible. The standard browser application checks at unlock, every 30 seconds, when the tab becomes visible and before imports or downloads. A suspended tab can take longer to react. If verification fails, reconnect and unlock again.
3. Use **Restore** then **Restore access** only if every copy of that credential can safely be used again. If it was lost or disclosed, keep the seat revoked while replacing the credential.

The service can deny a fresh grant and future reporting. It cannot erase local archives, invalidate previously saved program material, recall downloads or shut down modified clients. Original access files have separate rights and legacy offline copies cannot be revoked. Never distribute the original Scanner or offline package as a substitute for a managed file.

## Install an independent review build

Use an isolated checkout with Python 3.12, Node 24 and approved package sources. Create an empty private parent directory outside the checkout. Preserve every access file byte-for-byte. Never include credentials or server configuration in the repository, logs, test reports or public bundles.

```sh
python tools/create_scanner.py /private/path/Review.scanner
node tools/create_supervisor.mjs /private/path/Review.scanner /private/path/Review.supervisor
node tools/create_team.mjs /private/path/Review.scanner /private/path/Managed
node --test pilot/test-ledger.mjs pilot/test-assets.mjs pilot/test-managed.mjs relay/test/worker.test.mjs
cd pilot
npm ci --ignore-scripts
node --test ocr-test.mjs
npm run build -- /private/path/Review.scanner https://YOUR-SERVICE.example/api/totals https://portal.example/pilot/
node check-build.mjs
```

- Use the **original Scanner** file for building the sealed components and issuing the team. The team tool creates a new directory with `Scanner-1.scanner`, `Scanner-2.scanner`, `Scanner-3.scanner`, `General.scanner` and `Owner.supervisor`. The four Scanners inherit the original screening configuration. Treat those digests as private. Deliver each file separately through an approved channel.
- Bind a private D1 database as **DB**. Apply `drizzle/0000_snapshot.sql` once for a new database, then `drizzle/0001_seats.sql` and `drizzle/0002_added_scanners.sql` in order. Apply only missing migrations. An upgrade from v0.15.0 needs just 0002. Keep the old table. Use `worker.js` as the ES module entry. In Sites the manifest declares `"d1": "DB"`. The service build exports the Worker at `dist/server/index.js`.
- Configure **AP_ORIGIN** as the exact HTTPS origin of both static pages with no path or trailing slash. Capture the output of `tools/create_supervisor.mjs` with the same two paths and `--hashes` directly into the secret manager as **AP_WRITE_HASH** and **AP_READ_HASH**. Preserve these on upgrade.
- Capture the output of `tools/create_team.mjs` with the same original Scanner, existing managed directory and `--config` directly into secret management. Set **AP_OWNER_HASH** and **AP_SEATS** together. AP_SEATS is a JSON string containing four objects with `id`, `hash` and `grant`. Do not encode that string a second time. All verifiers must differ. An installation without both managed settings remains legacy only. Partial or invalid settings fail closed.
- Serve `pilot/dist/index.html` together with its matching `pilot/dist/assets/` and serve `supervisor/dist/index.html` on the configured HTTPS origin. Include the final slash on the fixed Scanner directory in the build command. Keep `pilot/dist/offline.html` separate for legacy offline use. Managed access requires the hosted build and an active connection.

### Verification and key lifecycle

The clients use HKDF-SHA256 over complete credential bytes. The Worker checks the SHA-256 hash of each bearer value. Managed Scanners use the write derivation and the Owner uses the independent owner derivation. A managed seat receives the app, engine, PDF and OCR component keys wrapped with its own AES-GCM key. The grant excludes archive keys, the original Scanner file and the original reporting token. The local archive key is derived separately from that seat's file. Changing files does not transfer a browser archive.

Test on a separate service with fictional credentials. Confirm denial for the wrong role, per-seat counts, automatic managed reporting, optional legacy sharing, unchanged timestamps on retries and refusal of stale writes. Revoke one seat, check its next import and download, confirm the other three still work and restore the test seat. Test a network outage. Check that no mail, OCR excerpts, names, document hashes or amounts enter network payloads. Check browser storage and download policy before live use.

Before changing a file or browser, preserve required reports, originals and local evidence. For an exposed credential, invalidate its verifier. For an original seat, replace only the affected entry in the private configuration and redeploy. Preserve the other wrapped grants exactly. Rebuilding the entire configuration creates fresh envelopes and can require other active sessions to unlock again. A new local archive starts with no history. Arrange a controlled reporting transition with the service owner to avoid counter rollbacks or attributing earlier work to another operator. Replacing the original Scanner also requires rebuilding the sealed page and all managed grants. Replacing a legacy Supervisor or Owner requires changing its own verifier.

<a id="zh"></a>
## 中文说明

**席位和权限。** 三名扫描员分别使用 `Scanner-1.scanner`、`Scanner-2.scanner`、`Scanner-3.scanner`，管理者自己处理邮件时使用 `General.scanner`。各席位固定一个浏览器配置，自动上报 12 个整数。服务根据令牌确定席位。用 `Owner.supervisor` 查看各席位、导出汇总和变更权限。旧扫描员仍可选择共享，原只读主管凭证只能查看旧版汇总。旧版数据单列，不计入团队合计。

**访问控制。** 在 **Work by scanner** 核对席位，点 **Revoke** 并确认 **Revoke access**。服务立即拒绝该席位新的授权与上报，保留已报工作量，其他席位继续工作。正常页面在解锁、每 30 秒、返回前台及导入和下载前验证。网络中断导致验证失败时须重新联网解锁。切回后台或电脑休眠可能延迟页面响应。若变更冲突，请刷新后再操作。点 **Restore** 并确认 **Restore access** 会让该凭证的所有副本重新有效。丢失或泄露时请保持撤销并更换凭证。不能远程清除本机资料、下载件、旧版离线副本或已经取得的程序副本。

**新增扫描员**　使用 `Owner.supervisor` 登录，点击 **Add scanner**，选择已启用的 `General.scanner` 作本机模板。第 4 席为通用账号，新席位编号从 5 到 100，不重复分配。浏览器本地生成独立凭证，注册时仅提交编号、令牌校验值和加密的组件授权。模板、凭证原件、筛查规则与邮件均不上传。工作量仍为 12 个整数。若自动下载被拦截，请在关闭页面前点击 **Save**。凭证丢失时应保持该席位撤销并另发新席，服务无法恢复文件。请在本地保管编号与人员的对应表。

**部署。** 使用私有 D1 数据库并绑定为 DB。按顺序执行 0000、0001、0002，仅执行未应用的迁移。由 v0.15.0 升级只需新增 `drizzle/0002_added_scanners.sql`，保留原表与密钥。旧表保留原汇总，新表 `scanner_seats` 分别保存四席最近一份累计统计、变化时间、访问状态和权限版本。保留原 AP_ORIGIN、AP_WRITE_HASH 与 AP_READ_HASH。用原始 Scanner 文件构建网页并通过 `tools/create_team.mjs` 在仓库外签发新文件。以相同路径加 `--config`，将 AP_OWNER_HASH 和 AP_SEATS 同时安全写入服务端密钥管理器。严禁把凭证、配置输出或鉴权信息加入公开代码、日志或测试报告。请在独立环境用虚构凭证验证。

**交接。** 更换凭证或设备前先保留所需的原件、归档和汇总。更换某席凭证时，应仅更新配置中对应项，原样保留其他席位的加密授权。整组重新生成可能使其他已登录席位需要重新解锁。新的文件无法带走原浏览器档案，先与服务负责人安排统计衔接。服务拒绝累计量回退，跨席位不查重。计数不能证明实际操作人、考勤或审批结果。邮件、凭证原件、薪资标记和金额留在本机，服务商可见常规网络信息。
