% Auto Download
%% Management report
%%% Version {VERSION} · December 2026 · General Manager and Accounting Director

## Recommendation

Pilot local mail imports on authorized computers without connecting Microsoft 365. Keep payment approval and posting in the accounting system.

> Measure real accuracy, time saved and operating cost during the pilot.

Operators can import EML and supported MSG files, split invoices and download PDFs. Regular review groups each petty cash, employee reimbursement or cheque request with its receipts and email.

**Express merge** produces unverified copies of ordinary invoices and the three expense requests on local, private team and external sites. Track these separately from checked work. Express skips OCR and financial checks. Payroll holds, detected bank changes and damaged files still block generation.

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

A fresh sample run gives 26 emails, 10 PDFs and 29 pages. Of 11 emails in review, one is on payroll hold. Email and PDF counts cover the ledger. Review counts cover the session.

Separate unverified Express copies from reviewed files. Reconcile liabilities by entity and currency with approved AP records.

---

## Evaluate automatic document conversion

A Scanner can drop an exported email into the existing workspace. Formatting and file conversion run automatically without a Microsoft 365 connection or a separate Office installation. The external pilot processes the message inside the browser. Its Supervisor dashboard continues to receive counts only.

## Run three checks with fictional evidence

1. **HTML correspondence.** Include a quoted reply, a table of amounts and an embedded image. Compare the PDF against the original, especially the row labels and currency. Remote images should stay blocked.
2. **Word invoice.** Use a .docx with a table, a logo and an explicit page break. Check that the invoice precedes the email. A simple header and footer appear once each. Pagination can change.
3. **Excel evidence.** Use a .xlsx with two visible sheets, a credit and a saved total. Compare the sheet order, sign and decimals. Independently calculate the total and compare it with the saved figure.

> Formula results can be stale. Auto Download prints the values saved in the workbook. It never recalculates formulas, runs macros or refreshes linked data.

## Measure the benefit and the exceptions

Record the time from import to a complete, checked PDF. Count incomplete files and corrections separately. Compare with the current manual process on the same set of messages. Keep this acceptance log separately from the Supervisor totals.

Include a workbook with a missing formula result as a negative test. Expect review and obtain a readable replacement. Test supported older formats and protected files separately as described on the last page.

Keep approval and payment controls in place for both regular and Express output.

---

## Choose a pilot

| Operating model | Data location and control |
| --- | --- |
| Public demo | /demo/ replays fictional messages only. |
| Local application | Each computer has its own SQLite ledger and files. Keep one owner per submission. |
| Private team | Use an approved gateway and private host. The dashboard and queue check every five seconds while visible and idle. Staff share records. Supervisors assign reviews, manage holds and export audit events. |
| External pilot | One seat per operator, plus General for the owner. Each sends 12 counts automatically. Mail, names, payroll flags and amounts stay on the workstation. |

**https://zeyongj.github.io/AP-AutoDownload/pilot/** and **/supervisor/**

Distribute each access file privately. Use **Owner.supervisor** to compare workloads, export the latest CSV and revoke individual seats. The dashboard checks every 10 seconds while visible. A separate legacy report preserves prior activity. Keep invoice approval and payroll review in the approved workflow.

## Three controls in regular review

1. **Completeness.** AP matches every form row to its receipt reference. Multiple receipts can share one page. Request missing documents and investigate repeated or extra evidence.
2. **Line accuracy.** AP checks the actual receipt total against the corresponding line in a single currency. On scanned documents, verify each image and enter the two sources independently.
3. **Total accuracy.** AP compares the declared amount with both the sum of form rows and the sum of receipts. A correct grand total does not close a line discrepancy.

## Payroll exceptions

A possible name match suspends automatic filing. An authorized supervisor checks the intended payee and payment route with payroll, records an internal reference and explicitly confirms the review. If the issue remains unresolved, keep the claim on hold.

Restrict access to the list, internal references and downloaded files. See docs/TEAM.md.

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
2. **Compare the same workload.** Time comparable batches, including review, corrections, retries and support. Measure first-time Scanner downloads separately from repeat visits with cached components.
3. **Check quality.** Compare every output with an independently prepared list of expected invoices. Count missing, duplicate, misassigned and incorrectly transcribed items separately. Record the number reviewed alongside each error count.
4. **Estimate value.** Multiply net staff hours saved by the agreed hourly cost. Deduct recurring IT, storage and support costs. Report one-time implementation costs separately. The project's MIT licence does not cover these operating costs.

## Decision after the pilot

Report exceptions, unresolved risks, review effort and measured savings to management. Pause rollout if the team cannot explain missing documents, wrong-entity filings, duplicate invoices or integrity alerts. Retain the existing process until AP and IT have reviewed the evidence together.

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

## Evaluate older and protected attachments

Use fictional email in a separate test workspace. Confirm that the tester may open each attachment and save an unencrypted copy. Compare the external Scanner with the desktop and private team versions.

| Test | Expected result |
| --- | --- |
| Word 97-2003 and Excel 97-2003 | Use a .doc with a simple table and a BIFF8 .xls with two sheets. Check line items, sheet order, currency signs and saved totals against the originals. Record any unsupported content. |
| Protected attachments | Combine a supported PDF and Word or Excel attachment with different opening passwords. Enable Global Express mode. Verify the name and short reference in each prompt. Compare all pages and the email text in the review copy. |
| Incomplete or restricted evidence | Skip one prompt or use an export-restricted PDF. Confirm the entire email is excluded, other eligible messages proceed and the reviewer can follow up. |
| Operational controls | Check that the case remains open and filing totals do not increase on export. Verify the private team's audit entry for the download and confirm no passwords appear in reports. |

## Assess confidentiality

The external Scanner opens the document in the operator's browser. The Supervisor receives counts only. The desktop app handles the file locally. In the private team deployment, the internal host receives the file password. IT should verify HTTPS, disable request body logging and restrict access to temporary storage.

Use only approved document passwords. Remembering a password is optional and limited to that attachment in the current tab. Reload or turn off Global Express mode to clear it. Downloaded files remain on the device.

> Review copies and ZIP downloads are unencrypted. Confirm that operators have an approved storage location and retention policy before using real financial records.

## Interpret the results

Compare complete exports, skipped emails and time spent checking each case separately. A readable copy cannot establish that every receipt was submitted, that the amount is accurate or that payment is authorized. Ask for a complete export when a file has macros, unsupported encryption, rights management or objects that cannot be rendered.
