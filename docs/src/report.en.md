% Auto Download
%% Management report
%%% Version {VERSION} · December 2026 · General Manager and Accounting Director

## Recommendation

Pilot local .eml imports on authorized computers without connecting Microsoft 365. Keep payment approval and posting in the accounting system.

> Measure real accuracy, time saved and operating cost during the pilot.

## What the trial covers

Operators can drag emails into the local browser, review and download PDFs. Invoices are split individually. Petty cash, employee reimbursements and cheque requests keep the form, receipts and email together.

## What the sample cases demonstrate

| Case | Expected result and business significance |
| --- | --- |
| Invoice 000817 | Two suppliers use the same number. Each gets a separate file. |
| Invoice AM-0058 | A resend links to the original. A revised amount needs review. |
| 21 and 23 | Two balanced requests each produce one package. |
| 22 | A fictional name triggers a hold even though all amounts reconcile. |
| 24 | One receipt is missing. Follow up before considering the request complete. |
| 25 | Two amounts are reversed. The CAD 68.25 total is correct, but the individual lines are wrong. |
| 26 | The requested total exceeds the receipts by CAD 1.00. |

## How to read the dashboard

A fresh run gives 26 emails, 10 PDFs and 29 pages. Of 11 emails in review, one is on payroll hold. Email and PDF totals cover the ledger. Review counts cover the current session. Tags can overlap.

A PDF count cannot establish liabilities or confirm payment. Reconcile by legal entity and currency against approved AP records. Keep credit notes and statements separate from new invoices.

---

## Local pilot and shared service

Staff can start with a local browser workflow while mailbox registration is pending. Management should define who may process the records and where the data may be stored. Use fictional messages until those arrangements are in place.

| Operating model | Data location and control |
| --- | --- |
| Public demonstration | Only fictional messages are visible. Imports, downloads and list management are disabled. |
| Local file import | The local application keeps PDFs, its review list and SQLite history on one computer. A browser download creates a separate copy to protect. |
| Private team pilot | The release includes an optional service requiring separate deployment behind an approved identity gateway. It shares one ledger, dashboard and PDF archive without mailbox access. |

> Both **scanner** and **supervisor** roles can view active mail, attachments, history and PDFs. Limit access to staff who may share these records. Only a **supervisor** can edit the list, release holds or file manually. See docs/TEAM.md.

Separate local installations cannot check each other's ledger. Assign one owner per submission and reconcile with the AP register. Avoid sharing live SQLite files across computers.

## Three controls for each reimbursement

1. **Completeness.** AP matches every form row to its receipt reference. Multiple receipts can share one page. Request missing documents and investigate repeated or extra evidence.
2. **Line accuracy.** AP checks the actual receipt total against the corresponding line in a single currency. On scanned documents, verify each image and enter the two sources independently.
3. **Total accuracy.** AP compares the declared amount with both the sum of form rows and the sum of receipts. A correct grand total does not close a line discrepancy.

## Payroll exceptions

A possible name match suspends automatic filing. An authorized supervisor checks the intended payee and payment route with payroll, records an internal reference and explicitly confirms the review. If the issue remains unresolved, keep the claim on hold.

Assign responsibility for maintaining the list. Limit access to the names, internal references and downloaded files. The accounting system remains the source of payment decisions.

---

## Controls for the pilot

| Risk | Owner and action |
| --- | --- |
| Missed email | AP compares a defined Outlook population with listed, imported, skipped, failed and interrupted items. Investigate deferred items and older mail separately. |
| Wrong invoice or support | The supervisor checks the buyer, supplier, number, invoice date, currency, tax, total and page sequence against the original. Resolve uncertain shared attachments before filing. |
| Resends and revisions | AP checks existing accounting records as well as the local ledger. Preserve the original when the same invoice number carries new evidence. |
| Bank change request | A second authorized person verifies the request through an established contact independent of the email, even when the software shows no warning. |
| Missing or altered file | IT investigates blocked previews and verifies the archive against protected backups. Keep the ledger and outputs together in recovery planning. |
| Confidentiality | IT restricts folder access, confirms disk encryption, checks synchronization and sets retention. Keep samples separate from financial records. |
| Outstanding work | AP records unresolved items with an owner and due date before exit. The email queue is session-specific. |

## Measure the business case

1. **Choose a representative period.** Include a month-end or month-start peak. Define the in-scope mailbox folders and arrival dates before starting. The initial Graph read covers up to the latest 50 emails, so reconcile earlier items separately.
2. **Compare the same workload.** Time the current process and the pilot on comparable batches. Include review, corrections, retries and support. Separate setup time from recurring work.
3. **Check quality.** Compare every output with an independently prepared list of expected invoices. Count missing, duplicate, misassigned and incorrectly transcribed items separately. Record the number reviewed alongside each error count.
4. **Estimate value.** Multiply net staff hours saved by the agreed hourly cost. Deduct recurring IT, storage and support costs. Report one-time implementation costs separately. The project's MIT licence does not cover these operating costs.

## Decision after the pilot

Report exceptions, unresolved risks, review effort and measured savings to management. Pause rollout if the team cannot explain missing documents, wrong-entity filings, duplicate invoices or integrity alerts. Retain the existing process until AP and IT have reviewed the evidence together.
