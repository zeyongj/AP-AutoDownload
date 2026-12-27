"""Chinese / English messages for the local UI and console.

中文是程序内部的原始语言。界面选择 English 时，本地服务在返回结果前把提示文字翻译成英文；
邮件内容、文件名、票号等业务数据保持原样，不做翻译。

Chinese is the internal source language. When the UI is set to English, the local
server translates operator-facing messages just before they are returned. Mail
content, file names, invoice numbers and other business data are never translated.
"""
import os
import re

LANGS = ('zh', 'en')

# Exact message -> English.
EN = {
    '已跳过受保护的附件，整封邮件未生成副本。': 'Skipped a protected attachment. No copy was created for this email.',
    '无法完整读取受保护的附件，请提供获授权的打开密码。': 'Protected attachment skipped. A valid authorized opening password is required.',
    '下载极速核对副本': 'Downloaded Express review copy',
    '该记录目前不在待复核队列中。': 'This record is no longer pending review.',
    '原邮件不可用或已改变，请重新导入完全相同的原件。': 'The original email is unavailable or changed. Reattach the exact original.',
    '无法完整读取邮件及附件，请检查格式、加密或损坏情况。':
        'Could not read the entire email and its attachments. Check for unsupported, encrypted or damaged files.',
    '请每批选择 1 至 20 封邮件。': 'Choose 1 to 20 emails for each batch.',
    '已达批量下载大小上限，请分批下载。': 'The batch size limit was reached. Download the remaining emails separately.',
    '极速合并需要至少一个可读取的 PDF 附件。': 'Express requires at least one readable PDF attachment.',
    '部分附件无法合并，已暂停极速出件。': 'Express stopped because the complete package could not be assembled.',
    '极速合并请求': 'Express requested',
    '极速合并未核验': 'Express PDF created without verification',
    '此操作需要主管权限。': 'Supervisor access is required.',
    '下载已验证的成品': 'Verified PDF download',
    '请通过申请复核流程核对收据。': 'Use the claim workflow to reconcile the receipts.',
    '请联系薪资管理员核实。': 'Check with payroll administrator.',
    '薪资复核暂缓': 'Payroll hold',
    '更新薪资复核名单': 'Review list updated',
    '薪资复核已记录': 'Payroll check recorded',
    '仍需核对原件，未自动生成。': 'Check the originals. No PDF was created automatically.',
    '申请归档已核对': 'Claim package checked',
    '请重新核对三项检查并确认原件。': 'Re-run all three checks and confirm the original evidence.',
    '名单格式无效。请每行输入一人，姓和名用逗号分隔。': 'Enter one person per line, with a comma between family and given names.',
    '请先重新分析原信，确认已与薪资管理员核实并填写核对编号。': 'Reopen the original, confirm the payroll check and enter a reference (3–80 letters, numbers or . / - _).',
    '原件存在明确差异，请索取更正后的申请表或收据并重新导入。': 'The originals disagree. Obtain the corrected form or receipts and import the updated message.',
    '请核对申请表页码。': 'Check the form page.',
    '收据页码必须指向本邮件的收据原页。': 'Use an original receipt page from this message.',
    '需提供一张明确的申请表和对应收据。': 'Supply one identifiable form and its receipts.',
    '请填齐申请编号、付款单位、收款人、日期、币种和总额。': 'Complete the request number, entity, payee, date, currency and total.',
    '请核对表单收据数量和逐笔明细。': 'Check the receipt count and the individual rows.',
    '正文与附件中的同号发票信息不一致，请核对原件': 'The same invoice number has conflicting details in the email and attachment. Compare the originals.',
    '发票合计与待付余额不同，请核实已付款项及抵扣': 'Invoice total and balance due differ. Verify any prior payments or credits.',
    '过去 7 天的邮件超过回扫上限，下次将继续回扫未处理的邮件。': 'The seven-day scan reached its limit. The next read will continue with unprocessed email.',
    'Word 或 Excel 文件未能完整转换，请核对原件。':
        'Word or Excel conversion was incomplete. Check for protected files, unsupported content or missing formula results.',
    'HTML 正文未能完整排版，请核对原信。':
        'The HTML email could not be printed completely. Check the original before filing.',
    '邮件主题、正文版本或附件中的财务信息不一致，请核对原信。':
        'Financial details conflict across the subject, email versions or attachments. Check the original.',
    '转换后页数不符。': 'The page count changed during conversion.',
    '成品核验失败': 'PDF verification failed',
    '成品不可用，请核实原归档件。': 'PDF unavailable. Check the original archive file.',
    '预览页码无效。': 'Invalid preview page.',
    '定时读取': 'Timed reads',
    '未确认开启定时读取。': 'Timed reads were not confirmed.',
    '定时读取已开启。': 'Timed reads are already on.',
    '请选择 5、10、15、30 或 60 分钟。': 'Choose 5, 10, 15, 30 or 60 minutes.',
    '此前已导入，未重复下载': 'Already imported earlier; not downloaded again',
    '续期登录未通过（组织可能要求重新验证），定时读取已暂停，请重新登录后再开启。':
        'The sign-in could not be renewed (your organization may require you to verify again). Timed reads are paused; sign in again to turn them back on.',
    '程序已退出，定时读取已停止，内存中的登录已清除。':
        'The program has exited. Timed reads stopped and the in-memory sign-in was cleared.',
    '已停止，内存中的登录已清除': 'Stopped; the in-memory sign-in was cleared',
    '本机处理出错，本轮定时读取未完成，下一轮会再试。':
        'A local processing error stopped this timed read. The next round will try again.',
    '未取得续期授权，无法定时读取。请让 IT 为该桌面应用批准 offline_access 委托权限。':
        'No renewable sign-in was granted, so timed reads cannot run. Ask IT to approve the offline_access delegated permission for this desktop app.',
    '登录已过期，请重新登录。': 'The sign-in has expired. Please sign in again.',
    '续期登录未通过（组织可能要求重新验证），自动读取已暂停，请重新登录。':
        'The sign-in could not be renewed (your organization may require you to verify again). Reading is paused; please sign in again.',
    # app.py
    '本机服务没有该操作。': 'The local service does not support this action.',
    '无效输入。': 'Invalid input.',
    '人工暂缓': 'Put on hold manually',
    '保留待核，不自动重试': 'Kept for review; will not be retried automatically',
    '应付账款 · 本地只读试用。退出请点网页的退出按钮或按 Ctrl+C。':
        'Auto Download · local read-only trial. To exit, click Exit on the web page or press Ctrl+C.',
    '仅在本机使用，请勿转发此链接。': 'For use on this computer only. Do not share this link.',
    '该目录已有程序运行，请使用原窗口或先退出原实例。':
        'The program is already running for this folder. Use the existing window or exit that instance first.',
    '无效样本。': 'Invalid sample.',
    '试用目录不可用。': 'The trial output folder is not available.',
    '未确认本次登录和读取。': 'Sign-in and reading for this batch were not confirmed.',
    '已退出。': 'Exited.',
    '请在文件管理器中打开显示的输出路径。': 'Please open the output path shown here in your file manager.',
    '会话不可用，请通过启动窗口重新打开。': 'Session unavailable. Please reopen it from the launcher window.',
    '请求或邮件超出限制。': 'The request or email exceeds the size limit.',
    '未读完整，已跳过。': 'Not fully received; skipped.',
    '操作未完成，请检查文件是否完整、磁盘空间与目录权限。':
        'The action did not finish. Check that the file is complete, and check disk space and folder permissions.',
    # worker.py
    '未知操作': 'Unknown operation',
    '本地解析或转换失败。请核对文件、页面、磁盘及权限。':
        'Local parsing or conversion failed. Check the file, pages, disk and permissions.',
    '格式或内容异常，请核对原邮件。': 'Unexpected format or content. Please check the original email.',
    # store.py
    '转换超时，已暂停该任务。': 'Conversion timed out; this job has been paused.',
    '解析进程中断，未发布文件。请核对原件及运行环境。':
        'The parsing process stopped; no file was published. Check the original and the runtime environment.',
    '无效记录。': 'Invalid record.',
    '该记录已退出本次会话，请重新导入原邮件。':
        'This record is no longer in the current session. Please import the original email again.',
    '成品已丢失或被外部修改，请核实原归档件。':
        'The output file is missing or was changed outside the program. Please check the original archived file.',
    '文件为空或超过 32 MiB，已跳过。': 'The file is empty or larger than 32 MiB; skipped.',
    '人工重新分析': 'Re-analyzed manually',
    '保留现有文件，仅重新分析原信': 'Existing files kept; only the original email was re-analyzed',
    '按原信摘要跳过重复分析。如需核对原页，可点“重新分析”。':
        'Skipped repeat analysis based on the original email digest. To check the original pages, click "Re-analyze".',
    '先前有待核项，请重新分析后人工处理。':
        'There were items to review earlier. Please re-analyze and handle them manually.',
    '未确认购方法人，请核实后填写。': 'Buyer entity not confirmed. Please check and fill it in.',
    '文种未确认，请核对内容。': 'Document type not confirmed. Please check the content.',
    '已分析': 'Analyzed',
    '等待复核': 'Waiting for review',
    '请先完成原件分析。': 'Please finish analyzing the original first.',
    '票据字段格式无效。': 'Invalid invoice field format.',
    '请核实购方、供应商和票号。': 'Please check the buyer, vendor and invoice number.',
    '请核实并填写购方、供应商及票号，单项最长 150 字。':
        'Please check and fill in the buyer, vendor and invoice number (150 characters max each).',
    '日期格式应为 YYYY-MM-DD。': 'Date format must be YYYY-MM-DD.',
    '金额应为数字，最多两位小数。': 'Amount must be a number with at most two decimal places.',
    '币种请填三位字母代码，无法判断时留空。':
        'Enter a three-letter currency code, or leave it blank if unknown.',
    '页码无效。': 'Invalid page numbers.',
    '页码必须来自此邮件的附件页。': "Page numbers must come from this email's attachment pages.",
    '发票页与正文发票须二选一，页码不得重复。':
        'Use either invoice pages or an invoice in the email body, not both. Page numbers must not repeat.',
    '支持文件中含发票页，请核对后分开处理。':
        'The supporting pages include an invoice page. Please check and handle it separately.',
    '请确认票据字段和附件归属。': 'Please confirm the invoice fields and which attachments belong to it.',
    '原始发票页或正文片段已有归档记录，不能更改票号重复发布。':
        'These original invoice pages or body text are already archived; they cannot be published again under a different invoice number.',
    '所选发票页已参与其他归档任务，禁止重复使用。':
        'The selected invoice pages are already used by another archive job and cannot be reused.',
    '原成品仍在等待核实，无法确认已归档。':
        'The original output is still waiting for verification, so it cannot be confirmed as archived.',
    '关联已有文件': 'Linked to existing file',
    '同票号的证据有变化，已保留原版，请核对修订。':
        'The evidence for this invoice number changed. The original was kept; please check for a revision.',
    '路径冲突、成品缺失或暂存件存疑，请核实后单独重试。':
        'Path conflict, missing output or doubtful staged file. Please check and retry this one separately.',
    '暂停': 'Paused',
    '人工确认生成': 'Generated after manual confirmation',
    '人工确认非重复': 'Operator confirmed not a duplicate',
    '邮箱对账': 'Mailbox reconciliation',
    '读取中断，未取得原信。': 'Reading stopped before this email was downloaded.',
    '本机处理出错，未完成分析，需人工核对。': 'A local error stopped the analysis of this email. Please check it by hand.',
    '对账不一致：有邮件没有对应的处理记录，请重新读取本批并核对。':
        'Reconciliation mismatch: some emails have no recorded outcome. Read this batch again and check.',
    '本批 50 封都是上次之后的新邮件，两次读取之间可能还有更多邮件没有读到，请在 Outlook 中核对。':
        'All 50 emails in this batch are new since the last read, so more emails may have arrived in between that were not read. Please check in Outlook.',
    '首次读取只覆盖最近 50 封，更早的邮件未读取。之后每次会读取上次之后的全部新邮件。':
        'The first read covers only the latest 50 emails; older emails were not read. From now on each read covers everything received since the last one.',
    '上次之后的新邮件超过单次上限，本次已从最早的开始读到上限，请再读一次以继续读取其余邮件。':
        'More new emails arrived than one read allows. This read started from the oldest and stopped at the limit; read again to continue with the rest.',
    '“已读到”的位置没有前移，下次会重新读取这一段。':
        'The “read up to” point did not move forward, so this period will be read again next time.',
    '自动重试': 'Automatic retry',
    '上次读取时间格式无效。': 'The last-read time is not valid.',
    '单次读取上限无效。': 'The per-read limit is not valid.',
    '邮件列表缺少收件时间，已停止读取。': 'The message list has no received time, so reading stopped.',
    '自动重试后仍未取得原信，需人工核对。': 'The email still could not be downloaded after automatic retries. Please check it by hand.',
    '自动生成试用件': 'Trial file generated automatically',
    '本机发布失败，请检查目录权限、空间和命名冲突。':
        'Local publishing failed. Check folder permissions, disk space and file name conflicts.',
    # ledger.py
    '缺少业务键或证据摘要': 'Missing business key or evidence digest',
    '同一业务键的证据不同': 'Different evidence for the same business key',
    '未发布任务的路径已变更': 'The path of an unpublished job has changed',
    '任务没有可发布的占位': 'The job has no placeholder to publish',
    '文件为空': 'The file is empty',
    # documents.py
    'HTML 已转为可见文字，链接和远程图片未加载。':
        'HTML was converted to visible text; links and remote images were not loaded.',
    '正文主要为图片，请核对原信。': 'The body is mostly images. Please check the original email.',
    '纯文本为空，已使用 HTML 正文的可见文字。':
        'The plain-text body is empty; the visible text of the HTML body was used.',
    '部分正文字符无法解码，请核对原信。':
        'Some body characters could not be decoded. Please check the original email.',
    '邮件正文无法解码，不生成成品。': 'The email body could not be decoded; no output will be generated.',
    '图片过大或多帧，请拆分后重试。': 'The image is too large or has multiple frames. Please split it and retry.',
    '不支持的页面尺寸': 'Unsupported page size',
    '邮件为空或超过 32 MiB，已暂停。': 'The email is empty or larger than 32 MiB; paused.',
    '无法识别邮件头，请提供原始 EML。': 'Email headers could not be read. Please provide the original EML.',
    '正文或邮件头过长，请人工检查。': 'The body or headers are too long. Please check manually.',
    '邮件格式存在异常，请核对是否有缺失附件。':
        'The email format is irregular. Please check for missing attachments.',
    '邮件嵌套过深。': 'The email is nested too deeply.',
    '附件超过 60 个，请分批核实。': 'More than 60 attachments. Please verify them in batches.',
    '语音仅分类，未播放或转写。': 'Voice messages are only classified, not played or transcribed.',
    '含嵌套原信，需单独导入所附 EML。':
        'Contains an attached original email. Import the attached EML separately.',
    '存在扫描件或低文字量页面，请人工确认页码、字段和附件后再生成。':
        'Scanned or low-text pages found. Please confirm page numbers, fields and attachments before generating.',
    '未确定发票页，请指定页码或检查外链。':
        'Invoice pages not determined. Please specify page numbers or check for external links.',
    '可能是外链发票，未访问任何链接。':
        'This may be an invoice behind an external link. No links were opened.',
    '当前字体缺少部分字符。请设置支持原信字符的 AP_FONT 字体后重试。':
        'The current font is missing some characters. Set AP_FONT to a font that supports them and retry.',
    '空正文不能作为发票。': 'An empty body cannot be used as an invoice.',
    '正文超出 80 页，需人工检查。': 'The body exceeds 80 pages and needs a manual check.',
    '原信正文不可用，请补件。': 'The original email body is not available. Please provide a replacement.',
    '请选一组发票页或正文发票，且页码不能重复。':
        'Choose one set of invoice pages or a body invoice, with no repeated page numbers.',
    '存在无效页码。': 'There are invalid page numbers.',
    '正文发票必须是原文中连续、未经修改的区块。':
        'A body invoice must be a continuous, unmodified block of the original text.',
    '附件缓存已改变，请重新载入原信。':
        'The attachment cache has changed. Please load the original email again.',
    '成品体积超过 128 MiB，请核对页数。': 'The output exceeds 128 MiB. Please check the page count.',
    '成品页数不符。': 'The output page count does not match.',
    # analyze.py
    '日期的月日顺序不明确': 'The month/day order of the date is ambiguous',
    '开票日期无效': 'Invalid invoice date',
    '识别到多个互相冲突的合计金额或币种': 'Several conflicting totals or currencies were found',
    '负数金额，须确认是否为贷项': 'Negative amount; please confirm whether it is a credit',
    '有发票特征但未识别独立抬头，须确认文种':
        'Looks like an invoice but no separate heading was found; please confirm the document type',
    '同一页出现多个主编号，须人工核实或拆页':
        'Several main numbers on one page; please verify manually or split the page',
    '同页另有发票编号，须核实是否一页多票':
        'Another invoice number appears on the same page; please check for several invoices on one page',
    '缺少可读文本，需 OCR 或人工查看': 'No readable text; OCR or a manual look is needed',
    '页码范围无效': 'Invalid page range',
    '含期初和期末余额': 'Contains opening and closing balances',
    '页首单位名称': 'company name at top of page',
    '页首及重复单位名称': 'company name at top of page and repeated',
    '抬头字段': 'heading field',
    '同号相邻页无连续页码，须核实属于续页还是重复副本':
        'Adjacent pages with the same number lack page sequence; check whether it is a continuation or a duplicate copy',
    '同文件连续页次，沿用上页文种': 'Consecutive page in the same file; type taken from the previous page',
    '页数缺失、顺序异常或总页数冲突': 'Missing pages, wrong order or conflicting page totals',
    '无明确对应票号': 'no clear matching invoice number',
    '出现排除或否定条件': 'exclusion or negative condition found',
    '支持文件的主编号缺失或重复': 'supporting document number missing or repeated',
    '支持文件的页次或主编号存疑': 'supporting document page sequence or number is doubtful',
    '发票号缺失或重复': 'invoice number missing or repeated',
    '引用范围冲突': 'conflicting reference scope',
    '发票引用': 'referenced by invoice',
    '反向引用': 'references the invoice',
    '原信说明': 'stated in the email',
    '无法识别文种或续页归属': 'Could not identify the document type or which document this page continues',
    '正文可能是发票，请核实发票范围及第一页':
        'The body may be an invoice. Please check the invoice range and first page',
    '正文提及发票，未发现完整的可归档票据':
        'The body mentions an invoice, but no complete invoice to archive was found',
    '邮件提示有发票，但未找到可归档票据，请检查附件或外链':
        'The email says an invoice is attached, but none was found to archive. Check attachments or external links',
    '催款与已收款或无需付款的表述并存，请人工复核':
        'A payment request appears together with "payment received" or "no payment due". Please review manually',
    '可能涉及收款资料变更，请通过独立渠道核实':
        'May involve a change of payment details. Please verify through an independent channel',
    '同一封邮件出现多个相同主票号，请核实副本或分组':
        'The same invoice number appears more than once in this email. Please check copies or grouping',
    '页 ID 必须唯一': 'Page IDs must be unique',
    # graph_reader.py
    '请在系统浏览器选择获授权的工作账户。4 分钟内完成登录。':
        'In the system browser, choose your authorized work account. Finish signing in within 4 minutes.',
    '登录已取消或未获同意。请核对单租户桌面应用和只读委托权限。':
        'Sign-in was cancelled or consent was not given. Check the single-tenant desktop app and read-only delegated permission.',
    '登录超时，请核对桌面应用重定向地址 http://localhost 后重试。':
        'Sign-in timed out. Check the desktop app redirect URI http://localhost and retry.',
    '只读连接拒绝未核准的地址或操作。': 'The read-only connection refused an unapproved address or action.',
    '邮件服务响应格式异常。': 'The mail service response has an unexpected format.',
    '返回权限超出本次只读范围或缺少指定权限，请使用专用只读应用。':
        'The granted permissions exceed this read-only scope or lack the required one. Please use a dedicated read-only app.',
    '未取得有效的只读访问令牌。': 'No valid read-only access token was obtained.',
    '服务返回了无效的邮件标识。': 'The service returned an invalid message ID.',
    '请检查租户和应用程序客户端 ID。': 'Please check the tenant ID and application (client) ID.',
    '请填写租户 GUID 和应用程序客户端 GUID，无需密码或密钥。':
        'Enter the tenant GUID and application (client) GUID. No password or secret is needed.',
    '试用版每批仅读取 1 至 50 封邮件。': 'The trial reads 1 to 50 emails per batch.',
    '指定范围内没有找到邮件。': 'No emails found in the selected range.',
    '已完成只读登录，正在查找收件箱的子文件夹。': 'Signed in read-only. Looking for subfolders of the inbox.',
    '邮箱地址格式无效，请填写完整的共享邮箱地址，或留空读取本人邮箱。':
        'The mailbox address is not valid. Enter the full shared mailbox address, or leave it blank to read your own mailbox.',
    '当前登录的权限与要读取的邮箱不符，请重新登录。':
        'The current sign-in does not match the mailbox to read. Please sign in again.',
    '分页参数偏离指定邮箱的读取范围。': 'A page link went outside the mailbox being read.',
    '无法读取共享邮箱：请核对本机设置里的邮箱地址，并请 IT 确认已批准 Mail.Read.Shared，且你的账户对该共享邮箱有读取（完全访问）权限。':
        'Cannot read the shared mailbox. Check the mailbox address in the local settings, and ask IT to confirm that '
        'Mail.Read.Shared is approved and that your account has read (Full Access) permission on the shared mailbox.',
    '正在读取邮件，请等这一轮结束后再试。': 'A mailbox read is already running. Please try again when it has finished.',
    '本轮另外回扫了过去 7 天的邮件（含子文件夹），已导入过的不会重复处理。':
        'This read also looked back over the last 7 days (including subfolders). Emails already imported were not processed again.',
    '过去 7 天的邮件超过回扫上限，只回扫了较早的部分，请在 Outlook 中核对子文件夹里较新的邮件。':
        'There were more emails in the last 7 days than the look-back limit, so only the earlier part was checked. '
        'Please check newer emails in subfolders in Outlook.',
    '程序正在退出，本批未读完，下次会接着读取。':
        'The program is closing. This batch was not finished; the next read will continue from here.',
    '已达到本地分页限制，请缩小范围。': 'The local paging limit was reached. Please narrow the range.',
    '无法在本机建立临时登录回调，请检查本地回环端口权限。':
        'Could not open a temporary local sign-in callback. Check loopback port permissions.',
    '无法启动默认浏览器，请检查本机默认浏览器设置。':
        'Could not open the default browser. Check the default browser setting.',
    '授权无效或已过期，请重新登录。': 'Authorization is invalid or expired. Please sign in again.',
    '账户未获只读权限，请核对本人邮箱的 Mail.Read 委托授权。':
        'The account lacks read permission. Check the delegated Mail.Read consent for your mailbox.',
    '找不到本人收件箱，请核对登录的工作账户。': 'Your inbox was not found. Check the work account you signed in with.',
    '邮件服务暂时限流，请稍后手动重试。': 'The mail service is throttling requests. Please retry manually later.',
    '连接失败或响应不完整，请检查网络和本机证书设置。':
        'Connection failed or the response was incomplete. Check the network and local certificate settings.',
    '服务返回了无效的结构化数据。': 'The service returned invalid structured data.',
    '邮件服务返回重复分页，已停止读取。': 'The mail service returned a repeated page; reading stopped.',
    '邮件列表格式异常。': 'The message list has an unexpected format.',
    '无效分页链接。': 'Invalid paging link.',
    '分页链接超出指定邮箱范围，已停止。': 'A paging link went outside the selected mailbox; stopped.',
    '分页参数偏离本人收件箱最新邮件的读取范围。':
        'Paging parameters left the range of the latest messages in your inbox.',
    '邮件服务未返回完整内容，已停止本批读取。':
        'The mail service did not return complete content; reading for this batch stopped.',
    '服务返回的内容长度无效。': 'The service returned an invalid content length.',
    '邮件服务返回的元数据超过本机限制。': 'Metadata from the mail service exceeds the local limit.',
    '连接中断，未处理不完整的邮件数据。': 'Connection interrupted; incomplete email data was not processed.',
    '未返回有效的 MIME 原信，需人工核对。': 'No valid MIME original was returned; manual check needed.',
    '服务要求跳转，只读连接已拒绝。': 'The service asked for a redirect; the read-only connection refused it.',
    '登录验证未通过，请核对租户、客户端 ID、桌面回调与授权配置。':
        'Sign-in verification failed. Check the tenant, client ID, desktop callback and consent settings.',
    '原信已移走或不可读取，需人工核对。': 'The original email was moved or cannot be read; manual check needed.',
    '原信大于 32 MiB，已跳过，需人工核对。': 'The original email is larger than 32 MiB; skipped, manual check needed.',
    '登录回调已接收。请关闭此标签页并返回本地程序。':
        'Sign-in callback received. Close this tab and return to the local program.',
    '未完成授权。请返回本地程序。': 'Authorization was not completed. Please return to the local program.',
}

# Field and document names used inside composed messages.
WORDS = {
    '票号': 'invoice number', '供应商': 'vendor', '开票日期': 'invoice date',
    '发票合计': 'invoice total', '币种': 'currency', '购方': 'buyer', '物业': 'property',
    '报价': 'Quote', '工单': 'Service order',
}
_cap = lambda s: s[:1].upper() + s[1:]


def _word(s):
    return WORDS.get(s, s)


def _list(s, sep='、'):
    return ', '.join(tr(x, 'en') for x in s.split(sep))


# Messages built from parts: (pattern, builder). Captured business data stays as is.
RULES = [
    (r'已开启，每 (\d+) 分钟读取一次，最长 (\d+) 小时',
     lambda m: f'Turned on: reads every {m[1]} minutes, for up to {m[2]} hours'),
    (r'已连续定时读取 (\d+) 小时，已自动停止并清除登录，请重新登录后再开启。',
     lambda m: f'Timed reads ran for {m[1]} hours and stopped automatically; the sign-in was cleared. Sign in again to turn them back on.'),
    (r'(报价|工单) (.+?) 待人工分配（(.+)）',
     lambda m: f'{_word(m[1])} {_ident(m[2])} needs manual assignment ({_list(m[3])})'),
    (r'(报价|工单) (.+?)（(.+)）', lambda m: f'{_word(m[1])} {_ident(m[2])} ({_list(m[3])})'),
    (r'(.+) 第(\d+)页：(.+)', lambda m: f'{m[1]} p.{m[2]}: {tr(m[3], "en")}'),
    (r'(.+) 第(\d+)页', lambda m: f'{m[1]} p.{m[2]}'),
    (r'未可靠识别(.+)', lambda m: f'Could not reliably identify the {_word(m[1])}'),
    (r'同组页面的(.+)有冲突', lambda m: f'Conflicting {_word(m[1])} across pages in the group'),
    (r'(票号|供应商|购方|物业)不一致', lambda m: f'{_word(m[1])} mismatch'),
    (r'主标题 (.+)', lambda m: f'Main heading {m[1]}'),
    (r'页次 (\d+)/(\d+)', lambda m: f'Page {m[1]}/{m[2]}'),
    (r'主编号 (.+)', lambda m: f'Main number {m[1]}'),
    (r'合计 (.+)', lambda m: f'Total {m[1]}'),
    (r'供应商来自(.+)', lambda m: f'Vendor from {tr(m[1], "en")}'),
    (r'(.+) · (\d+) 张发票候选', lambda m: f'{m[1].replace("、", ", ")} · {m[2]} invoice candidate(s)'),
    (r'(\d+) 项提示，未自动重试', lambda m: f'{m[1]} item(s) flagged; not retried automatically'),
    (r'已关联现有文件 · (.+)', lambda m: f'Linked to existing file · {m[1]}'),
    (r'人工确认生成 · (.+)', lambda m: f'Generated after manual confirmation · {m[1]}'),
    (r'已生成 · (.+)', lambda m: f'Generated · {m[1]}'),
    (r'已登记的原信 · (.+)', lambda m: f'Already registered email · {m[1]}'),
    (r'未能解析 · (.+)', lambda m: f'Could not parse · {m[1]}'),
    (r'小型内嵌图未装订，需对照原信 · (.+)',
     lambda m: f'Small inline image not included; compare with the original email · {m[1]}'),
    (r'(.+) 解码存在异常，请复核。', lambda m: f'{m[1]} has decoding problems. Please review.'),
    (r'(.+) 暂不支持，请在本机安全转换后复核。',
     lambda m: f'{m[1]} is not supported yet. Convert it safely on this computer, then review.'),
    (r'(.+) 超出页数或文字上限，已跳过。', lambda m: f'{m[1]} exceeds the page or text limit; skipped.'),
    (r'(.+) 无法读取，可能加密、损坏或格式不支持。',
     lambda m: f'{m[1]} cannot be read; it may be encrypted, damaged or in an unsupported format.'),
    (r'正在获取邮件列表（(\d+) 个文件夹）。', lambda m: f'Getting the list of emails ({m[1]} folder(s)).'),
    (r'收件箱的子文件夹超过 (\d+) 个，已停止读取，请先整理文件夹或联系 IT。',
     lambda m: f'The inbox has more than {m[1]} subfolders. Reading stopped; tidy up the folders or contact IT.'),
    (r'收件箱的子文件夹超过 (\d+) 层，已停止读取，请先整理文件夹或联系 IT。',
     lambda m: f'The inbox subfolders are nested more than {m[1]} levels deep. Reading stopped; tidy up the folders or contact IT.'),
    (r'只读获取第 (\d+) / (\d+) 封邮件。',
     lambda m: f'Reading email {m[1]} of {m[2]} (read-only).'),
    (r'邮件服务暂时不可用，(\d+) 秒后第 (\d+) 次自动重试。',
     lambda m: f'The mail service is temporarily unavailable. Automatic retry {m[2]} in {m[1]} seconds.'),
    (r'第 (\d+) 次自动重试（等待 (\d+) 秒）：(.*)',
     lambda m: f'Automatic retry {m[1]} (waited {m[2]} seconds): {tr(m[3], "en")}'),
    (r'第 (\d+) 封读取失败。(.*)', lambda m: f'Email {m[1]} could not be read. {tr(m[2], "en")}'.strip()),
    (r'第 (\d+) 封已跳过。(.*)', lambda m: f'Email {m[1]} skipped. {tr(m[2], "en")}'.strip()),
    (r'邮件服务返回 HTTP (\d+)，本批读取已停止。',
     lambda m: f'The mail service returned HTTP {m[1]}; reading for this batch stopped.'),
    (r'对账：邮箱列出 (\d+) 封，已记录 (\d+) 封（导入 (\d+)，跳过 (\d+)，失败 (\d+)，未读完 (\d+)）。',
     lambda m: f'Reconciliation: the mailbox listed {m[1]} email(s) and {m[2]} have a recorded outcome '
               f'(imported {m[3]}, skipped {m[4]}, failed {m[5]}, not read {m[6]}).'),
    (r'有 (\d+) 封未能处理，请在 Outlook 中人工核对。',
     lambda m: f'{m[1]} email(s) could not be processed. Please check them in Outlook.'),
    (r'另有 (\d+) 封此前失败或跳过的邮件未在本批重试，请在 Outlook 中核对。',
     lambda m: f'{m[1]} previously failed or skipped emails were not retried in this batch. Check them in Outlook.'),
    (r'本批未读完：(\d+) 封未取得原信，请稍后重新读取。',
     lambda m: f'This batch did not finish: {m[1]} email(s) were not downloaded. Please read again later.'),
    (r'疑似重复：同一供应商已有同票号的成品 (.+)。如已核对不是重复，请勾选“已核对：这不是重复发票”后再生成。',
     lambda m: f'Possible duplicate: this supplier already has a finished PDF with the same invoice number, {m[1]}. If you have checked that it is not a duplicate, tick “Checked: this is not a duplicate invoice” and generate again.'),
    (r'疑似重复：同一供应商、同一物业已有同金额同日期的成品 (.+)。如已核对不是重复，请勾选“已核对：这不是重复发票”后再生成。',
     lambda m: f'Possible duplicate: this supplier already has a finished PDF for the same property, amount and date, {m[1]}. If you have checked that it is not a duplicate, tick “Checked: this is not a duplicate invoice” and generate again.'),
    (r'正文有 (\d+) 个字符无法用当前字体显示，PDF 中以 □ 代替，请对照原信。',
     lambda m: f'{m[1]} character(s) in the email cannot be shown with the current font; they appear as □ in the PDF. Compare with the original email.'),
    (r'文件缺失或不是普通文件：(.+)', lambda m: f'File missing or not a regular file: {m[1]}'),
    (r'文件摘要不符：(.+)', lambda m: f'File digest mismatch: {m[1]}'),
    (r'目标路径已被占用：(.+)', lambda m: f'Target path already in use: {m[1]}'),
    (r'目标与临时文件来源不同：(.+)', lambda m: f'Target and staged file differ: {m[1]}'),
]
RULES = [(re.compile(p, re.S), f) for p, f in RULES]


def _ident(s):
    m = re.fullmatch(r'(.+) 第(\d+)页', s)
    return f'{m[1]} p.{m[2]}' if m else s


def tr(text, lang='zh'):
    """Translate one operator message. Unknown text (business data) is returned unchanged."""
    if lang != 'en' or not isinstance(text, str) or not text:
        return text
    if text in EN:
        return EN[text]
    for rx, build in RULES:
        m = rx.fullmatch(text)
        if m:
            return build(m)
    return text


# Response keys whose values are operator messages, not business data.
MESSAGE_KEYS = {'error', 'message', 'notes', 'warnings', 'errors', 'evidence', 'why', 'result', 'action', 'info', 'text'}


def _deep(value, lang):
    if isinstance(value, str):
        return tr(value, lang)
    if isinstance(value, list):
        return [_deep(v, lang) for v in value]
    if isinstance(value, dict):
        return {k: _deep(v, lang) for k, v in value.items()}
    return value


def localize(data, lang):
    """Return a copy of an API response with operator messages in `lang` ('zh' keeps Chinese)."""
    if isinstance(data, list):
        return [localize(v, lang) for v in data]
    if not isinstance(data, dict):
        return data
    out = {}
    for k, v in data.items():
        if k in MESSAGE_KEYS:
            out[k] = _deep(v, lang)
        elif k == 'headers' and isinstance(v, dict):
            # Only the placeholder subjects made by this program are translated.
            out[k] = dict(v, Subject=tr(v['Subject'], lang)) if re.match(
                r'(已登记的原信|未能解析) · ', str(v.get('Subject', ''))) else v
        elif k == 'invoices' and isinstance(v, list):
            out[k] = [dict(localize(i, lang), linked=str(i.get('result') or '').startswith('已关联'))
                      if isinstance(i, dict) else i for i in v]
        elif isinstance(v, (dict, list)) and k not in ('pages', 'files', 'labels', 'kinds'):
            out[k] = localize(v, lang)
        else:
            out[k] = v
    return out


def pick(value):
    """Normalize a requested language to 'zh' or 'en'."""
    value = str(value or '').strip().lower().replace('_', '-')
    if value.startswith('zh'):
        return 'zh'
    if value.startswith('en'):
        return 'en'
    return ''


def system_lang():
    """Default console language: AP_LANG if set to zh or en, otherwise English."""
    return pick(os.environ.get('AP_LANG')) or 'en'
