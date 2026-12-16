% Auto Download
%% How the trial works
%%% Version {VERSION} · December 2026 · For accounts payable, managers and IT

Auto Download creates local PDF packages for invoices and expense requests. On macOS or Windows, open the local app and drop exported .eml files into the browser. Connecting a mailbox is optional.

> The trial never initiates a payment, posts to an accounting system or sends mail. An operator still needs to compare each file with the source and apply the organization's approval controls.

## Regular processing from email to PDF

1. **Register the source.** The app identifies exact repeats by email digest. Forwarded mail can contain an old invoice.
2. **Read the evidence.** Local rules classify messages and pages. Statements, inquiries, credit notes, notices, flyers or voicemail can accompany an invoice. Check scanned text by hand.
3. **Split and match.** Include shared quotes and work orders only with invoices they explicitly cover. Check missing pages, uncertain currency, unclear matches and bank changes.
4. **Compare prior filings.** The app compares buyer, supplier, number and evidence. Resends can link to existing files. Check changes, spelling variations and incomplete identifiers manually.
5. **Create a local copy.** Eligible PDFs begin with the invoice or request form, then the supporting pages and email text. The original email stays unchanged.

## Reading the dashboard

| Measure | Scope and interpretation |
| --- | --- |
| Emails | Distinct original email contents registered in this local ledger, including samples. A new delivery can carry an old invoice. |
| PDFs and pages | Completed files and the sum of their pages, including support and email text. A file later held for verification remains a historical output. |
| Needs review | Emails requiring attention in the current session. Track unresolved work before exiting. |
| Email distribution | One email can have several labels. The sum of label counts can exceed the email total. |

**Example.** A single email can produce two invoice PDFs. One request with two supporting receipts can produce one PDF containing the form, both receipts and the email. Keep the submission and the files it generates distinct when evaluating volume.

---

## Regular checks for expense requests

Auto Download recognizes **Petty Cash**, **Employee Reimbursement** and **Cheque Request**. The request form identifies what was claimed. Receipts document what was spent. Compare both sources even when the requested total seems plausible.

| Control | Evidence and interpretation |
| --- | --- |
| Coverage | Match distinct receipt references to the form rows. Compare the declared count when available. A page count alone cannot establish completeness. |
| Amount by reference | Check the full amount on each receipt against the corresponding line in the same currency. Exclude the subtotal and avoid adding taxes twice. |
| Requested total | Sum the form rows and the receipt amounts independently. Compare each with the declared total. A correct sum can conceal incorrect allocations. |

**Example 25.** The receipts for ER-105 total CAD 68.25, the same as the request. The form assigns CAD 42.00 to the receipt for CAD 26.25 and vice versa. The line check catches the error.

> Missing, ambiguous or unreadable evidence needs follow-up. For scans, compare the original images and enter the form rows and receipts separately with page references. A check may remain unresolved even if the other two pass.

## Payroll review

The **Review list** starts empty. Sample ER-102 demonstrates a hold with a fictional name. On a match, verify identity and payment route with payroll. Confirm the check and record an internal reference to release a case. Removing a name does not clear a hold.

## What the browser does

- **Local app.** Each workstation runs its own process and SQLite ledger. The dashboard, duplicate history and review list belong to that ledger. For Express and the single Scanner pilot, see page 3.
- **Public demo.** Only fictional messages are visible. File imports, PDF downloads and list management are disabled.
- **Private team pilot.** Use the approved internal site. Staff share mail, PDFs and a live review queue. Only supervisors can edit the list, release holds, file manually or export audit events. See the final page for handoffs.

---

## Express merge for evaluation

On local and private team installations, Express applies only when an operator enables PDF creation and opts in before importing an .eml. It does not apply to Microsoft 365 reads or the sample batch. It is also available for eligible .eml imports in the single Scanner pilot.

| Decision | Result |
| --- | --- |
| Request identified | Petty Cash, Employee Reimbursement or Cheque Request with at least one readable PDF can qualify. Other mail follows normal rules. |
| Original order | Combine all PDF pages and supported images in attachment order. Append the email last. A supporting page can precede the request form. |
| Checks skipped | No OCR, receipt inventory, line matching or total calculation. Payroll screening uses readable text only. A name in an image can be missed. |
| Reasons to stop | Payroll holds, detected bank changes and damaged or unsupported attachments block the copy. Review the original. Keep unresolved cases on hold. |

An **unverified** download lets the operator check page coverage and order. The dashboard includes these PDFs in its output total. Keep their count separate when measuring checked work. Choose **Re-analyze** in the local or team app for regular checks.

## External pilot and Supervisor dashboard

Use Chrome or Edge. Each role receives its own private access file. Anyone with a copy can act in that role.

- **Scanner.** Open **https://zeyongj.github.io/AP-AutoDownload/pilot/** with the original **.scanner**. Open local history while the engine downloads. The first import loads PDF tools. The browser verifies and caches encrypted components. PDFs and the ledger stay local. OCR runs locally if enabled.
- **Share totals.** Off by default. Enable on one profile to share 12 cumulative counts including prior work. No names, files, amounts, categories or payroll flags are sent. The host sees normal request metadata.
- **Supervisor.** Use **.supervisor** at **https://zeyongj.github.io/AP-AutoDownload/supervisor/**. While visible it checks every 10 seconds. Distinguish last change from last successful check. Export only the latest CSV. Stopping updates leaves the last snapshot.

---

## Local storage and verification

- **Output.** The default folder is test beside app.py. The **--out** option selects another folder. Upgrading does not move older files. Leave them at their recorded locations.
- **Records.** The **--state** option selects the ledger directory, normally .state. Back up history.sqlite3 alongside the archive to retain processing records, file locations, digests, review names and connection settings.
- **Temporary data.** The program clears temporary email copies on normal exit. PDFs include financial information and the email text. Restrict access, check sync settings and follow organizational backup, encryption and retention policies.
- **Preview.** The PDF library searches file names in the ledger. The app checks completed files on startup and verifies their digests before preview. Investigate missing or changed files and protect the ledger.

> Use separate output and state folders for samples and live trials. Use a separate state folder for each work account. A new ledger cannot recognize invoices processed in another ledger.

## Microsoft 365 boundaries

The app reads the inbox and its subfolders. It excludes folders outside that tree. It does not move, delete or mark messages as read. The first batch covers up to the latest 50 emails. Later reads normally use a 15-minute overlap and take up to 1,000 new items. A weekly seven-day look-back helps detect moves. Older mail can fall outside these windows.

Each listed item receives an outcome. Check imported, skipped, failed and unread-due-to-interruption counts against the listing. Investigate deferred items as well. Previously imported mail can count toward a batch without adding a new email to the dashboard. A recorded failure can coexist with an advancing read position.

## IT configuration

| Setting | Requested configuration |
| --- | --- |
| Desktop application | Single tenant, public client, http://localhost redirect, authorization code with PKCE. No client secret. |
| Delegated read access | Mail.Read for the user's own mailbox or Mail.Read.Shared plus authorized mailbox access for a shared mailbox. No send or write scope. |
| Optional timed reads | offline_access while the app is open, for up to 12 hours. The app keeps sign-in tokens in memory. |
| Connections | Local UI on 127.0.0.1. Microsoft sign-in and Graph use login.microsoftonline.com and graph.microsoft.com. |

See IT-Graph.md. Tests use synthetic messages and simulated Graph responses. Verify permissions, folder coverage and read status in an authorized pilot.

---

## Hand off work on the private site

Everyone in one workspace can see its active mail, attachments, shared ledger and archived PDFs. Use a separate workspace for each team that needs restricted access.

1. Open **Dashboard** to see cumulative emails, PDFs and pages. **Active reviews** counts open tasks. A case can be both assigned and on hold. Avoid adding these counts together.
2. In **Queue**, choose **Unassigned** and select **Claim**. Select **Mine** to return. Release a task to hand it back. If a colleague changed the case first, refresh and read the new state before trying again.
3. A supervisor can assign work, resolve a review with a reason or reopen it. Resolve only after checking the evidence. A review decision cannot clear a payroll hold, repair a PDF or authorize payment.
4. The visible dashboard, queue and audit log check for changes every five seconds when idle. Close any dialog to resume updates. If disconnected, reconnect and refresh before making a decision.
5. After a restart, reimport the same original EML if source pages are unavailable. Choose **Re-analyze** as needed. Keep the original EML under your organization's retention policy.

## Trace a decision

Supervisors can filter **Audit log** by operator ID, record reference, action or result and export a filtered CSV. Times are UTC. Keep exports private. A download records a request and cannot prove the file was saved.

## Read a scan in the external Scanner

1. Leave **Express merge** off. Turn on **On-device OCR** before import. The first use downloads about 6.1 MB of extra components. Recognition runs in this browser.
2. Import the EML. Up to eight pages with little readable text per email are eligible for English and Simplified Chinese recognition. Reimport the original to retry a review case without a PDF.
3. In **Email history**, expand **OCR text**. Check names, amounts and page coverage against the originals. Search uses local excerpts of up to 2,400 characters per page. A high confidence score can still hide an error.

> Scans stay in review. OCR text is excluded from both shared totals and the summary CSV. This setting starts off on each reload.
