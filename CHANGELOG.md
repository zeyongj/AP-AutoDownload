# Changelog

All notable changes to Auto Download. Versions follow [Semantic Versioning](https://semver.org/). Before 1.0, the app has not been accepted against a real mailbox, so any minor version may change behaviour.

## [0.19.1] - 2026-12-27

### Faster Scanner startup / 加快扫描员工作区启动

- [#60](https://github.com/zeyongj/AP-AutoDownload/issues/60) The external Scanner downloads a 6.52 MB email engine, down from 8.66 MB. Download progress starts when data arrives. 外网邮件引擎从 8.66 MB 缩至 6.52 MB，收到数据后才显示下载百分比。
- Confirming **Open attachment** for protected Office content loads a separate 2.14 MB component. Ordinary Office files, PDF passwords and skipped prompts need no such download. The same browser can reuse a verified cached copy. 加密 Office 附件确认打开后才加载 2.14 MB 的独立组件。普通 Office、加密 PDF 和跳过密码均无需下载该组件，同一浏览器可复用已核验的缓存。
- Existing access files and reporting work without changes. The standalone Scanner includes every component. 继续使用原凭证和统计服务，单文件离线版包含全部组件。

## [0.19.0] - 2026-12-27

### Legacy Office and protected attachments / 旧版 Office 与受保护的附件

- [#58](https://github.com/zeyongj/AP-AutoDownload/issues/58) Read supported Word 97–2003 text and Excel BIFF8 sheets across all three modes. Preserve saved formula results and skip unsupported content. 本机、内网及外网支持常见旧版 Word 正文、Excel 工作表与公式缓存值，不支持的内容留待复核。
- Global Express requests an authorized opening password per protected PDF or Office attachment. Unencrypted review copies remain marked on every page. Skipping an attachment skips its email. 全局极速模式按附件询问授权打开密码。未加密的核对副本逐页标记，跳过附件时整封邮件跳过。
- Keep sensitive holds, review assignments, audit and reporting boundaries. External processing stays in the browser. The team server handles private requests without saving passwords. 保留敏感暂缓、复核分配、审计及统计范围。外网在浏览器内处理，内网主机不保存附件密码。

## [0.18.0] - 2026-12-26

### Global Express mode / 全局极速模式

- [#54](https://github.com/zeyongj/AP-AutoDownload/issues/54) Enable **Global Express mode** to download one clearly marked review PDF per email, individually or in a ZIP. This covers new and historical cases. Reviews stay open and the copies stay outside filing totals. 开启**全局极速模式**后，新旧待复核邮件均可单封下载或打包，每封一份有标记的 PDF。保留复核状态，副本不计入归档统计。
- The external Scanner checks reselected originals against each record on the device. The local and private team apps use available source mail and audit exports. Unreadable or incomplete files and sensitive holds are skipped. 外网在本机匹配原件。桌面与内网使用可用原件并记录导出。无法完整读取的文件与敏感暂缓项会跳过。

## [0.17.1] - 2026-12-24

### Review copies in the external Scanner / 外网 Scanner 核对副本

- [#52](https://github.com/zeyongj/AP-AutoDownload/issues/52) Open **Review** to download a marked copy of an eligible invoice, estimate and attached email, including an optional PDF inside that email. If the subject and invoice numbers differ, check the original and any separate submission. 外网 Scanner 可在**复核**中下载带标记的核对副本，依次保留发票、估价单、随附邮件内的可选 PDF 和两封邮件。主题与发票票号不一致时，请核对原件及可能另发的发票。
- Reopen an earlier unsupported record with the same original file. Even in Express, the review stays open. The download does not approve payment, create an archive entry or change dashboard counts. 旧版记录可用同一原件重新打开。即使已开启极速模式，核对副本也不会解除复核、批准付款、归档或更改仪表盘计数。

## [0.17.0] - 2026-12-20

### Formatted email and Office attachments / 复杂邮件排版及 Office 附件

- [#49](https://github.com/zeyongj/AP-AutoDownload/issues/49) Preserve supported HTML styles, tables, lists, quoted replies and embedded CID images in PDFs. Remote content stays blocked. 在 PDF 内保留支持的 HTML 样式、表格、列表、引用回复和信内 CID 图片，不加载远程资源。
- [#50](https://github.com/zeyongj/AP-AutoDownload/issues/50) Automatically convert supported Word DOCX and Excel XLSX attachments in regular and Express modes. Excel uses saved results only. Verify totals independently. 常规和极速模式均自动转换支持的 Word DOCX 和 Excel XLSX 附件。Excel 只显示已保存的公式结果，请独立验算总额。
- Desktop, private team and external Scanner use the same layout rules. File imports require no Graph connection or Office installation. Review protected files, macros, missing formula results and unsupported objects. 本机、内网和外网 Scanner 共用排版规则。导入文件无需接入 Graph 或安装 Office。受保护的文件、宏、缺失公式结果和不支持的对象需复核。

## [0.16.0] - 2026-12-18

### Private team access and invoice processing / 内网人员管理及发票处理

- [#45](https://github.com/zeyongj/AP-AutoDownload/issues/45) Supervisors can add an approved gateway ID as a Scanner, compare individual workloads, export a CSV, and revoke or restore one account. Revocation invalidates its session and releases its claimed reviews. Shared archives, holds and audit history remain. 主管可按网关 ID 新增扫描员、比较个人工作量、导出 CSV，并单独撤销或恢复访问。撤销后该账号会话失效，已领取待办归还队列。共享归档、暂缓及审计历史保留。
- [#46](https://github.com/zeyongj/AP-AutoDownload/issues/46) Local and team users can import EML and supported Unicode MSG files. Express places an eligible invoice first, followed by supporting photos or one attached conversation, then the covering email. The copy is unverified. 本机及内网可导入 EML 和受支持的 Unicode MSG。极速合并先放符合条件的发票，再放支持照片或一封随附对话，最后附外层邮件。该副本未经核验。
- [#47](https://github.com/zeyongj/AP-AutoDownload/issues/47) On the external Supervisor dashboard, the Owner can issue more Scanner files with an enabled General credential. New seats start at 5, with up to 100 seats including General. Existing credentials remain valid under their previous permissions. 外网 Owner 可在主管仪表盘使用有效的 General 凭证增发扫描员文件。新席位从 5 开始，含 General 在内最多 100 席。现有凭证权限保持不变。
- Back up the private ledger and archive together. Individual totals exclude work without reliable attribution. 请一起备份内网台账和归档。无法可靠归属的工作不计入个人统计。

## [0.15.0] - 2026-12-18

### Managed Scanner seats and individual access / 扫描员分席位统计与独立权限

- [#42](https://github.com/zeyongj/AP-AutoDownload/issues/42) Assign a separate access file to each of three scanners and reserve General for your own imports. Each online seat automatically reports 12 counts. Use `Owner.supervisor` to compare the four seats and export a summary. The original report stays separate. 三名扫描员各有独立凭证，管理者自己导入时使用 General。各受管席位自动上报 12 项计数。用 `Owner.supervisor` 比较四席工作量并导出汇总，旧版数据单列。
- [#43](https://github.com/zeyongj/AP-AutoDownload/issues/43) Revoke or restore one seat without clearing its counts or interrupting the other three. Managed seats require online checks. Legacy offline copies and existing downloads remain outside remote control. 单独撤销或恢复一个席位，保留原有统计，其他三席照常工作。受管席位需联网验证。已下载文件和旧版离线副本无法远程撤回。
- Existing Scanner and Supervisor files retain their original roles. Keep one regular browser profile per managed seat. Duplicate checks stay local to each archive. 原有扫描员和主管文件权限不变。每个受管席位固定一个普通浏览器配置，查重限于各自的本机档案。

## [0.14.1] - 2026-12-17

### Invoices with photos and Outlook file transfers / 发票与照片合并及 Outlook 文件导入

- [#39](https://github.com/zeyongj/AP-AutoDownload/issues/39) In Scanner, **Express merge** places one eligible invoice PDF first, then one photo per page in attachment order, then the email. Retry an eligible older scan with **Express PDF** or import the same original again with Express on. A successful retry updates the original row. Scanner **极速合并**支持先放一份符合条件的发票 PDF，再按附件顺序每页放一张照片，最后附邮件正文。旧版暂缓的扫描件若符合条件，可点**极速出件**，或开启极速合并后重新导入同一原件。成功后沿用原记录。
- [#40](https://github.com/zeyongj/AP-AutoDownload/issues/40) Scanner handles more Outlook drops, including files that arrive late or lack an extension. You can also paste email files. If the browser only receives a link, save the original as EML or MSG first. Scanner 支持更多 Outlook 拖拽方式，包括延迟到达和缺少扩展名的邮件文件。也可粘贴邮件文件。若浏览器只收到链接，请先将原邮件另存为 EML 或 MSG。

## [0.14.0] - 2026-12-17

### Compact PDFs and Outlook imports / 紧凑排版与 Outlook 导入

- [#37](https://github.com/zeyongj/AP-AutoDownload/issues/37) Scanner adds searchable email text and bookmarks. It preserves text on supported static invoice pages and renders other pages as images. Use **Compact PDF** with the matching original to download a new layout for an older Express record. Only the download count increases. Scanner 支持搜索邮件正文和使用书签，符合条件的静态发票页保留文字，其他页面转为图像。旧极速记录可点 **Compact PDF**，选择同一原件下载新版式，仅增加下载计数。
- [#36](https://github.com/zeyongj/AP-AutoDownload/issues/36) Drop mail from Outlook into Scanner when the browser receives an EML, supported Unicode MSG or full RFC 822 source. If Outlook supplies only a link, save and drop the file. 浏览器收到完整 EML、支持的 Unicode MSG 或 RFC 822 原文时，可从 Outlook 直接拖入 Scanner。若只有链接，请先保存邮件文件再拖入。
- New Express copies display **EXPRESS MODE** and use the filename prefix `EXPRESS_MODE_`. Archives keep their original files. Desktop and private team imports still require EML. Express copies remain unverified and do not authorize payment. 新极速副本标示 **EXPRESS MODE**，文件名以 `EXPRESS_MODE_` 开头。已归档文件不变。本机及内网团队版继续导入 EML。极速副本未经核验，不代表付款获批。

## [0.13.1] - 2026-12-16

### Express invoices with attached email / 发票及随附邮件极速合并

- [#34](https://github.com/zeyongj/AP-AutoDownload/issues/34) The external Scanner can now combine one invoice PDF, one attached email thread and the covering email in that order. Turn on **Express merge** and drop the same original again to retry a pending record. 外网 Scanner 可依次合并一份发票 PDF、一封随附邮件中的对话和外层邮件正文。开启**极速合并**后重新拖入同一原件即可重试待处理记录。
- Only trailing pages with no text and a completely white rendering are omitted in this workflow. Additional documents in the attached message, multiple attached emails and unclear groupings still require review. 此流程仅略去没有文字且渲染后全白的末尾空页。随附邮件中另有文件、附有多封邮件或归属不明时仍需复核。

## [0.13.0] - 2026-12-16

### External Scanner Express invoices / 外网发票极速合并

- [#31](https://github.com/zeyongj/AP-AutoDownload/issues/31) Enable Express merge before importing ordinary invoices to download an unverified copy without confirming missing fields. Keep one PDF per identifiable invoice with its linked supporting pages and the full email at the end. 在外网 Scanner 导入前开启极速合并，普通发票无需确认缺失字段即可下载未核验副本。每张可明确区分的发票单独出件，附上对应凭证和完整邮件正文。
- [#32](https://github.com/zeyongj/AP-AutoDownload/issues/32) Drop previously blocked originals again or use **Express PDF** on an eligible row. Reuse the original email record and check for duplicates across modes. 重新拖入曾经待复核的原始邮件，或在相应记录点**极速出件**。继续使用原记录，跨模式检查重复文件。

Express remains optional in the browser. Payment changes, payroll holds, damaged or missing pages, conflicting revisions and uncertain page grouping still require separate handling. This release leaves desktop and team settings unchanged. 浏览器极速模式默认关闭。收款变更、薪资暂缓、缺页、损坏、版本冲突及归属不明仍需另行处理。本机桌面版及内网权限保持原样。

## [0.12.0] - 2026-12-16

### Scanner review and file drops / 外网复核和拖入邮件

- [#28](https://github.com/zeyongj/AP-AutoDownload/issues/28) Open **Review** in Email history to inspect the original pages and email. Reattach older messages by exact hash. Confirm one complete, readable invoice with a positive total and corroborated reference to create a filing copy when only metadata was missing. Keep payroll, bank, scan, revision and incomplete evidence exceptions in review. 在邮件记录中复核原件和正文。旧记录按原邮件指纹匹配。仅缺部分字段、票号可核对且合计为正的单张完整发票可经人工确认生成归档。薪资、收款、扫描、修订和凭证异常仍须另行处理。
- [#29](https://github.com/zeyongj/AP-AutoDownload/issues/29) Drop saved EML files anywhere in the unlocked Scanner. Explain rejected files and distinguish the last batch from cumulative totals. 外网解锁后支持全页拖入多封邮件，提示不支持的文件，区分本次结果和累计统计。

Keep the same access files, browser profile and original EMLs. No automatic payment approval or new reporting fields. 沿用原角色文件和浏览器配置，请保留原始邮件。归档不代表付款审批。共享范围没有变化。

## [0.11.0] - 2026-12-16

### Shared review and optional browser OCR / 内网协作复核及外网本机识别

- [#24](https://github.com/zeyongj/AP-AutoDownload/issues/24) The private team dashboard and review queue check for changes every five seconds while visible. Claim or release tasks. Supervisors can assign, resolve with a reason and reopen. Stale edits trigger conflicts. 内网仪表盘和复核队列在前台每五秒检查更新。支持领取、归还、主管指派、说明原因办结及重开，拒绝过期更新。
- [#25](https://github.com/zeyongj/AP-AutoDownload/issues/25) Supervisors can filter team events and export an audit CSV with UTC time, actor pseudonym, role, action, result and reference. 主管可筛选审计记录和导出 CSV，记录时间、操作员化名、角色、操作、结果和关联编号。
- [#26](https://github.com/zeyongj/AP-AutoDownload/issues/26) Add opt-in English and Simplified Chinese OCR in the Scanner browser. Scans remain in review. Express skips OCR. Keep existing access files, encrypted archive, URLs and twelve-counter reporting. 外网按需启用英文及简体中文 OCR，扫描件仍待复核，极速模式跳过识别。原访问文件、加密档案、网址和十二项汇总保持兼容。

Back up the database and PDF archive before upgrading a private host. Team tables are added on first start. 内网主机升级前请一并备份数据库及 PDF 归档。团队模式首次启动时增加数据表，部署与权限由服务负责人管理。

## [0.10.1] - 2026-12-15

### Faster Scanner startup / 加快扫描员页面启动

- [#22](https://github.com/zeyongj/AP-AutoDownload/issues/22) Show English labels and the access file picker immediately. Unlock and browse the archive during the background download. 首屏直接显示英文和文件选择按钮，处理引擎下载期间即可解锁和查看归档。
- Load PDF tools on the first email import. Show download progress, support retries and verify encrypted components with SHA-256 before reuse. 首次导入邮件时加载 PDF 组件，显示下载进度，支持重试。复用缓存前校验加密组件的 SHA-256 摘要。
- Keep the original access files, browser ledger and optional sharing of 12 counts. The separate offline build includes all components and disables reporting. 沿用原有访问文件、浏览器台账和可选的 12 项统计共享。单文件离线版内含全部组件，不连接统计服务。

## [0.10.0] - 2026-12-15

### Live Supervisor dashboard / 外网主管实时统计

- [#20](https://github.com/zeyongj/AP-AutoDownload/issues/20) Add a [read-only Supervisor dashboard](https://zeyongj.github.io/AP-AutoDownload/supervisor/). It checks every ten seconds while visible and exports an aggregate CSV. 新增外网只读主管仪表盘，前台每 10 秒检查一次，支持汇总 CSV。
- The existing [Scanner](https://zeyongj.github.io/AP-AutoDownload/pilot/) can share 12 cumulative counters. Sharing starts off. Existing access files and local archives remain valid. 原扫描员文件和台账继续有效，开启共享后只同步 12 个累计计数。
- Separate credentials, strict schema validation, retry and rollback protection keep files and personal data on the Scanner computer. 读写权限独立，支持断网重试，阻止累计数回退。邮件和个人资料留在扫描员本机。

## [0.9.1] - 2026-12-15

### English startup and Windows handoff / 英文启动与 Windows 交接

- [#18](https://github.com/zeyongj/AP-AutoDownload/issues/18) Start local, team, demo and external Scanner pages in English on each load. Keep the language switch for the open page. 本机版、团队版、演示及外网版打开或刷新时均显示英文，可手动切换中文。
- Use `Start-Auto-Download.bat` on Windows and `Start-Auto-Download.command` on macOS. Update shortcuts after upgrading the local app. 本机版启动文件统一采用英文名，请更新原有快捷方式。
- Document Windows browser access, local-only reporting and manual refresh for private teams. The existing Scanner file and browser archive still work. 说明外网版的跨设备限制及内网共享台账的刷新方式，沿用原访问文件和浏览器档案。

## [0.9.0] - 2026-12-15

### Management pilot and Express merge / 管理层评估与极速合并

- [#14](https://github.com/zeyongj/AP-AutoDownload/issues/14) Add a separate [external Scanner workspace](https://zeyongj.github.io/AP-AutoDownload/pilot/). One private access file unlocks browser processing, encrypted history and PDF downloads. 新增外网单扫描员试用入口。使用私下提供的访问文件解锁，邮件在浏览器内处理，历史与 PDF 加密保存。
- [#15](https://github.com/zeyongj/AP-AutoDownload/issues/15) Add opt-in **Express merge** to imported Petty Cash, Employee Reimbursement and Cheque Request EMLs. Preserve attachment order and append the source email. Skip receipt checks and mark every copy unverified. 三类申请可选择按原序合并、邮件在后。跳过 OCR 和财务核验，明确标记为未核验。保留检测到的薪资和收款变更拦截。
- [#16](https://github.com/zeyongj/AP-AutoDownload/issues/16) Export aggregate management counts from one browser and document [limits and IT handoff](pilot/README.md). 单浏览器导出汇总统计，不含邮件明细。提供内网交接说明。

An external workspace and a new filing mode justify a minor release. Existing configurations remain valid. Back up the local ledger and archive together before upgrading. Browser data stays separate.

新增独立运行方式和出件流程，版本升至 0.9.0。现有配置继续适用。升级前一并备份本机台账和归档。浏览器台账独立保存。

## [0.8.1] - 2026-12-15

### Team role names / 团队角色名称

- [#12](https://github.com/zeyongj/AP-AutoDownload/issues/12) Rename `entry` to `scanner` and `reviewer` to `supervisor` across the service, UI and guides. Permissions stay the same. Existing team configurations work without edits. New configurations and API responses use the current names.
- 扫描员（`scanner`）与主管（`supervisor`）的操作权限保持不变。旧配置启动时自动兼容，无须修改台账。新配置及接口返回值统一使用新名称。

## [0.8.0] - 2026-12-15

### Requests and review / 申请与复核

- [#7](https://github.com/zeyongj/AP-AutoDownload/issues/7) Check Petty Cash, Employee Reimbursement and Cheque Request forms for missing receipts, individual amount differences and incorrect totals. Keep unresolved cases in review. 新增零用金、员工报销和支票申请，自动核对收据完整性、逐笔金额及总额，存疑时暂缓。
- [#8](https://github.com/zeyongj/AP-AutoDownload/issues/8) Maintain a private payroll review list. A match pauses generation even if all amounts balance. Record the payroll check and reference before releasing a hold. 新增私有薪资复核名单。姓名匹配时即使金额全部相符也暂缓生成，解除前须确认已核实并记录核对编号。
- [#9](https://github.com/zeyongj/AP-AutoDownload/issues/9) Download verified PDFs from the viewer. An optional [private team pilot](docs/TEAM.md) supports EML imports, shared history, a dashboard and two roles without Graph. 预览窗口支持下载校验通过的 PDF。可选的[内网团队模式](docs/TEAM.md#zh)无需接入 Graph，支持导入 EML、共享历史与仪表盘，区分录入员和复核员。
- [#10](https://github.com/zeyongj/AP-AutoDownload/issues/10) Add six fictional requests. The full batch on a fresh ledger yields 26 emails, 10 PDFs, 29 pages and 11 emails for review including one payroll hold. 新增 6 封虚构申请。空台账运行全部样本后有 26 封邮件、10 份 PDF、29 页和 11 封待复核，其中 1 封因薪资复核暂缓。

### Upgrade / 升级

Back up the ledger and PDF archive together before upgrading. Fresh installations have an empty payroll review list. Sample 22 demonstrates a hold using a fictional name. Keep employee names and payroll references private. The public demo disables imports, PDF downloads and list management. A shared service requires a separate deployment behind an approved identity gateway.

升级前请一并备份台账与 PDF。新安装的薪资复核名单为空，第 22 封样本使用虚构姓名演示暂缓。请妥善保护员工姓名和核对编号。公开演示禁用导入、成品下载及名单管理。共享服务须在获批的身份验证网关后单独部署。

## [0.7.0] - 2026-12-15

### Auto Download

- [#1](https://github.com/zeyongj/AP-AutoDownload/issues/1) Preserve signed totals, flag conflicting currencies, prior payments, mixed evidence and changes to remittance instructions. 核对负数、币种、余额、正文与附件的差异，提示收款变更。
- [#2](https://github.com/zeyongj/AP-AutoDownload/issues/2) Give unseen mail priority in overlapping reads, isolate mailbox history and resume capped weekly scans. 优先读取未处理的邮件，分邮箱对账，超限周回扫可接续。
- [#3](https://github.com/zeyongj/AP-AutoDownload/issues/3) Verify files before linking and preview. Recover the duplicate index after interrupted publication. 关联与预览前验证成品，发布中断后保留防重记录。
- [#4](https://github.com/zeyongj/AP-AutoDownload/issues/4) Add a bilingual dashboard, session review count, searchable PDF library and local page viewer. 新增双语仪表盘、本次待核数、可搜索的 PDF 文件库和本机翻页预览。
- [#5](https://github.com/zeyongj/AP-AutoDownload/issues/5) Expand the offline mailbox from 6 to 20 fictional messages. Refresh the manuals, management report and demo. 样本由 6 封增至 20 封，更新手册、管理报告和演示。

### Upgrade / 升级

The new default is `test/` alongside `app.py`. Existing paths in the ledger and explicit `--out` arguments remain in effect. Nothing is moved. Pre-upgrade Graph batches have no mailbox scope. Overlap may download an email once more, with raw message digests still preventing duplicate publication.

默认输出改为项目内 `test/`。不搬动旧文件，沿用台账内的历史路径及显式指定的 `--out`。旧 Graph 批次没有邮箱归属，重叠时间段可能再次下载，仍按原信摘要防重。详见[审查与验收](docs/REVIEW-v0.6.md)。

## [0.6.0] - 2026-12-15

### Added
- Shared mailbox: enter the shared AP mailbox address once on the Microsoft 365 page. It is saved only on this computer (in the local `.state` folder, never in the code or the repository). Uses the delegated `Mail.Read.Shared` permission; your account also needs read (Full Access) permission on that mailbox. Leave the field blank to read your own mailbox.
- The inbox and all its subfolders are read, merged into one list in received-time order.
- Weekly look-back: once a week one read also covers the last 7 days, to catch emails moved into a subfolder or dragged back into the inbox later. Emails already imported are not processed again.
- Plain-language documentation, user manual (English and Chinese) and a summary report for management, as PDFs in `docs/`.
- Tests that check the PDFs show the current version and that no file in the repository holds a real email address.
- Code size in the READMEs and the management report, counted by `docs/count_lines.py`.
- Click-through demo in `docs/demo/` (built by `docs/build_demo.py`): the real interface replaying the six fictional samples in any browser, with no server, sign-in or saving.

### Changed
- Reads run in the background. The page stays usable during a read, including a 1000-email start-of-month batch and while waiting for the Microsoft sign-in. Only one read runs at a time; a timed read that falls due during another read waits a minute.
- Closing the app during a read records the unread emails as not read, so the next read covers them again.
- The tenant ID and client ID are remembered on this computer.
- The read position and the weekly look-back are kept separately for each mailbox.

## [0.5.0] - 2026-12-15

### Added
- Timed reads while the app is open: sign in once, then read every 5, 10, 15, 30 or 60 minutes, for up to 12 hours. The sign-in stays in memory only and is cleared on Stop, Exit, the 12-hour limit or a refused renewal. Needs the optional `offline_access` permission.
- "Read now" while timed reads are on, a header indicator and the last read's result.
- Automatic tests on Ubuntu, macOS and Windows (GitHub Actions).

### Changed
- Emails in the 15-minute read overlap that were already imported are recorded without being downloaded again.
- Token expiry, the next timed read and the 12-hour limit use wall-clock time, so a computer waking from sleep renews the sign-in and reads straight away.
- The per-read cap is 1000 emails.

### Fixed
- Selection never depends on read/unread status. An email already opened in Outlook is still processed (regression test added).

## [0.4.0] - 2026-12-15

### Added
- Each read takes everything received since the last read, oldest first, following pages up to the cap; the rest is read next time.
- Throttling and temporary network or service errors are retried automatically up to 3 times.

## [0.3.0] - 2026-12-14

### Added
- Mailbox reconciliation: every listed email gets exactly one recorded outcome, and mismatches, stops or possible gaps turn the result red.

### Changed
- English is the default for the interface, server messages and console.
- README and IT guide split into English and Chinese files.

### Fixed
- Re-sent invoices with a differently written vendor or invoice number could produce a second PDF.
- Bank detail changes were missed for common wordings and in attachments.
- An emoji in the email body stopped every PDF for that email.
- "Sub Total" next to "Total" left the amount blank.

## [0.2.0] - 2026-12-14

### Added
- Chinese and English interface with a language switch.
- MIT license and bilingual README.

## [0.1.0] - 2026-12-14

### Added
- Local read-only AP email trial: classify invoices, quotes and work orders, split by invoice and build trial PDFs, with a local ledger and duplicate checks.

[0.5.0]: https://github.com/zeyongj/AP-AutoDownload/releases/tag/v0.5.0
