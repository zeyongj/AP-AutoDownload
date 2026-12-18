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

- **Local app.** Each workstation runs its own process and SQLite ledger. The dashboard, duplicate history and review list belong to that ledger. For Express and the external Scanner pilot, see page 3.
- **Public demo.** Only fictional messages are visible. File imports, PDF downloads and list management are disabled.
- **Private team pilot.** Use the approved internal site. Staff share mail, PDFs and a live review queue. Only supervisors can edit the list, release holds, file manually or export audit events. See the final page for handoffs.

---

## Express merge for evaluation

On local and private team installations, Express applies only when an operator enables PDF creation and opts in before importing an .eml. It does not apply to Microsoft 365 reads or the sample batch. The external Scanner also offers Express for ordinary invoices. See the last page.

| Decision | Result |
| --- | --- |
| Eligible requests | All modes cover Petty Cash, Employee Reimbursement and Cheque Request with a readable PDF. Local and team Express cover only these three. |
| Request page order | Combine all PDF pages and supported images in attachment order. Append the email last. A supporting page can precede the request form. |
| Checks skipped | No OCR, receipt inventory, line matching or total calculation. Payroll screening uses readable text only. A name in an image can be missed. |
| Reasons to stop | Payroll holds, detected bank changes and damaged or unsupported attachments block the copy. Review the original. Keep unresolved cases on hold. |

An **unverified** download lets the operator check page coverage and order. The dashboard includes these PDFs in its output total. Keep their count separate when measuring checked work. Choose **Re-analyze** in the local or team app for regular checks.

## External pilot and Supervisor dashboard

- **Scanner.** Use **https://zeyongj.github.io/AP-AutoDownload/pilot/** with the assigned file and one regular Chrome or Edge profile. The browser checks access online and processes mail locally. Only the original Scanner can use the standalone offline edition.
- **Managed seats.** Scanner 1, 2, 3 and General each report 12 counts automatically. Messages, amounts, PDFs and payroll flags stay local. The host handles network and authentication metadata.
- **Owner.** Open **https://zeyongj.github.io/AP-AutoDownload/supervisor/** with **Owner.supervisor**. Compare work and revoke or restore one seat. The original read-only dashboard still shows only legacy totals.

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

## Assign the four online seats

Assign one Chrome or Edge profile per seat. Keep a private record of assignments. Deliver each file separately and unchanged. Anyone with a copy can use its role.

| Access file | Where to use it | What it does |
| --- | --- | --- |
| Scanner-1.scanner, Scanner-2.scanner, Scanner-3.scanner | Scanner | Assign one file per operator. Each seat has its own local history and reports its own totals. |
| General.scanner | Scanner | Reserve for the owner's own imports and downloads. These appear under General. |
| Owner.supervisor | Supervisor | Compare the four seats, export a CSV and manage access. This file cannot import mail or open the operators' PDFs. |

## Read workload accurately

- **Reporting.** Each seat reports automatically. Select a seat to see all 12. The visible dashboard checks every ten seconds. A change time cannot prove attendance.
- **Totals.** General and past work from revoked seats count toward the team total. Legacy work stays separate. Use the latest cumulative CSV only.
- **Example.** The same email on two seats counts twice. Assign each submission once and compare seat totals with actual assignments.

## Stop access to one seat

1. Open Supervisor with **Owner.supervisor**. In **Work by scanner**, check the seat, choose **Revoke** and confirm **Revoke access**. Check the new status.
2. The service rejects new unlocks and reports for that seat immediately. The standard page checks every 30 seconds and before imports and downloads. If verification fails, reconnect before continuing. Other seats keep working.
3. Select **Restore** and confirm **Restore access** to reuse the same file. If it was lost, leave access revoked and ask IT to replace it. Counts and downloaded copies remain.

> Legacy sharing stays optional. The old supervisor sees legacy counts only. This dashboard cannot revoke legacy offline copies.

---

## Hand off work on the private site

All members see active mail, attachments, the ledger and archived PDFs. Separate teams that need restricted access.

1. **Dashboard** shows cumulative mail, PDFs and pages. **Active reviews** counts open tasks. Assigned and held counts can overlap.
2. In **Queue**, choose **Unassigned**, then **Claim**. Find work under **Mine**. Release it to hand it back. If someone else changed the case, refresh and check before retrying.
3. Supervisors can assign, resolve with a reason or reopen. Resolution cannot clear a payroll hold, repair evidence or authorize payment.
4. The visible dashboard, queue and audit log check for changes every five seconds when idle. Close dialogs or reconnect and refresh to resume.
5. Keep original EML files. After a restart, reimport the original and choose **Re-analyze** if pages are missing.

## Trace a decision

Supervisors can filter **Audit log** by operator ID, reference, action or result and export CSV. Times are UTC. Protect exports. A download request cannot prove a file was saved.

## Download invoices in the external Scanner

1. **Outlook.** Drop the message into Scanner. If no file arrives, save the .eml or .msg and drop or paste the file. Unicode MSG needs plain text or HTML and stored attachments. Use EML for RTF-only mail, desktop and team imports.
2. **Express merge.** Enable before import. In **Email history**, choose **Download PDF**. Each invoice comes first, followed by its supporting pages or attached conversation, then the email. Extra nested files need review.
3. **Photos.** With one clear invoice PDF, Express puts each photo on its own page in attachment order. A single scanned page can qualify if the message identifies the invoice and photos. Check images against the originals.
4. **Layout.** Use bookmarks and search email text. Eligible static invoices keep text. Other pages render as images. Scanner hides redundant tracking links.
5. **History.** Retry a pending invoice with the same file or use **Express PDF** if shown. For an older Express copy, select **Compact PDF** and the original. Only downloads increase. The archive stays unchanged.
6. **Standard review.** Leave Express off. Open **Review** and check pages and fields. Confirm before choosing **Create PDF** if available. Escalate unresolved holds.

> **EXPRESS MODE** copies use EXPRESS_MODE_*.pdf filenames and skip OCR, receipt, field and amount checks. They do not approve payment. Payroll holds, payment changes and damaged files can block output. Up to 50 emails, 32 MiB each. Optional local OCR covers eight English or Simplified Chinese scans per email.
