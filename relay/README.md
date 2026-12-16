# Aggregate reporting service | IT guide

The two browser pages and reporting service are separate. The deployment for this evaluation uses the project’s static Pages paths and an HTTPS Worker backed by D1. The public service root is not an operator login. The API denies anonymous reads and writes.

- [Scanner](https://zeyongj.github.io/AP-AutoDownload/pilot/) · [Supervisor](https://zeyongj.github.io/AP-AutoDownload/supervisor/) · [Operator guide](../pilot/README.md)
- API endpoint for this release: `https://auto-download-counts.zeyongj.chatgpt.site/api/totals`
- Review `worker.js`, `drizzle/0000_snapshot.sql`, `../pilot/live.js`, `../pilot/assets.js`, `../pilot/build.mjs`, `../tools/create_supervisor.mjs` and the dependency lockfile under `pilot/`. The Worker has no third-party imports.

## Contract

The Worker permits the configured HTTPS origin, uses separate role-specific bearer verifiers and returns no-store responses. The Scanner can POST one flat JSON snapshot. The read-only Supervisor can GET the snapshot plus the server update time. GET returns null counts before the first nonempty update. Neither role has a listing, reset or document endpoint. CORS is separate from authentication. Restrict access to each credential and the hosting account.

| POST keys | Meaning |
| --- | --- |
| unique_emails | Distinct accepted EML bytes, including processing errors |
| emails_with_pdf, classified_only, needs_review, processing_errors, linked_resends | Mutually exclusive current outcomes, adding up to unique_emails |
| prior_review_open | Earlier exceptions retained after Express processing |
| duplicates_skipped | Repeated byte-identical inputs skipped |
| pdfs_created, pages | Cumulative output file and page counts |
| express_unverified | Unverified Express subset of pdfs_created |
| downloads_requested | Initiated download requests, including repeats |

Each value is a nonnegative integer up to 2,147,483,647. The request body is limited to 1,024 bytes. Extra, duplicate, missing or inconsistent fields are rejected. The Worker sends generic errors without logging request data. D1 stores the latest active totals as JSON and an update time in milliseconds under a fixed slot. Slot 1 is the operational snapshot. Slot 2 is reserved for isolated fictional commissioning tests. The deployed Worker only addresses slot 1. It cannot read or update the test slot. Provider-level backups and connection logs have their own retention periods.

Retries submit complete snapshots. An identical retry preserves the timestamp. The service returns HTTP 409 for lower cumulative counts or concurrent updates that lose a conditional write. Check the designated browser before retrying. The service does not join ledgers or prove which individual worked on a document. A person with the write credential could report invented counts. Use this as an operational indicator, never as a payroll, approval or accounting ledger.

## Install an independent review build

Use an isolated checkout with Python 3.12, Node 24 and approved package sources. Keep both complete files byte-for-byte unchanged, outside the repository and out of logs. Use an existing original Scanner access file only for an authorized upgrade.

```sh
python tools/create_scanner.py /private/path/Review.scanner
node tools/create_supervisor.mjs /private/path/Review.scanner /private/path/Review.supervisor
node tools/create_supervisor.mjs /private/path/Review.scanner /private/path/Review.supervisor --hashes
node --test pilot/test-ledger.mjs pilot/test-assets.mjs relay/test/worker.test.mjs
cd pilot
npm ci --ignore-scripts
node --test ocr-test.mjs
npm run build -- /private/path/Review.scanner https://YOUR-SERVICE.example/api/totals
```

For a fixed deployment, append the exact HTTPS Scanner directory as the last build argument, for example `https://portal.example/pilot/`. Include the trailing slash. This limits the browser’s content security policy to the three generated component URLs and the reporting endpoint. Without the directory argument the policy permits same-origin component requests and the reporting endpoint. If you omit both URLs, the build generates a standalone Scanner without remote reporting.

1. Provide a dedicated HTTPS Worker with a private D1 database bound as **DB**. Apply the migration under `drizzle/` once. Use `worker.js` as the ES module entry. In Sites the manifest declares `"d1": "DB"`. The site build must export the Worker unchanged at `dist/server/index.js`.
2. Configure **AP_ORIGIN** as the exact HTTPS origin serving the pages, with no path or trailing slash. Store **AP_WRITE_HASH** and **AP_READ_HASH** from the private hashes command as separate server secrets. Never upload either file or a raw bearer token. The two browser roles derive different keys from different file bytes. The server receives only the request authorization value and the report body where applicable.
3. Serve `pilot/dist/index.html` with its entire sibling `pilot/dist/assets/` directory and serve `supervisor/dist/index.html` separately on the configured HTTPS origin. Publish the Scanner page and its matching assets in one deployment. Keep the self-contained `pilot/dist/offline.html` separate. It disables reporting.
4. In an isolated browser profile, check the initial engine download, progress and retry controls, and a first EML import. The browser fetches PDF tools before reading email content. Selecting On-device OCR also loads the sealed recognition module before the first EML read. Verify it needs no outbound recognition call and that OCR excerpts are absent from shared totals. Component GET requests use fixed same-origin paths. Report requests use a single pinned HTTPS endpoint. Check that the browser verifies each downloaded or cached component’s size and SHA-256 digest. A browser that blocks cache storage can still download and use the components. Verify history, archived downloads and CSV export while the engine is loading.
5. Test in separate regular browser profiles. Verify no reporting before opt-in, recovery after network loss, no additional body fields, a stable timestamp on retries, and refusal of the wrong role. Check network metadata, managed browser extensions, download locations, origin ownership and storage retention. Disable request-body and authorization logging.
6. To revoke remote access, replace or disable the affected verifier and redeploy. To replace a Supervisor file, issue a new file against the same Scanner and replace only the read verifier. Replacing the Scanner also requires rebuilding its sealed page and planning access to the old archive. A remote change cannot revoke offline copies. Before a new reporting period, preserve the approved final report and provision a fresh database or have its authorized administrator clear slot 1 under the retention policy. Stop the old publishing browser first.

## 中文摘要

这是独立的汇总服务。扫描员只能写入固定的 12 个整数，主管只能读取最新汇总及变化时间。正式服务使用第 1 个存储位，第 2 个仅供隔离的虚构测试。服务不提供邮件、文件、明细或删除接口。累计数回退或并发写入冲突会被拒绝。统计不能作为会计凭证、审批或考勤依据。

构建时可在统计接口网址后追加扫描端的完整 HTTPS 目录网址，含末尾的斜杠。这样浏览器的内容安全策略就能限定三个组件地址和统计接口。部署网页时，将 `pilot/dist/index.html` 与同次构建的整个 `pilot/dist/assets/` 目录一并发布。主管端在同一 HTTPS 来源单独发布 `supervisor/dist/index.html`。扫描端从本站固定路径加载加密组件，下载和复用缓存时均校验 SHA-256 摘要。首次导入先加载 PDF 组件，再读取邮件。单文件离线版 `pilot/dist/offline.html` 不共享统计，请单独保管。

审核请在隔离环境中使用虚构访问文件。两个角色分别交付、单独保管。服务端只配置来源及两个校验值。更换主管文件只需更新读取校验值。更换扫描员文件前，须计划原档案访问并重新构建扫描员页面。撤销在线访问不会删除已有的离线副本。切换统计期间请先停用原浏览器的共享，保留最后一期报表，再按公司留存政策由有权限的管理员处理。
