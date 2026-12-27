% Auto Download
%% How the trial works
%%% Version {VERSION} · December 2026 · For accounts payable, managers and IT

Auto Download creates local PDF packages for invoices and expense requests. On macOS or Windows, open the local app and drop EML or supported MSG files into the browser. Connecting a mailbox is optional.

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

## How document conversion works

The desktop app, the private team service and the external Scanner use the same print layout for supported content. The desktop runs it locally, the team service runs it on the internal host and Scanner runs it inside the browser. No Office installation, Graph permission or remote conversion service is required for file import.

## What the PDF preserves

- **HTML body.** Supported formatting includes table rows, alignment, lists, quoted replies and pictures referenced by content ID (CID) in the message. Scripts stay inactive. The renderer never requests remote styles, fonts or images.
- **Word (.docx).** Paragraphs, lists, tables, explicit page breaks and embedded PNG or JPEG pictures flow into the PDF. Simple headers and footers appear once each.
- **Excel (.xlsx).** Visible sheets print in order with supported number formats, merged cells and static logos. Formula cells use their stored values. Conversion never recalculates a workbook or refreshes a data connection.

> Keep the original. Fonts, page breaks and image placement can change. A saved formula result can be stale even when the PDF matches the workbook exactly.

## How exceptions are handled

1. **Check the review reason.** Macros, missing formula results, hidden data and unsupported objects can block export. See the last page for older formats and password prompts.
2. **Obtain complete evidence.** Request a readable PDF export or supported file from the sender. Confirm the supplier, invoice number, allocation and total against the original.
3. **Retain the trail.** Keep prior records and check for a resend or revision. A new file can carry an old invoice number. Express copies still require independent payment approval.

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

- **Local app.** Each workstation runs its own process and SQLite ledger. The dashboard, duplicate history and review list belong to that ledger. For Express and the external Scanner pilot, see page 4.
- **Public demo.** Only fictional messages are visible. File imports, PDF downloads and list management are disabled.
- **Private team pilot.** Use the approved internal site. Staff share mail, PDFs and a live review queue. Only supervisors can edit the list, release holds, file manually or export audit events. See the final page for handoffs.

---

## Express merge for evaluation

On the local or private team site, enable PDF creation and **EXPRESS MODE** before file import. Microsoft 365 reads and samples always use regular checks.

| Decision | Result |
| --- | --- |
| Invoices | One copy per clear invoice group. Put the invoice first, supporting pages next and email last. |
| Eligible requests | Petty Cash, Employee Reimbursement and Cheque Request need a readable PDF or a supported Word or Excel file. |
| Request page order | Combine all supported documents and images in attachment order. Append the email last. A supporting page can precede the request form. |
| Checks skipped | No OCR, receipt inventory, line matching or total calculation. Payroll screening uses readable text only. A name in an image can be missed. |
| Reasons to stop | Payroll holds, detected bank changes and damaged or unsupported attachments block the copy. Review the original. Keep unresolved cases on hold. |

An **unverified** download lets the operator check page coverage and order. The dashboard includes these PDFs in its output total. Keep their count separate when measuring checked work. Choose **Re-analyze** in the local or team app for regular checks.

## External pilot and Supervisor dashboard

- **Scanner.** Use **https://zeyongj.github.io/AP-AutoDownload/pilot/** with the assigned file and one regular Chrome or Edge profile. The browser checks access online and processes mail locally. Only the original Scanner can use the standalone offline edition.
- **Managed seats.** Each Scanner and General reports 12 counts automatically. Messages, amounts, PDFs and payroll flags stay local. The host handles network and authentication metadata.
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

## Assign online seats

Use one regular Chrome or Edge profile per seat. Record each assignment privately. Anyone with a copy of an enabled file can use it.

| Access file | Open | Purpose |
| --- | --- | --- |
| Scanner-1.scanner, Scanner-2.scanner, Scanner-3.scanner | Scanner | Assign one per operator. Each has local files and reports separate counts. |
| General.scanner | Scanner | Reserve for the owner's imports and downloads. |
| Owner.supervisor | Supervisor | Add seats, compare work, export CSV and manage access. No access to mail or PDFs. |

## Add an external Scanner

1. Open Supervisor with **Owner.supervisor**. Select **Add scanner**, then **Choose General.scanner**. Choose your enabled General file and select **Create & download**.
2. Verify the download before dismissing the notice. Select **Save** if needed. Give the assigned person only their new file and the Scanner link. Keep Owner and General private. If the new file is lost, revoke that seat.
3. General occupies slot 4. New files start at **Scanner-5.scanner**. The limit is 100 slots including General and revoked seats.

## Read workload accurately

Each seat automatically reports 12 counts. The visible page checks every ten seconds. The latest CSV includes General and past work on revoked seats. Legacy totals stay separate. Assign each email once. Importing it on two seats counts it twice.

## Stop access to one seat

1. In **Work by scanner**, check the seat, choose **Revoke** and confirm **Revoke access**. New unlocks and reports are blocked. Scanner checks every 30 seconds and before imports and downloads. Other seats keep working.
2. **Restore** and **Restore access** enable the same file and its copies. Leave lost files revoked. Counts and downloaded copies remain.

> Legacy sharing stays optional. The original Supervisor sees only legacy totals. Offline copies cannot be revoked remotely.

---

## Manage private team access

Sign in at your internal site as a **Supervisor**. Open **Scanners**. The external pilot uses separate credentials. Its access files have no effect on company sign-in.

1. **Add scanner.** Get the exact **Gateway user ID** from IT. Use a unique, permanent ID such as staff-003. Add only staff authorized to view the full workspace. Your identity gateway handles sign-in. IT controls Supervisor roles.
2. **Revoke access.** Confirm the account. Further requests are blocked and its assigned reviews return to the queue. Other accounts, payroll holds, archived PDFs and counts remain in place. Content already seen or downloaded cannot be recalled.
3. **Restore access.** Confirm the same ID and ask the operator to reopen the internal site. Reassign tasks as needed. If the row changed, refresh before retrying. Check the decision in **Audit log**.

## Compare workload by Scanner

| Measure | What counts |
| --- | --- |
| Emails and reimports | Count each distinct email once for its first importer. Count repeats separately for the person making them. |
| PDFs and pages | Count output for the person generating the files. Express PDFs are included. Downloads count requests. |
| Open reviews | Outstanding tasks on this person's imports, including those assigned to a colleague. |
| Assigned | All active claims held by this person. A claim can also be an open review. |

If A imports a message and B claims its review, A has one open review and B has one assignment. There is only one case. **Export CSV** covers all listed Scanners and uses operator aliases. Store exports privately. Workspace totals may also include Supervisor activity and unattributed historical records.

> Before upgrades, back up the private ledger and archive together. After restoring data, verify current access before reopening the service.

## Prepare an invoice on the private site

Choose, drop or paste an EML or supported MSG file. For an unverified copy, enable PDF creation and **EXPRESS MODE** before import. The invoice comes first, then supporting pages such as photos, then the email. With a single invoice PDF, an attached conversation can follow the invoice and precede the covering email. Additional nested files or unclear grouping require review. An existing task still needs a Supervisor decision.

---

## Hand off work on the private site

All members see active mail, attachments, the ledger and archived PDFs. Separate teams that need restricted access.

1. **Dashboard** shows cumulative mail, PDFs and pages. **Active reviews** counts open tasks. Assigned and held counts can overlap.
2. In **Queue**, choose **Unassigned**, then **Claim**. Find work under **Mine**. Release it to hand it back. If someone else changed the case, refresh and check before retrying.
3. Supervisors can assign, resolve with a reason or reopen. Resolution cannot clear a payroll hold, repair evidence or authorize payment.
4. The visible dashboard, Scanners, queue and audit log check for changes every five seconds when idle. Close dialogs or reconnect and refresh to resume.
5. Keep original mail files. After a restart, reimport the original and choose **Re-analyze** if pages are missing.

## Trace a decision

Supervisors can filter **Audit log** by operator ID, reference, action or result and export CSV. Times are UTC. Protect exports. A download request cannot prove a file was saved.

---

## Download invoices in the external Scanner

1. **Outlook.** Drop the message into Scanner. If no file arrives, save the .eml or .msg and drop or paste the file. Unicode MSG needs plain text or HTML and stored attachments. Use EML for RTF-only mail.
2. **Express merge.** Enable before import. In **Email history**, choose **Download PDF**. Each invoice comes first, followed by its supporting pages or attached conversation, then the email. Extra nested files need review.
3. **Photos.** With one clear invoice PDF, Express puts each photo on its own page in attachment order. A single scanned page can qualify if the message identifies the invoice and photos. Check images against the originals.
4. **Layout.** Use bookmarks and search email text. Some invoice pages render as images.
5. **History.** Retry with the original or use **Express PDF** if shown. For older Express copies, choose **Compact PDF** with the original. Only the download count increases.
6. **Standard review.** Leave Express off. Open **Review** and check pages and fields. Confirm before choosing **Create PDF** if available. Escalate unresolved holds.
7. **Invoice, estimate and attached email.** Open **Review** on the existing row. Select the same original if prompted. Choose **Download review copy** if offered. The copy keeps the review open, even in Express. It does not count as a filing or authorize payment.
8. **Global Express mode.** Turn it on to download single review copies or a ZIP from history. Use **Choose originals** to match older emails. Export up to 50 per batch in Scanner or 20 on desktop and private team. Each marked copy keeps the review open and stays outside filing totals. Never use it for payment.

> **EXPRESS MODE** copies use EXPRESS_MODE_*.pdf filenames and skip OCR, receipt, field and amount checks. They do not approve payment. Payroll holds, payment changes and damaged files can block output. Up to 50 emails, 32 MiB each. Optional local OCR covers eight English or Simplified Chinese scans per email.

## Download a batch for review

With Global Express mode on, search the external Scanner history and choose **Download ZIP**. The browser keeps temporary copies only. After a restart, use **Choose originals** to match exact files. Unmatched files are not imported through this button.

On desktop or in a private team, the switch is also in **History**. Check the ZIP for skipped items. A copy shows what arrived. It cannot certify that receipts are complete, totals agree or a payment is unique. Holds remain in place.

---

## Legacy Office files and protected attachments

Regular processing, Express merge and Global Express mode share the supported Word and Excel readers. Only Global Express requests authorized opening passwords for review copies. The source email stays in review.

| Attachment | Supported evidence and limits |
| --- | --- |
| Word 97-2003 (.doc) | Basic main text and simple tables. Headers, footnotes, drawings or embedded objects can prevent conversion. |
| Excel 97-2003 (.xls) | BIFF8 worksheets with supported cell records and stored formula results. Macros, unsupported objects or missing results can stop conversion. |
| Protected Word or Excel | Supported .doc, .xls, .docx and .xlsx files require the authorized file password and a readable document after opening. Some older protection methods remain unsupported. |
| Protected PDF | Requires permission to print, copy and assemble pages. Obtain a permitted export if these rights are restricted. |

## From import to download

1. **Check authorization.** Confirm the operator may open the file and create an unencrypted review copy. Do not enter mailbox credentials or access keys.
2. **Enable Global Express mode.** Scanner can prepare the copy on import. For pending cases, select the review copy action in history. On desktop and private team sites, the prompt appears during download.
3. **Check each file.** Verify its name and short reference. Enter the authorized opening password or skip the email. A failed attachment excludes the entire email from export. Other eligible messages can proceed. Retain the original and compare page order, figures and supporting documents.

## Data handling

The external Scanner opens attachments in the browser. The desktop app handles them locally. The private team site passes file passwords to the internal host over the approved HTTPS connection. Disable request body logging at the gateway. Passwords stay out of workload reports and audit records.

Remembering a password is optional and specific to the exact attachment in this tab. Reload or turn off Global Express mode to clear it. In Scanner, **Forget attachment passwords** also clears temporary copies.

> Protect the unencrypted PDFs and ZIP files. Exports preserve review tasks, holds and filing totals. They confer no authority to post or pay.
