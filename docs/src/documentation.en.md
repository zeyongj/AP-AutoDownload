% Auto Download
%% How the trial works
%%% Version {VERSION} · December 2026 · For accounts payable, managers and IT

Auto Download creates local PDF packages for invoices and expense requests. On macOS or Windows, open the local app and drop exported .eml files into the browser. Connecting a mailbox is optional.

> The trial never initiates a payment, posts to an accounting system or sends mail. An operator still needs to compare each file with the source and apply the organization's approval controls.

## From email to PDF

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

## Reconcile expense requests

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

- **Local app.** Each workstation runs its own process and SQLite ledger. The dashboard, duplicate history and review list belong to that ledger. Use **Download PDF** to save a copy of a verified output.
- **Public demo.** Only fictional messages are visible. File imports, PDF downloads and list management are disabled.
- **Private team pilot.** The optional service needs a separate deployment behind an approved HTTPS identity gateway. Users upload .eml files to one private host. Everyone in a workspace can view active mail, attachments, history and finished PDFs. Only reviewers can edit the list, release holds and generate PDFs manually. See docs/TEAM.md.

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
