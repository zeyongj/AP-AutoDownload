% Auto Download
%% User manual
%%% Version {VERSION} · December 2026 · Accounts payable

## Start locally

1. On macOS, open **Start-Auto-Download.command**. On Windows 11, open **Start-Auto-Download.bat**.
2. Leave the terminal open. If needed, paste its private link into your browser.
3. Every load or refresh starts in English regardless of saved or browser settings. Select **中文** to use Chinese until you reload.

> The trial creates PDFs and records. It cannot change or send mail, approve invoices or make payments.

## Import and download without a mailbox connection

1. Check the output folder on **Import email**. See page 3 for Express and the Scanner pilot.
2. Choose, drop or paste up to 50 **.eml** or supported **.msg** files. Each file can be up to 32 MiB. Turn off PDF creation to inspect suggestions first.
3. Preview files in **Review** or **PDF library**. Click **Download PDF**. Protect all copies.

The **test** folder is beside app.py. Use separate **--out** and **--state** paths for training and live data. Changing only the output folder preserves the ledger.

**Private team pilot.** Use the approved internal site. Staff share mail, PDFs and a live review queue. Only supervisors can edit the list, release holds, file manually or export audit events. See the final page for handoffs.

## Try the examples

With a fresh test ledger, enable PDF creation and choose **Run 26 samples**. No sign-in is needed.

| Find this example | What to check |
| --- | --- |
| 000817 | Two suppliers share a number. Check the CAD and EUR files. |
| AM-0058 | One resend links to a prior file. A revised amount needs a decision. |
| PC-101 and ER-102 | Both balance. Only the first should create a PDF. The second triggers a training hold. |

Expect 26 emails, 10 PDFs, 29 pages and 11 emails for review, including one payroll hold. Repeat the run to confirm no extra PDFs appear.

---

## Import a formatted email with Word or Excel files

1. **Save the complete message.** Attachments must be in the exported EML or supported MSG. A sharing link alone cannot supply a document. Keep the original for comparison.
2. **Import as usual.** Choose the file or drop it into the import area. Conversion runs automatically in regular and Express modes. Leave Express off for normal checks.
3. **Preview the result.** For one invoice with a clearly linked quote, look for the invoice first, the quote next and the covering email last. Compare amounts and references with the original.

## What to look for

- **HTML email.** Check the table headings, amounts, lists, quoted replies and embedded images. The reader uses supported styles and local content IDs. Remote images stay blocked.
- **Word (.docx).** Check paragraph order, lists, table rows, page breaks and embedded PNG or JPEG images. A simple header and footer appear once each. Page numbers and line breaks can differ from Word.
- **Excel (.xlsx).** Match the visible sheets in order. Check merged cells, dates, decimals, percentages, currency and negative amounts. Check that any supported logo belongs to the right sheet.

> Excel totals reflect the last saved formula results. Those results can be out of date. Compare line items and recalculate the total independently before relying on the figure.

## If conversion stops

Keep the email on hold. Ask for a readable PDF or a supported document with all values saved. Check the replacement against the original before proceeding. Changing a filename extension cannot convert a file.

Use Global Express mode for supported protected files. Macros, missing formula values and unsupported objects can block export. See the last page for older file formats and password steps.

---

## Choose regular review or Express

For normal checks, leave Express off. To try Express locally or on the private site, enable PDF creation and **EXPRESS MODE** on **Import email** before importing. Mailbox reads and samples always use regular checks.

| What to check | Express behaviour |
| --- | --- |
| Invoices | One copy per clear invoice group. Put the invoice first, supporting pages next and email last. |
| Eligible requests | Petty Cash, Employee Reimbursement and Cheque Request need a readable PDF or a supported Word or Excel file. |
| Request page order | All supported documents and images appear in attachment order, followed by the email. Check the order yourself. The form may appear after a receipt. |
| Safety holds | A payroll match, a detected bank change or a damaged attachment can block generation. Only readable text can be screened. Check images yourself. |

Select **Download PDF** to inspect the copy. Express skips OCR and all three financial checks. On the local or team site, use **Re-analyze** for normal review.

> An Express PDF provides no assurance that receipts are complete or amounts are correct. Never use it as payment approval.

## Operate the external pilot

1. In Chrome or Edge, open **https://zeyongj.github.io/AP-AutoDownload/pilot/** with your assigned **.scanner** file. Stick to one regular profile. The first import loads the PDF tools. Keep your originals.
2. Managed seats need an internet connection. They automatically share 12 counts. Mail, documents, names and amounts stay local. Lock before leaving. Clearing site data can erase your archive.
3. At **https://zeyongj.github.io/AP-AutoDownload/supervisor/** choose **Owner.supervisor** to compare activity and manage access. Use **General.scanner** in Scanner for your own imports. See Assign online seats.

---

## Review an invoice email

1. In **Review**, filter by **Needs review** or search by subject, sender or invoice number. Select an email and expand its body and attachment list.
2. Open each source page. Compare the buyer, supplier, invoice number including leading zeros, invoice date, currency, tax and total with the original. Check that all pages are present.
3. Read the warnings. Leave the email on hold if a page is missing, the currency is unclear or an attachment could belong to more than one invoice. Check scanned text against the image.

> For a request to change bank details, stop and verify through a trusted contact already on file. Do this even if there is no warning. Keep payment approval separate from PDF creation.

## Generate one PDF

Choose **Check and generate** for a candidate, or **Specify one invoice by hand** when no candidate was found. Enter the details for one invoice only. Use YYYY-MM-DD for dates, a three-letter currency code and an amount without a thousands separator.

| Situation | What to enter |
| --- | --- |
| Several invoices | Use the page numbers shown across the email. For NM-1048, enter 1,2 as invoice pages and 4,5 as support. For NM-1049, use 3 and 4. |
| Shared quote | Include it with each invoice only if the link to both is explicit. Ask a supervisor about unclear links. |
| Invoice in the body | Clear the invoice page field. Expand the body option and paste the continuous invoice block from the original text. |
| Same number, new total | Compare the supplier, buyer and evidence with the previous file. Ask the AP lead to resolve the revision before proceeding. |

Check the page order, tick the confirmation box and click **Generate**. Repeat for each invoice. If unsure, select **Hold this email**. **Re-analyze** repeats analysis without automatically creating a PDF.

## Check the finished file

Open **PDF library**, search by file name or invoice number, then select a PDF and page through it. The invoice goes first, followed by its supporting documents and the email text. Compare the result with the originals, especially when one email contains multiple invoices.

Invoice file names include the date, property or buyer, supplier, invoice number, currency, amount, short code and revision. For a missing or changed file, check **History** and ask IT to reconcile it with the archive. Do not replace the file by hand.

---

## Regular review of a request and its receipts

Use this workflow for **Petty Cash**, **Employee Reimbursement** and **Cheque Request**. Keep each request together. Inspect the form, the receipts and the full email in that order.

| Check | What to confirm |
| --- | --- |
| All receipts included | Match each form line to a distinct receipt reference. A page can hold multiple receipts. Investigate missing, extra, repeated or unreadable evidence. |
| Amounts match | Compare each line with its own receipt total in the same currency. Two differences can cancel out in the overall sum. |
| Reimbursement total | Add the lines and the receipts separately. Compare both sums with the amount requested. Keep an unclear or unsupported amount on hold. |

For a scan, inspect the source pages. Enter the form rows and the actual receipt amounts independently. Include the receipt references and source pages. Check each row against the image before confirming. Never invent a missing receipt, copy the claimed amount to make a line balance or assume that an email asking for approval grants it.

## Maintain the review list

1. **Review list** starts empty. Paste one person per line in **Last, First** order. Include middle names if available. Removing a name leaves existing holds in place.
2. If **Check with payroll administrator** appears, pause the request. Confirm the person's identity and payment route with payroll, even if all three checks pass.
3. If payroll clears the case, enter an internal reference and explicitly confirm the check. Avoid salary data or personal details in the reference. Leave unresolved cases on hold.

## Practice with the six requests

| Sample | Expected outcome |
| --- | --- |
| 21 / PC-101 | Two receipts total CAD 23.10. Check the finished package. |
| 22 / ER-102 | CAD 54.60 balances. A fictional name triggers the payroll hold. |
| 23 / CQ-103 | Two receipts total CAD 59.85. Check the finished package. |
| 24 / PC-104 | Only one receipt is present. Request the missing CAD 25.20 receipt. |
| 25 / ER-105 | CAD 26.25 and 42.00 are swapped. The total still equals CAD 68.25. |
| 26 / CQ-106 | Receipts add to CAD 42.00. The form requests CAD 43.00. |

---

## Optional Microsoft 365 connection

Skip this section for local files or samples. For an authorized mailbox pilot, ask IT for the directory (tenant) ID and application (client) ID. Never enter a mailbox password, sign-in code or client secret in Auto Download.

1. Check the PDF and text recognition settings on **Import email**. They also apply to mailbox reads.
2. Open **Microsoft 365**. Enter the two IDs. Leave the shared mailbox field blank for your own inbox. Enter a shared address only if IT has approved access.
3. Confirm the scope and consent, then choose **Sign in to Microsoft and read this batch**. Complete sign-in on Microsoft's page and return to Auto Download.
4. Check the result and **Review**. The app saves the two IDs and mailbox setting locally. It uses the inbox and its subfolders, regardless of read status.

## Check each batch

The first read takes up to the latest 50 emails. Later reads collect new arrivals, up to 1,000 new items per batch. An overlap and periodic seven-day look-back help catch late moves. Older or out-of-scope mail can still be missed. Compare with Outlook during the trial.

| Result | Action |
| --- | --- |
| Imported | Compare listed emails with recorded outcomes. Check the PDFs and any warnings separately. |
| Skipped or failed | Identify the item in Outlook. Investigate size, permissions or download errors and arrange manual handling. |
| Interrupted or capped | Wait for the current read to stop. Read again, then check any remaining gaps. Keep an exception list. |

## Timed reads

With IT approval, choose an interval of 5, 10, 15, 30 or 60 minutes. Confirm consent and start timed reads. The first read starts immediately. Sign-in lasts up to 12 hours while the app is open. Use **Read now** for an extra read or **Stop timed reads** to end the schedule. Sign in again if requested.

## Finish and resume

**History** shows recent local activity. Record unresolved items before exiting. Click **Exit** and confirm. Closing just the tab can leave the program running. On normal exit, the app removes temporary mail copies and retains PDFs, settings and the local ledger.

The email queue belongs to the current session. The payroll review list stays in the local ledger. To see original pages again, import the same file and choose **Re-analyze** if needed. Keep original emails under your organization's retention policy. Send installation or access problems to IT without sharing the session link or financial documents.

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

## Open a protected attachment for review

Check that you have permission to open the document and save an unencrypted copy. A file password lets you read the attachment. It does not establish payment approval or resolve the review.

1. **Turn on Global Express mode.** A protected attachment keeps the original email in review. Ordinary Express merge cannot authorize an export.
2. **Select the email.** In the external Scanner, import it or choose **Create review PDF** in **Email history**. For an older record, provide the same original if prompted. On desktop or the private site, choose **Download review copy** or **Download ZIP**.
3. **Check the filename and short reference.** Two attachments can have the same name. Enter only the authorized opening password for the indicated file. Choose **Open attachment**. Repeat for each different protected attachment.
4. **Skip if unsure.** Choose **Skip email** if you lack permission or the password. A failed or skipped attachment excludes that entire email. Other eligible emails can still be exported. Verify the password with the sender through an approved channel before retrying.
5. **Check the result.** In Scanner, choose **Download copy** when ready. Compare the invoice, supporting pages and covering email with the originals. Check the list of skipped items for batch downloads.

> The downloaded PDF and ZIP are unencrypted. Save them only in an approved location. Never enter a mailbox password, sign-in code or access key in an attachment prompt.

## Where the password goes

- **External Scanner.** The browser opens files locally. Confirming a protected Office file may download a tool from this site. No password or mail goes with that request. The Supervisor receives counts only. Use **Forget attachment passwords** to clear remembered passwords and temporary copies.
- **Desktop and private team.** The local app handles desktop files. On the private site, the internal server receives the password to open the file. Use only your organization's approved HTTPS site.
- **Remembering is optional.** It applies to the same attachment in this tab. Reload or turn off Global Express mode to clear remembered passwords. This will not erase downloads.

## Check older Word and Excel files

Word 97-2003 (.doc) supports simple body text and tables. Excel 97-2003 (.xls, BIFF8) supports basic sheets and saved formula values. Compare rows, dates, signs and totals. For missing content, macros, restricted PDFs, rights-managed files or unsupported protection, request a complete readable export.
