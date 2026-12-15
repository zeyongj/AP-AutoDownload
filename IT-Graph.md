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
| Microsoft Graph | Delegated permission Mail.Read. Approve and limit trial users according to policy |
| Optional: timed reads | Delegated `offline_access`, only if the user wants the app to read on a timer while it is open (see below). Manual reads never request it |
| Not needed | Application permissions, Mail.Send, Mail.ReadWrite, Mail.Read.Shared or a client secret |

Please keep existing security policies. If tenant policy does not allow local public clients or local invoice file storage, keep using the EML trial and tell the user about the limit. Do not send passwords, certificates, verification codes, tokens or original emails.

## Data and limits

- This version only reads the user's own inbox. It requests message IDs and receivedDateTime, then the raw MIME of each listed message. The first read takes the 50 newest messages. Later reads use `$filter=receivedDateTime ge <last read time minus 15 minutes>`, oldest first, following `@odata.nextLink`, up to 1000 messages per read; anything beyond that is read next time. These limits are enforced by the client; the delegated Mail.Read permission itself is broader. The app does not list other mailboxes or folders.
- Throttling (429) and temporary service or network errors are retried automatically up to 3 times, honouring `Retry-After` (at most 120 seconds) or waiting 2, 4 and 8 seconds.
- The mailbox API is used with GET only. The token exchange only posts OAuth parameters to the Microsoft sign-in service. No token is ever saved to disk. A manual read requests Mail.Read only and gets no refresh token. Browser and organization sign-in sessions are managed by existing identity policies.
- **Timed reads while open (optional).** The user signs in once with MFA and the app also requests `offline_access`. The refresh token is kept only in the app's memory and is used to get a new access token shortly before the old one expires. Reads then run every 5, 10, 15, 30 or 60 minutes (user's choice) while the app stays open, for at most 12 hours; after that the app clears the sign-in and the user signs in again. Stopping timed reads or exiting the app clears the tokens at once. If renewal is refused, for example because Conditional Access sign-in frequency requires a new MFA, timed reads pause and the app asks the user to sign in again. Each start, stop and pause is written to the local processing log. If your policy does not allow `offline_access` for this app, manual reads keep working.
- The app contacts login.microsoftonline.com and graph.microsoft.com. Enterprise sign-in pages may redirect to an organization-managed sign-in domain. The interface listens only on a temporary 127.0.0.1 port; the sign-in callback uses a separate temporary local listener.
- Parsing, OCR, classification and PDF building run on the client. Full email copies and attachments are kept in the operating system's temporary folder while running and cleared on normal exit. The processing ledger and trial PDFs stay on the computer and contain financial information: please check folder access control, disk encryption, sync and retention policies.
- So far only synthetic emails and simulated authorization responses have been tested. Before reading real mail, use an approved trial account to check the callback, proxy, certificate chain, permission scope and read-only behaviour. Compare message counts, read status, folders, sent items and app audit logs before and after.
