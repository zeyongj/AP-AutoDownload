# Auto Download · v0.6.0 代码审查与 v0.7.0 验收

[English review](#english-review) · [审查基线 186b6a2](https://github.com/zeyongj/AP-AutoDownload/commit/186b6a282494bb7ed794b0c7ebaec84a5acc57e0) · [复测命令 / Reproduce](#reproduce)

**结论**　建议用于受控的本地归档试用。原版有三类高优先级问题，可能造成发票证据错误、邮件遗漏或归档状态失真。v0.7.0 增加了人工复核条件、收信对账和成品校验。抽取字段只用于整理和检索，入账和付款仍需独立审批。程序没有增加转发、发送、移动或更改邮件的功能。

以下行号均指 v0.6.0。审查沿着“收信 → 分类与拆分 → 归属核对 → 文件发布 → 再次读取”跟踪数据，使用虚构 EML、临时 SQLite 台账、模拟 Graph 响应和中断测试。P1 指可能导致凭证错误或遗漏的问题，P2 指影响核对效率和可验证性的问题。

## P1 · 发票与收款证据 [#1](https://github.com/zeyongj/AP-AutoDownload/issues/1)

原版 [store.py 第 330–344 行][publish] 在购方已确认、有发票页且没有告警时可自动生成本地 PDF。因此，以下识别错误可能直接进入成品文件名或装订内容。

| 旧版位置与复现 | 风险及 v0.7.0 处理 |
|---|---|
| [analyze.py 第 36–37 行][regex]、[122–145 行][money] 将 `(CAD 120.00)`、`CAD 120.00-` 和 `CAD 120.00 CR` 识别为正 120。`CAD 1 260.00` 的窄不换行空格使结果截成 1。 | 贷项方向可能颠倒，后一个例子的金额少 1,259 加元。现在负数保留符号并待核，分组空格按千位处理，含糊的数字串暂停。`(CAD) $120.00` 仍为正数。 |
| [同一段金额选择逻辑][money] 优先取第一个币种或高排名合计。`CAD 120.00 EUR` 未报冲突，票面 120、余额 0 也未提醒。 | 互斥币种或合计不再猜选。已识别的票面金额和待付余额不同时保留票面金额并提示核对预付款、抵扣或结清情况。 |
| [analyze.py 第 340–353 行][support] 只比较报价或工单首页。第二页换了购方和物业，仍能整份装订。 | 逐页比较已识别的供应商、购方和物业。发现冲突时整组交人工分配。明确共用且相符的报价仍可附在多张发票后。 |
| [analyze.py 第 377–385 行][body] 将同票号正文直接略过。正文 999.99、附件 120.00 时没有提示。 | 将可识别的正文发票与同号附件比较金额、币种、供应商、购方、物业和日期。差异阻止该票自动生成，相同副本不会多生成一张。 |
| [analyze.py 第 362–364 行][subject]、[405–412 行][bank] 和 [documents.py 第 75–100 行][html] 可漏掉回复主题中的 `New bank details`，以及仅在 HTML 版本显示的收款变更。 | 将收款变更检查与普通询款分类分开。检查标题、含引用的正文和可见 HTML 文字，归档仍选一份正文。遇到提示，使用已核实的独立联系方式复核收款人。 |

**回归证据**　[test_analyze.py](../test_analyze.py) 覆盖上述正反例、正常共用报价及多发票拆分。[test_documents.py](../test_documents.py) 验证富文本警示传递到两张发票、成品逐页图像与源页一致，以及原信页在最后。手工确认仍可生成，规则本身无法核实供应商身份。

## P1 · 邮件完整性 [#2](https://github.com/zeyongj/AP-AutoDownload/issues/2)

[graph_reader.py 第 589–617 行][graph] 先截断列表，再排除已读项。假设 A、B、C 同秒到达，上限为 2，重叠窗口会反复选到 A、B，C 可能长期不被下载。[store.py 第 125–134 行][scope] 查历史时没有按邮箱区分来源。[第 199–234 行][coverage] 仅比对数量，跳过邮件也可能显示对账正常，触顶的周回扫可能被登记为完成。

v0.7.0 保留首次最近 50 封的上限。增量读取先为未处理 ID 保留名额，再考虑重试和已导入记录。对账核对邮箱范围、ID 集合和导入摘要。触顶的周回扫保留原起点。已记录的跳过、失败和待重试项会提示核对，不会让单封坏信永久挡住后续邮件。

[test_graph_reader.py](../test_graph_reader.py) 模拟同秒到达和多文件夹竞争。[test_mail_coverage.py](../test_mail_coverage.py) 覆盖中断、跳过、历史范围及跨批次周回扫。已登记异常的批次仍可能前移读取进度，应按异常清单逐封核对。首次范围之外的历史邮件和回扫期外才移入的邮件仍可能缺失。

## P1 · 文件完整性与防重 [#3](https://github.com/zeyongj/AP-AutoDownload/issues/3)

[ledger.py 第 119–131 行][ledger] 在校验原文件前就可能将重发邮件标为重复。运行中移走首份 PDF，再用新邮件 ID 重发同一发票，界面仍可能显示关联成功。[store.py 第 443–451 行][index] 先发布再写疑似重复索引，两步间中断会留下索引缺口。

现在关联前检查完成状态、人工暂停状态和文件摘要。缺失或变更的文件暂停处理。防重索引随页码映射一起写入，查询只匹配已完成任务。网页成品预览按台账 ID 和页码读取，校验经过大小限制的文件副本后由工作进程渲染单页。浏览器无需提交本机路径。

[test_outputs.py](../test_outputs.py) 验证移走后重发、文件替换、越界页码、重启后打开旧目录中的文件和中断恢复。[test_store.py](../test_store.py) 覆盖同号改额和跨会话重复导入。台账记录依赖本机文件和数据库的保管。文件摘要可以发现内容变化，无法证明原发票真实有效。

## P2 · 运营指标与验收 [#4](https://github.com/zeyongj/AP-AutoDownload/issues/4) · [#5](https://github.com/zeyongj/AP-AutoDownload/issues/5)

[ui.html 第 264–287 行][session] 主要展示当前会话。[app.py 第 76–79 行][api] 只提供原附件页预览。[第 27–29 行][defaults] 使用旧默认目录，并将样本目录内所有 EML 当作测试邮件。新默认目录是项目内的 `test/`，显式 `--out` 继续有效。旧成品仍按原台账路径读取。样本入口只取清单中指定的 20 封邮件。

使用空台账、关闭 OCR、启用自动生成，按样本顺序执行两次。首次结果如下。

| 指标 | 实测值 | 口径 |
|---|---:|---|
| 邮件 | 20 | 按原始邮件字节摘要去重。不同邮件头的重发可计为新邮件。 |
| 生成 PDF | 8 | 台账已完成件数，包含后来被暂停的历史件。此次暂停成品为 0。 |
| PDF 页数 | 21 | 包含发票、报价、工单和原信页。共用页按每份实际成品计。 |
| 本次待核 | 7 | 样本 3、12、13、14、15、17、19，分别涉及损坏、修订、收款变更、正文票、工单归属、币种及缺页。 |
| 重复导入新增 PDF | 0 | 第二次导入后，8 个文件的名称和内容全部保持一致。 |

第一封样本拆为 5 页和 3 页两份。样本 10–12 的原件和重发金额同为 367.50，修订为 399.00，最终只有原件一份。样本 16 同时包含对账单和发票，仅发票页及原信进入成品。分类可以重叠，20 封共有 27 次标签命中。跨币种金额不汇总。

**经营判断**　样本故意集中异常，7/20 仅说明这批测试的待核量。评估节省工时应在同一业务期间、相同邮件范围内，分别记录人工基准工时和试用后的核对、返工、异常追查及系统维护工时。同时抽查自动归档件，记录错装订、漏件和重复生成。只有节省工时且质量达标，才有扩大使用范围的依据。

**试用边界**　未连接真实租户或使用真实邮件。扫描件、非标准数字格式、仅图片中的收款指示和超出规则覆盖的表述仍需人工检查。个人邮箱 `/me` 共用默认进度，切换个人身份时宜分开使用 `--state` 和 `--out`。保留原始 EML 以支持重新分析，台账摘要及渲染后的 PDF 无法重建整封原信。

---

<a id="english-review"></a>
## English review

**Recommendation.** Use v0.7.0 for a controlled local filing trial. The v0.6.0 review found three high-priority risks affecting document accuracy, mailbox completeness and archive integrity. The new checks route exceptions to review. Posting and payment authorization remain separate activities. The application adds no forwarding, sending, moving or modification of messages.

All line references point to the baseline commit linked above. The review traced ingestion, classification, splitting, allocation, publication and repeat reads using fictional messages, temporary ledgers, simulated Graph responses and interrupted writes. P1 findings concern wrong or missing records. P2 findings affect operational visibility and repeatable testing.

### P1 · Invoice and remittance evidence [#1](https://github.com/zeyongj/AP-AutoDownload/issues/1)

Under [store.py lines 330–344][publish], an invoice with a buyer, selected pages and no warnings could generate a local PDF automatically. The following errors could reach its filename or contents.

| Baseline evidence | Risk and v0.7.0 response |
|---|---|
| [analyze.py lines 36–37][regex] and [122–145][money] read `(CAD 120.00)`, `CAD 120.00-` and `CAD 120.00 CR` as positive 120. The narrow space in `CAD 1 260.00` reduced it to 1. | A credit could look like a charge. The second example understates the amount by CAD 1,259. Negative values now retain their sign and require review. Grouping spaces are recognized and ambiguous rows are held. `(CAD) $120.00` stays positive. |
| [The amount selector][money] silently chose CAD from `CAD 120.00 EUR` and ignored a zero balance against a total of 120. | Conflicting totals or currencies trigger review. When a recognized invoice total differs from the balance, the face amount is retained and the operator is prompted to check prior payments and credits. |
| [analyze.py lines 340–353][support] checked only page one of a quote or order. A continuation naming a different buyer and property could be included. | Recognized supplier, buyer and property fields are compared across pages. Conflicts leave the whole supporting document unassigned. Explicitly shared, consistent quotes still accompany each applicable invoice. |
| [analyze.py lines 377–385][body] suppressed a body invoice for 999.99 if an attachment had the same number and a total of 120.00. | Compare amounts, currencies, suppliers, buyers, properties and dates when present in both recognized records. Hold the affected invoice on disagreement and avoid a second output for a matching copy. |
| [analyze.py lines 362–364][subject] and [405–412][bank] and [documents.py lines 75–100][html] could miss `New bank details` in reply subjects or changes visible only in HTML. | Payment instruction checks now cover the subject, quoted body text and visible HTML separately from ordinary inquiry classification. One body is archived. Verify any change using an independently established contact. |

[test_analyze.py](../test_analyze.py) covers these counterexamples, valid shared quotes and splitting. [test_documents.py](../test_documents.py) checks warning propagation to both invoices, visual correspondence to the source pages and the email at the end. Operators can still confirm exceptions manually. The classifier cannot authenticate suppliers.

### P1 · Mailbox completeness [#2](https://github.com/zeyongj/AP-AutoDownload/issues/2)

[graph_reader.py lines 589–617][graph] capped the list before excluding previous imports. With A, B and C arriving in the same second and a cap of two, repeated overlapping reads could keep selecting A and B indefinitely. [store.py lines 125–134][scope] looked up source history without a mailbox scope. [Lines 199–234][coverage] relied on matching counts, could report a clean batch with skipped messages and could mark a capped weekly scan complete.

The first read retains its 50-message limit. Incremental reads prioritize unseen IDs, then retries, then known imports. Reconciliation compares mailbox scope, ID sets and saved import summaries. A capped weekly scan keeps its original starting point. Skips, failures and deferred retries remain visible without allowing one unreadable message to block later mail indefinitely.

[test_graph_reader.py](../test_graph_reader.py) simulates tied timestamps and competing folders. [test_mail_coverage.py](../test_mail_coverage.py) covers interruptions, skips, scope and continued weekly scans. Progress can advance with recorded exceptions, so review those items individually. Older mail outside the initial selection and late moves beyond the look-back window may still be missed.

### P1 · Integrity and duplicate detection [#3](https://github.com/zeyongj/AP-AutoDownload/issues/3)

[ledger.py lines 119–131][ledger] could declare a resend a duplicate before checking the original. Moving the PDF during a session and sending the same invoice under a new message ID could leave a false successful link. [store.py lines 443–451][index] published before writing the secondary duplicate index, leaving a gap during interruption.

Linking now checks completion, holds and the file digest. Missing or altered files enter a hold. The index is written alongside the page map and only completed jobs qualify for matching. Finished previews take a ledger ID and page number. A worker renders one page from a size-limited, verified snapshot. The browser supplies no local file path.

[test_outputs.py](../test_outputs.py) exercises resends after removal, replacement, page bounds, legacy paths after restart and interrupted publication. [test_store.py](../test_store.py) covers revised amounts and repeat imports across sessions. The controls depend on protecting the local files and database. Digests detect changes but cannot establish the authenticity of an original invoice.

### P2 · Operations and acceptance [#4](https://github.com/zeyongj/AP-AutoDownload/issues/4) · [#5](https://github.com/zeyongj/AP-AutoDownload/issues/5)

[ui.html lines 264–287][session] focused on the current session. [app.py lines 76–79][api] previewed source pages only. [Lines 27–29][defaults] used the legacy output path and treated all EML files in the example directory as samples. The project now defaults to `test/`, honors `--out` and retains recorded paths for earlier outputs. The sample action uses an explicit list of 20 messages.

Two ordered passes used a fresh ledger with OCR off and automatic generation enabled.

| Metric | Observed | Definition |
|---|---:|---|
| Emails | 20 | Count distinct raw message digests. A resend with changed headers can be a new email. |
| PDFs generated | 8 | Count completed ledger outputs, including historical files later placed on hold. Zero outputs were on hold in this run. |
| PDF pages | 21 | Include invoices, quotes, orders and email pages. Shared pages count once per package containing them. |
| Session emails to review | 7 | Samples 3, 12, 13, 14, 15, 17 and 19 cover damage, revision, bank changes, a body invoice, unclear order allocation, ambiguous currency and a missing page. |
| Additional PDFs on repeat import | 0 | All eight filenames and byte sequences remained unchanged on the second pass. |

Sample 1 produced five-page and three-page packages. Samples 10–12 sent an original and resend for 367.50 followed by a revision for 399.00. Only the original remained. Sample 16 combined a statement and an invoice. Only the invoice and email pages entered the package. Labels overlap, with 27 assignments across 20 messages. Currency amounts are kept separate.

**Operating assessment.** The examples deliberately concentrate exceptions. The 7/20 review workload describes this test set alone. To evaluate labor savings, compare manual baseline hours with time spent on review, rework, exception investigation and maintenance for the same mail population and period. Sample automatically filed packages for wrong attachments, omissions and duplicates. Require acceptable quality as well as positive time savings before expanding the trial.

**Limits.** No live tenant or real messages were used. Scans, unusual number formats, remittance instructions embedded in images and unfamiliar wording still need human checks. Personal `/me` reads share a default progress scope. Use separate `--state` and `--out` paths when switching personal identities. Keep original EML files for reanalysis. Ledger digests and rendered PDFs cannot reconstruct the full source message.

<a id="reproduce"></a>
## 复测命令 / Reproduce

安装项目依赖后，在仓库根目录运行。以下测试使用临时目录及模拟邮箱接口。

Run from the repository root with the project dependencies installed. These tests use temporary directories and simulated mail access.

```sh
python -B -m unittest test_analyze test_documents test_store test_examples test_outputs test_graph_reader test_mail_coverage test_i18n.Catalog
```

[publish]: https://github.com/zeyongj/AP-AutoDownload/blob/186b6a282494bb7ed794b0c7ebaec84a5acc57e0/store.py#L330-L344
[regex]: https://github.com/zeyongj/AP-AutoDownload/blob/186b6a282494bb7ed794b0c7ebaec84a5acc57e0/analyze.py#L36-L37
[money]: https://github.com/zeyongj/AP-AutoDownload/blob/186b6a282494bb7ed794b0c7ebaec84a5acc57e0/analyze.py#L122-L145
[support]: https://github.com/zeyongj/AP-AutoDownload/blob/186b6a282494bb7ed794b0c7ebaec84a5acc57e0/analyze.py#L340-L353
[body]: https://github.com/zeyongj/AP-AutoDownload/blob/186b6a282494bb7ed794b0c7ebaec84a5acc57e0/analyze.py#L377-L385
[subject]: https://github.com/zeyongj/AP-AutoDownload/blob/186b6a282494bb7ed794b0c7ebaec84a5acc57e0/analyze.py#L362-L364
[bank]: https://github.com/zeyongj/AP-AutoDownload/blob/186b6a282494bb7ed794b0c7ebaec84a5acc57e0/analyze.py#L405-L412
[html]: https://github.com/zeyongj/AP-AutoDownload/blob/186b6a282494bb7ed794b0c7ebaec84a5acc57e0/documents.py#L75-L100
[graph]: https://github.com/zeyongj/AP-AutoDownload/blob/186b6a282494bb7ed794b0c7ebaec84a5acc57e0/graph_reader.py#L589-L617
[scope]: https://github.com/zeyongj/AP-AutoDownload/blob/186b6a282494bb7ed794b0c7ebaec84a5acc57e0/store.py#L125-L134
[coverage]: https://github.com/zeyongj/AP-AutoDownload/blob/186b6a282494bb7ed794b0c7ebaec84a5acc57e0/store.py#L199-L234
[ledger]: https://github.com/zeyongj/AP-AutoDownload/blob/186b6a282494bb7ed794b0c7ebaec84a5acc57e0/ledger.py#L119-L131
[index]: https://github.com/zeyongj/AP-AutoDownload/blob/186b6a282494bb7ed794b0c7ebaec84a5acc57e0/store.py#L443-L451
[session]: https://github.com/zeyongj/AP-AutoDownload/blob/186b6a282494bb7ed794b0c7ebaec84a5acc57e0/ui.html#L264-L287
[api]: https://github.com/zeyongj/AP-AutoDownload/blob/186b6a282494bb7ed794b0c7ebaec84a5acc57e0/app.py#L76-L79
[defaults]: https://github.com/zeyongj/AP-AutoDownload/blob/186b6a282494bb7ed794b0c7ebaec84a5acc57e0/app.py#L27-L29
