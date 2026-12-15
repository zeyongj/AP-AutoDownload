**English** · [中文](IT-Graph.zh-CN.md)

# Microsoft 365 read-only email trial · IT registration request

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
