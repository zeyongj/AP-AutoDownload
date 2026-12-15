% Auto Download
%% User manual
%%% Version {VERSION} · December 2026 · Accounts payable

## Start locally

1. Open the installed program folder. Double-click the **.command** launcher on macOS or the **.bat** launcher on Windows. Leave the terminal window open.
2. Your browser opens **Dashboard**. If it does not, paste the full link from the terminal into your browser. Keep the link private. It contains a temporary access key.
3. Use **中文** or **EN** to change languages. Open **Import email** and check the output folder before you import anything.

> This trial can create PDFs and local records. It cannot send or forward mail, mark it as read, move it, delete it, approve an invoice or make a payment.

## Run the fictional mailbox

On **Import email**, enable PDF creation and select **Run samples**. No Microsoft sign-in is required. With a fresh ledger and empty output folder, check the following before making manual changes.

| Screen | Expected result |
| --- | --- |
| Dashboard | 20 distinct emails, 8 generated PDFs and 21 pages across those PDFs. |
| Review | 7 emails need attention. One email can contain several invoices. |
| PDF library | Search for 000817. Two suppliers use that number, one in CAD and one in EUR. |
| Review | Search for AM-0058. The resend links to the original. The revised amount needs a decision. |

Run the samples again. The same ledger should still show 8 PDFs. If you already imported samples or other emails, your totals may differ.

## Import local files

Drag up to 50 **.eml** files onto **Import email** or use the file picker. Each file can be up to 32 MiB. Turn off PDF creation to inspect the emails first. Local imports do not contact Microsoft.

The default output is **test** beside app.py, for example AP-AutoDownload/test. Use **Open folder** to confirm the location. For a separate trial, IT can specify both **--out** and **--state** at startup. Changing only the output folder keeps the same duplicate history.

---

## Review an email

1. In **Review**, filter by **Needs review** or search by subject, sender or invoice number. Select an email and expand its body and attachment list.
2. Open each source page. Compare the buyer, supplier, invoice number including leading zeros, invoice date, currency, tax and total with the original. Check that all pages are present.
3. Read the warnings. Leave the email on hold if a page is missing, the currency is unclear or an attachment could belong to more than one invoice. Check scanned text against the image.

> For a request to change bank details, stop and verify through a trusted contact already on file. Do this even if there is no warning. Keep payment approval separate from PDF creation.

## Generate one PDF

Choose **Check and generate** for a candidate, or **Specify one invoice by hand** when no candidate was found. Enter the details for one invoice only. Use YYYY-MM-DD for dates, a three-letter currency code and an amount without a thousands separator.

| Situation | What to enter |
| --- | --- |
| Several invoices | Use the page numbers shown across the email. For NM-1048, enter 1,2 as invoice pages and 4,5 as support. For NM-1049, use 3 and 4. |
| Shared quote | Include it with each invoice only if the link to both is explicit. Leave uncertain links for the reviewer. |
| Invoice in the body | Clear the invoice page field. Expand the body option and paste the continuous invoice block from the original text. |
| Same number, new total | Compare the supplier, buyer and evidence with the previous file. Ask the AP lead to resolve the revision before proceeding. |

Check the page order, tick the confirmation box and click **Generate**. Repeat for each invoice. If unsure, select **Hold this email**. **Re-analyze** repeats analysis without automatically creating a PDF.

## Check the finished file

Open **PDF library**, search by file name or invoice number, then select a PDF and page through it. The invoice goes first, followed by its supporting documents and the email text. Compare the result with the originals, especially when one email contains multiple invoices.

File names include the date, property or buyer, supplier, invoice number, currency, amount, short code and revision. If preview is blocked because a file is missing or changed, check **History** and ask IT to reconcile it with the original archive. Do not replace the file by hand.

---

## Optional Microsoft 365 connection

Skip this section for local files or samples. For an authorized mailbox pilot, ask IT for the directory (tenant) ID and application (client) ID. Never enter a password, sign-in code or client secret in Auto Download.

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

The review list belongs to the current session. To see original pages again, import the same .eml and choose **Re-analyze** if needed. Keep original emails under your organization's retention policy. Send installation or access problems to IT without sharing the session link or financial documents.
