% Auto Download
%% How the trial works
%%% Version {VERSION} · December 2026 · For accounts payable, managers and IT

Auto Download turns invoice emails into local PDFs on macOS or Windows. Start with fictional samples or .eml files. Microsoft 365 access is optional.

> The trial never initiates a payment, posts to an accounting system or sends mail. An operator still needs to compare each file with the source and apply the organization's approval controls.

## From email to PDF

1. **Register the source.** The app identifies exact repeats by email digest. Forwarded mail can contain an old invoice.
2. **Read the evidence.** Local rules classify messages and pages. Statements, inquiries, credit notes, notices, flyers or voicemail can accompany an invoice. Check scanned text by hand.
3. **Split and match.** Include shared quotes and work orders only with invoices they explicitly cover. Check missing pages, uncertain currency, unclear matches and bank changes.
4. **Compare prior filings.** The app compares buyer, supplier, number and evidence. Resends can link to existing files. Check changes, spelling variations and incomplete identifiers manually.
5. **Create a local copy.** Eligible PDFs can be created automatically. Each starts with the invoice and related support and ends with the email text. The original stays unchanged.

## Reading the dashboard

| Measure | Scope and interpretation |
| --- | --- |
| Emails | Distinct original email contents registered in this local ledger, including samples. A new delivery can carry an old invoice. |
| PDFs and pages | Completed files and the sum of their pages, including support and email text. A file later held for verification remains a historical output. |
| Needs review | Emails requiring attention in the current session. Track unresolved work before exiting. |
| Email distribution | One email can have several labels. The sum of label counts can exceed the email total. |

**Example.** A clean sample run registers 20 emails. Six emails yield eight PDFs totaling 21 pages. One resend links to a prior file. Seven emails need review and six have only a classification. These are expected test outcomes, not estimates of live workload or accuracy.

---

## Local storage and verification

- **Output.** The default folder is test beside app.py. The **--out** option selects another folder. Upgrading does not move older files. Leave them at their recorded locations.
- **Records.** The **--state** option selects the ledger directory, normally .state. Back up history.sqlite3 alongside the archive to retain processing records, file locations, digests and connection settings.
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
