# Microsoft 365 只读邮件试用 · IT 注册申请

用途为应付账款邮件分类、发票拆分与本地 PDF 试用。请在公司租户内审核一项专用的桌面应用注册，并通过组织内部渠道把以下两项标识提供给试用人。

- Directory (tenant) ID，目录或租户 ID
- Application (client) ID，应用程序或客户端 ID

## 拟用配置

| 项目 | 请求 |
| --- | --- |
| 支持账户 | 本组织目录，单租户，企业 Microsoft 365 公有云工作账户 |
| 应用类型 | 原生公共桌面客户端，Mobile and desktop applications |
| 回调 URI | http://localhost ，运行时使用回环临时端口 |
| 登录 | 由系统浏览器执行 OAuth 2.0 授权码流及 PKCE S256，遵循组织 MFA 与条件访问 |
| Microsoft Graph | 仅委托权限 Mail.Read。按组织策略审批并限定试用用户 |
| 无需授予 | 应用程序权限、Mail.Send、Mail.ReadWrite、Mail.Read.Shared、offline_access 或客户端密钥 |

请保留现有安全策略。如果租户策略不允许本地公共客户端或本地发票文件存储，请保持 EML 试用并告知限制。无需发送密码、证书、验证码、令牌或原始邮件。

## 数据与限制

- 当前版本只允许从本人收件箱取得按 receivedDateTime 倒序排列的前 50 个邮件 ID 和原始 MIME。上限由客户端实施，Mail.Read 委托权限本身并非只覆盖这 50 封。应用不会列出其他邮箱或文件夹。
- 邮箱接口只使用 GET。令牌交换只向 Microsoft 登录服务提交 OAuth 参数。程序不在磁盘保存访问令牌，不申请后台刷新。浏览器及组织的登录会话由现有身份策略管理。
- 应用联系 login.microsoftonline.com 和 graph.microsoft.com。企业认证页面可能转入组织管理的登录域。交互界面只监听 127.0.0.1 的临时端口，认证回调另开本地临时侦听器。
- 解析、OCR、分类和 PDF 生成在客户端进行。完整邮件副本与附件在运行期暂存于操作系统临时目录。正常退出时清理。处理台账与试用 PDF 留在本机，含财务信息，请核实目录访问控制、磁盘加密、同步和保留政策。
- 当前只完成了合成邮件和模拟授权响应验证。正式取信前请使用获准的试用账号验证回调、代理、证书链、权限范围和只读行为。请对比前后邮件数、已读状态、文件夹、已发送邮件记录及应用审计。

---

# Microsoft 365 read-only email trial · IT registration request (English)

Purpose: accounts payable email classification, invoice splitting and local trial PDFs. Please review one dedicated desktop app registration in the company tenant, and give these two identifiers to the trial user through an internal channel:

- Directory (tenant) ID
- Application (client) ID

## Requested configuration

| Item | Request |
| --- | --- |
| Supported accounts | This organization's directory only (single tenant), Microsoft 365 commercial cloud work accounts |
| App type | Public client, Mobile and desktop applications |
| Redirect URI | http://localhost (a temporary loopback port is used at run time) |
| Sign-in | OAuth 2.0 authorization code flow with PKCE S256 in the system browser, following the organization's MFA and Conditional Access |
| Microsoft Graph | Delegated permission Mail.Read only. Approve and limit trial users according to policy |
| Not needed | Application permissions, Mail.Send, Mail.ReadWrite, Mail.Read.Shared, offline_access or a client secret |

Please keep existing security policies. If tenant policy does not allow local public clients or local invoice file storage, keep using the EML trial and tell the user about the limit. Do not send passwords, certificates, verification codes, tokens or original emails.

## Data and limits

- This version only fetches the IDs and raw MIME of the first 50 messages in the user's own inbox, ordered by receivedDateTime descending. The limit is enforced by the client; the delegated Mail.Read permission itself is broader than these 50 messages. The app does not list other mailboxes or folders.
- The mailbox API is used with GET only. The token exchange only posts OAuth parameters to the Microsoft sign-in service. No access token is saved to disk and no background refresh is requested. Browser and organization sign-in sessions are managed by existing identity policies.
- The app contacts login.microsoftonline.com and graph.microsoft.com. Enterprise sign-in pages may redirect to an organization-managed sign-in domain. The interface listens only on a temporary 127.0.0.1 port; the sign-in callback uses a separate temporary local listener.
- Parsing, OCR, classification and PDF building run on the client. Full email copies and attachments are kept in the operating system's temporary folder while running and cleared on normal exit. The processing ledger and trial PDFs stay on the computer and contain financial information: please check folder access control, disk encryption, sync and retention policies.
- So far only synthetic emails and simulated authorization responses have been tested. Before reading real mail, use an approved trial account to check the callback, proxy, certificate chain, permission scope and read-only behaviour. Compare message counts, read status, folders, sent items and app audit logs before and after.
