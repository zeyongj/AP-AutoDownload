<a id="readme-top"></a>

<!-- LANGUAGE SWITCH -->
<div align="center">

[![English][lang-en-on]](README.md) [![中文][lang-zh-off]](README.zh-CN.md)

</div>

<!-- PROJECT SHIELDS -->
<div align="center">

[![License: MIT][license-shield]][license-url]
[![Python 3.12][python-shield]][python-url]
[![Version 0.19.1][version-shield]][version-url]
[![Tests][tests-shield]][tests-url]
[![Platform][platform-shield]](#en-getting-started)
[![UI: 中文 | English][ui-shield]](#en-language)
[![Read-only][readonly-shield]](#en-about)

</div>

<!-- PROJECT HEADER -->
<br />
<div align="center">
  <h1 align="center">Auto Download</h1>

  <p align="center">
    Review accounts payable emails, split invoices, reconcile receipts and create PDFs with read-only access to your mail.
    <br />
    <br />
    <a href="https://zeyongj.github.io/AP-AutoDownload/demo/"><strong>View the demo »</strong></a>
    <br />
    <br />
    <a href="https://github.com/zeyongj/AP-AutoDownload/issues/new?labels=bug">Report Bug</a>
    &middot;
    <a href="https://github.com/zeyongj/AP-AutoDownload/issues/new?labels=enhancement">Request Feature</a>
  </p>
</div>

---

**[Private team guide](docs/TEAM.md) · [External Scanner](https://zeyongj.github.io/AP-AutoDownload/pilot/) · [External Supervisor dashboard](https://zeyongj.github.io/AP-AutoDownload/supervisor/) · [Pilot guide](pilot/README.md)**

**[Download v0.19.1](https://github.com/zeyongj/AP-AutoDownload/releases/download/v0.19.1/Auto-Download-v0.19.1.zip)** · [Engineering and accounting review](docs/REVIEW-v0.6.md#english-review) · [User manual](docs/AP-AutoDownload_User-Manual_EN.pdf)

![Auto Download dashboard with synthetic data](docs/dashboard.png)

**First run** — Launch the local app and select **Run 26 samples** on the dashboard. With an empty ledger, expect 26 emails, 10 PDFs, 29 pages and 11 emails for review, including one payroll hold. Open a finished PDF to preview or download it.

<details>
  <summary>Table of Contents</summary>
  <ol>
    <li>
      <a href="#en-about">About The Project</a>
      <ul>
        <li><a href="#en-built-with">Built With</a></li>
      </ul>
    </li>
    <li>
      <a href="#en-getting-started">Getting Started</a>
      <ul>
        <li><a href="#en-prerequisites">Prerequisites</a></li>
        <li><a href="#en-installation">Installation</a></li>
      </ul>
    </li>
    <li><a href="#en-external">Scanner and Supervisor dashboard</a></li>
    <li><a href="#en-demo">Demo</a></li>
    <li><a href="#en-docs">Documents (PDF)</a></li>
    <li>
      <a href="#en-usage">Usage</a>
      <ul>
        <li><a href="#en-conversion">HTML, Word and Excel</a></li>
        <li><a href="#en-claims">Request and receipt checks</a>
        <li><a href="#en-payroll">Payroll review list</a>
        <li><a href="#en-team">Browser access without Microsoft 365</a>
        <li><a href="#en-language">Interface language</a></li>
        <li><a href="#en-data">Local data and output</a></li>
        <li><a href="#en-m365">Microsoft 365 (later)</a></li>
        <li><a href="#en-options">Advanced options</a></li>
      </ul>
    </li>
    <li><a href="#en-tests">Running the tests</a></li>
    <li><a href="#en-size">Code size</a></li>
    <li><a href="#en-samples">Expected results for the 26 samples</a></li>
    <li><a href="#en-files">Project files</a></li>
    <li><a href="#en-roadmap">Roadmap and limits</a></li>
    <li><a href="#en-license">License</a></li>
    <li><a href="#en-contact">Contact</a></li>
    <li><a href="#en-ack">Acknowledgments</a></li>
  </ol>
</details>

---

<a id="en-about"></a>
## About The Project

Auto Download classifies accounts payable emails, splits invoices and checks requests against receipts in a browser. The default app runs on `127.0.0.1` and can process local files without connecting a mailbox. An optional [private team mode](#en-team) supports a shared workspace.

| Email content | What the program does |
| --- | --- |
| Invoice | One PDF per invoice, starting with the invoice pages |
| Invoice + quote + service order | Links the supporting documents only when the email or documents name the invoice clearly |
| Several invoices in one email | One PDF per invoice, each with the full email body at the end |
| Petty Cash, Employee Reimbursement, Cheque Request | Checks receipt coverage, individual amounts, totals and payroll holds |
| Statement / payment inquiry | Shown as a classification only. This version never forwards anything |
| Damaged, encrypted or unclear attachments | Held for review; nothing is generated until a person decides |
| Same email or invoice again | Recognized from the local ledger; no duplicate PDF |
| Change of bank details wording | Flagged for verification through an independent channel |
| Flyers, notices, voice messages | Classified and logged |

> [!IMPORTANT]
> This version does **not** post, pay, send mail, forward, move, delete or mark emails as read.

<p align="right">(<a href="#readme-top">back to top</a>)</p>

<a id="en-built-with"></a>
### Built With

* [![Python][python-badge]][python-url]
* [![SQLite][sqlite-badge]][sqlite-url]
* [![pypdf][pypdf-badge]][pypdf-url] [![pypdfium2][pypdfium2-badge]][pypdfium2-url] [![ReportLab][reportlab-badge]][reportlab-url] [![Pillow][pillow-badge]][pillow-url]
* [![Microsoft Graph][graph-badge]][graph-url] (read-only, delegated `Mail.Read.Shared` or `Mail.Read`)
* [![Apple Vision][vision-badge]][vision-url] (OCR on macOS) · Tesseract (optional OCR on Windows)

<p align="right">(<a href="#readme-top">back to top</a>)</p>

---

<a id="en-getting-started"></a>
## Getting Started

To use the browser pilot, skip the desktop installation and go to [Scanner and Supervisor dashboard](#en-external).

<a id="en-prerequisites"></a>
### Prerequisites

* **Python 3.12** with all packages in `requirements.txt`, including cryptography, msoffcrypto-tool and olefile. Reinstall the dependencies when upgrading.
* **macOS** (tested) or **Windows 11** (not yet tested on a real machine).
* Optional OCR: Apple's developer tools on a Mac (the launcher compiles the Vision helper), or a `tesseract` command on Windows.
* A local disk that supports hard links, such as APFS or NTFS.

<a id="en-installation"></a>
### Installation

1. Get the code: clone the repository, or download and unzip the whole package on your computer.
   ```sh
   git clone https://github.com/zeyongj/AP-AutoDownload.git
   cd AP-AutoDownload
   ```
2. Create a virtual environment named `.venv` inside the program folder and install the packages. The launchers look there first.
   ```sh
   python3.12 -m venv .venv
   .venv/bin/python -m pip install -r requirements.txt
   ```
   On Windows PowerShell:
   ```powershell
   py -3.12 -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   ```
3. On company devices, IT should prepare the environment from an approved offline package folder with `--no-index --find-links <folder>`. The program itself never installs packages from the internet.

<p align="right">(<a href="#readme-top">back to top</a>)</p>

---

<a id="en-external"></a>
### Scanner and Supervisor dashboard

Assign one private file per scanner and keep **General** for your own imports. Use a dedicated, regular Chrome or Edge profile for each seat. No desktop installation or Microsoft 365 sign-in is required. Managed files work only on the hosted site with online access checks.

| Access file | Open | What you can do |
| --- | --- | --- |
| `Scanner-1.scanner`, `Scanner-2.scanner`, `Scanner-3.scanner` | [Scanner](https://zeyongj.github.io/AP-AutoDownload/pilot/) | Give each operator one file. Each works locally with a separate archive and reports their own totals. |
| `General.scanner` | [Scanner](https://zeyongj.github.io/AP-AutoDownload/pilot/) | Import and download under General. Keep this file for yourself. |
| `Owner.supervisor` | [Supervisor](https://zeyongj.github.io/AP-AutoDownload/supervisor/) | Compare workloads, add a Scanner, export CSV and manage access. The dashboard cannot open mail, download the operators' PDFs or release holds. |

**Add an external Scanner.** Open Supervisor with `Owner.supervisor`, select **Add scanner**, then **Choose General.scanner**. Select your enabled General file and **Create & download**. Confirm that the new `.scanner` file was saved before dismissing the download notice. If needed, select **Save**. Give only this new file and the Scanner link to the designated operator. General occupies slot 4, so the first new file is `Scanner-5.scanner`. The pilot has 100 slots including General. Revocation preserves the slot. [Setup and recovery](pilot/README.md#add-scanner)

**Revoke one seat.** In **Work by scanner**, find the assigned seat and choose **Revoke** then **Revoke access**. The service immediately refuses that seat's unlock and reporting requests. The standard Scanner checks access every 30 seconds and before imports and downloads. If verification fails, reconnect to continue. The other seats keep working. **Restore** followed by **Restore access** permits the same file again. For a lost or copied file, keep it revoked and have IT replace the credential. Revocation preserves counts and cannot erase files already copied or downloaded.

**Keep earlier work separate.** The original `.scanner` still opens its own archive in its original browser profile. Its **Share totals** switch remains optional. The original `.supervisor` only reads that legacy report. Keep both files private. The Owner dashboard lists prior totals separately and cannot revoke legacy offline copies. [Legacy dashboard example](docs/supervisor.png)

**While Scanner loads.** Choose the original `.scanner` file as soon as the page opens. You can search history, download archived PDFs and export a CSV while the processing engine downloads. The first email import loads the PDF tools before reading the message. The browser verifies encrypted components and caches them for reuse when storage is available. Keep your site data to preserve the local archive.

**Protected Office files.** The startup engine no longer includes the Office password tools. Scanner loads them the first time you choose **Open attachment** for a password-protected Word or Excel file. PDF passwords, ordinary Office documents and OCR do not trigger this download. If it fails, reconnect and [retry from Email history](pilot/README.md#protected). Keep your existing access files.

**Import from Outlook.** Drag a message onto the unlocked Scanner. The browser must supply the email itself. If you get a link or no file, save the email first. Then drag or paste the saved file or click **Choose emails**. Scanner accepts `.eml` and supported Unicode `.msg` files, up to 50 at a time and 32 MiB each. MSG needs a plain text or HTML body and attachments stored in the message. For RTF-only messages, export an EML with readable text. [Outlook details](pilot/README.md#outlook)

**Global Express mode** lets you download a marked review copy without opening each case. Enable it once in the Scanner, then use **Email history → Download ZIP** or the button beside a single email. Select **Choose originals** after a reload. The browser matches the exact original files locally. The local and private team apps also offer the switch in **History**. These copies keep reviews open and do not affect archive or workload totals. [How to export earlier cases](pilot/README.md#global-express-mode)

**Download an invoice without review.** In Scanner, turn on **Express merge** before dropping your emails. In **Email history**, choose **Download PDF**. No **Review** step or confirmation box is required. Each identifiable invoice gets its own unverified PDF, with the invoice first, its linked supporting pages next and the email last.

**Invoice with photos.** Leave the photo attachments in the email. Express puts a single eligible invoice PDF first, the photos next in attachment order, one per page, and the email last. A one-page scan can qualify when the message clearly identifies the attached invoice and photos. [See photo requirements](pilot/README.md#photos).

**Invoice with an attached email.** Drop the original covering email once, with its invoice PDF and the attached email still inside. Express places the invoice first, the attached conversation next and the covering email last. [See supported formats and limits](pilot/README.md#thread).

**Invoice, estimate and attached email.** In **Email history**, choose **Review** on the existing row, even if an older version marked the format unsupported. If prompted, select the exact original email. Choose **Download review copy** when available. The [review copy](pilot/README.md#review-copy) keeps the case open even in Express. Check any invoice number mismatch and look for a separate submission before filing. Exclude the estimate from the amount due.

**Compact PDFs.** New Scanner PDFs include bookmarks and searchable email text. Scanner hides redundant tracking links, preserves text on eligible static invoice pages and renders other pages as images. Page counts vary with the contents. For an eligible older Express copy, choose **Compact PDF** and select the exact original. Only the download count increases. The archived PDF and its recorded page count stay unchanged.

**Already in review?** Keep the same browser profile, site data and `.scanner` file. Turn on Express and drop the exact original again, even if you tried Express in an earlier version. You can also choose **Express PDF** on an eligible row and supply the original if prompted. A successful retry updates the existing invoice entry and removes it from the review count. If the PDF already exists, download it from history.

**Standard review.** Leave Express off. Under **Email history**, click **Review** on the email. If prompted, choose or drop just the original email file. Scanner checks that its contents match the saved record. Compare the email and original pages. For a single readable invoice missing only metadata, verify its reference and positive total, check the parties, date, amount and currency, tick the confirmation box, then click **Create PDF** and **Download PDF**. This saves a filing copy. It grants no amount or payment approval.

Standard review cannot release scans, conflicting or unclear pages, revisions, claim exceptions, payroll holds or payment warnings. Follow the [Scanner review guide](pilot/README.md#review) for next steps.

**On-device OCR.** For scanned PDFs and images, turn off Express and enable **On-device OCR** before choosing the email. The optional component recognizes English and Simplified Chinese on up to eight weak-text pages per email. Open **OCR text** to compare a local excerpt against the evidence. Scans stay in review even when the confidence score is high. [Try a fictional scan](pilot/README.md#ocr).

**Automatic totals.** Each managed seat sends 12 counts covering emails, outcomes, earlier reviews still open, duplicate skips, PDFs, pages, Express copies and download requests. Email headers, bodies, attachments, PDFs, names, invoice numbers, amounts, payroll flags and category counts stay local. The service receives connection and authorization metadata and records the last change time. Use the fictional demo for practice.

**Read the dashboard.** The visible Supervisor page checks every ten seconds. Select a seat name to inspect all 12 counts. The team total includes General and retained work from revoked seats. Legacy figures stay separate. Use the latest cumulative CSV only. A sync time cannot confirm operator attendance. Two seats processing the same original count it twice, so assign each submission once.

**Keep a stable profile.** An access file identifies a seat. Anyone with a copy can use that role. Deliver files privately and keep a separate assignment record. A second profile cannot recover the first profile's archive and may cause a reporting conflict. Clearing site data can erase local history and PDFs while leaving server totals in place. See the [pilot and IT guide](pilot/README.md) before a move or replacement.

**Express limits.** Express skips OCR, field completion, receipt matching and amount checks. New copies display **EXPRESS MODE** and use `EXPRESS_MODE_*.pdf` filenames. They count toward PDF totals and remain unverified. Damaged or missing pages, unclear grouping, conflicting revisions, payroll holds and detected bank changes still block output. Names and payment instructions in images may go undetected. A copy grants no payment approval.

**Expense requests.** The local app, private team site and Scanner all support Express for Petty Cash, Employee Reimbursement and Cheque Request. Include a readable PDF or a supported DOCX or XLSX file. Request attachments stay in their original order, followed by the email. Earlier claim reviews stay open.

<a id="en-demo"></a>
## Demo

[Open the online demo](https://zeyongj.github.io/AP-AutoDownload/demo/) or [download the standalone HTML](https://github.com/zeyongj/AP-AutoDownload/releases/download/v0.19.1/Auto-Download-demo.html). Both are static previews with fictional data. Mailbox access, file imports, PDF downloads and list management are disabled.

1. Select **Run 26 samples**. The ledger provides all-time email, PDF and page counts. The review queue covers the current session. Category labels can overlap.
2. In **PDF library**, search for `000817`. Different suppliers used the same number, one in EUR and one in CAD. Select either file and use the arrow keys or page controls to inspect the invoice and the email at the end.
3. In **Review**, search for `AM-0058`. Compare the original, linked resend and held revision. Switch languages to check that invoice data stays unchanged.

Run `python docs/build_demo.py` to rebuild the offline file from the listed fictional samples. Verify the input files and the recording before publication.

<p align="right">(<a href="#readme-top">back to top</a>)</p>

---

<a id="en-docs"></a>
## Documents (PDF)

Plain-language documents for people who do not work with software. No technical background needed.

| Document | English | Chinese |
| --- | --- | --- |
| Documentation: what it is and how it works | [PDF](https://github.com/zeyongj/AP-AutoDownload/blob/main/docs/AP-AutoDownload_Documentation_EN.pdf) | [PDF](https://github.com/zeyongj/AP-AutoDownload/blob/main/docs/AP-AutoDownload_Documentation_ZH.pdf) |
| User manual: step by step | [PDF](https://github.com/zeyongj/AP-AutoDownload/blob/main/docs/AP-AutoDownload_User-Manual_EN.pdf) | [PDF](https://github.com/zeyongj/AP-AutoDownload/blob/main/docs/AP-AutoDownload_User-Manual_ZH.pdf) |
| Report for management: benefits, controls, risks, next steps | [PDF](https://github.com/zeyongj/AP-AutoDownload/blob/main/docs/AP-AutoDownload_Report_for_Management.pdf) | [PDF](https://github.com/zeyongj/AP-AutoDownload/blob/main/docs/AP-AutoDownload_Report_for_Management_ZH.pdf) |

The sources are in `docs/src/`. After changing them or the version, rebuild with `python docs/build_pdfs.py`.

<p align="right">(<a href="#readme-top">back to top</a>)</p>

---

<a id="en-usage"></a>
## Usage

1. **Start it.** On a Mac, open the program folder in Finder and double-click `Start-Auto-Download.command`. On Windows 11, double-click `Start-Auto-Download.bat`. Keep the Terminal window open. If the browser does not open, paste the full local link shown in Terminal into a browser on this computer. Do not share that link: it carries a temporary session key.
2. **Run the samples.** In **Import email** click **Run samples**. Compare the batch with the [26 expected results](#en-samples). Running the same batch again reuses existing files.
3. **Load your own email.** Choose, drop or paste up to 50 `.eml` or supported Unicode `.msg` files, 32 MiB each. If Outlook only supplies a link, save the original message first. Use a readable EML for RTF-only messages. Run one instance at a time.
4. **Generate PDFs.** **Create trial PDFs** is on by default. Regular processing requires complete fields, clear evidence and no unresolved warnings or holds. Requests also need to pass the [three receipt checks](#en-claims). Turn it off to review first. Changing the setting does not re-run processed emails.
5. **Review.** In **Review**, check the headers, body, original attachment pages and page order. Use **Check and generate** to edit fields, or **Specify one invoice by hand** for unknown layouts. Page numbers are counted across the whole email. Example: pages 1 and 2 are the front and back of the first invoice, 4 is a quote and 5 a service order: enter invoice pages `1,2` and supporting pages `4,5`. The email body is added automatically. Supporting pages that clearly belong to several invoices can be used by each of them.
6. **Invoices in the email body.** If the invoice is written in the email body, open **Check and generate**, expand **Open only if the invoice is written in the email body**, clear the invoice page numbers and paste the continuous invoice block there. The program outputs that block first and keeps the headers and full text at the end. A short covering note cannot stand in for a missing invoice.
7. **Exit.** Click **Exit** in the navigation area when done. Closing the tab alone does not stop the background process right away; it stops after about 60 idle minutes (not while timed reads are on). A normal exit cleans up the temporary copies of emails and attachments. A forced stop or power loss may leave operating system temporary files.

**Express on desktop and private team sites.** Before importing files, enable PDF creation and **EXPRESS MODE**. For ordinary invoices, expect one PDF per clear invoice group, with supporting pages next and the covering email last. A single invoice PDF can be followed by photos in attachment order or one attached email conversation without further documents. Keep the original if grouping is unclear. For the three expense requests, attachments stay in their original order.

Express skips OCR and financial checks. A copy does not authorize payment. Payroll holds, flagged bank changes and damaged evidence can block output. Mailbox reads and samples use regular checks. The shared queue still requires a Supervisor to close outstanding tasks.

<a id="en-conversion"></a>
### HTML, Word and Excel

Save the full message with its attachments and import the EML or supported MSG as usual. Standard and Express modes automatically convert supported content on the desktop, on the private team host or inside the external Scanner browser. File import needs no Graph permission, Office installation or cloud converter. In the external pilot, shared statistics still contain counts only.

| Source | What appears in the PDF | What to check |
|---|---|---|
| HTML email | Supported styles, tables, lists, quoted replies and inline images referenced by content ID (CID) | Compare row labels and amounts. Scripts stay inactive and remote images, fonts and styles are blocked. |
| Word `.docx` | Paragraphs, lists, tables, explicit page breaks and embedded PNG or JPEG images | A simple header and footer appear once each. Pagination and text wrapping may change. |
| Excel `.xlsx` | Visible sheets in order, merged cells, common number formats and supported static logos | Check dates, currency, signs and decimals. Formulas display saved results only. They may be out of date. Verify totals independently. |
| Word 97–2003 `.doc` | Supported main text, simple tables and page breaks | Compare the content with the original. Layout may change. |
| Excel 97–2003 `.xls` | Supported BIFF8 worksheets, saved values and basic formats | Check every sheet and saved formula result. Macros are never run. |

**Password-protected attachments.** Switch on **Global Express mode**. In the external Scanner, import the original or create a review PDF from history. On desktop and the private team host, select **Download copy** or the ZIP action. Enter only the authorized file opening password for each prompt. The external pilot processes it on this device. The private team app sends it to the authenticated private host over the team's secure connection. Optional memory is limited to this session and the exact attachment. Turn off Global Express or reload to clear it. Never enter a mailbox or account password.

Supported password-protected PDFs and Word/Excel documents produce **unencrypted review copies**. Protect the downloads. A copy leaves the review open and does not authorize payment. Missing or incorrect passwords, denied PDF export permissions, unsupported encryption or incomplete content skip the whole affected email. Other emails can continue. There is no recovery of unknown passwords or rights-managed content.

For one invoice and a clearly linked quote, check the invoice first, the quote next and the covering email last. Regular checks still apply. Express skips financial checks. Keep the original and review unclear matches, macros, unsupported encryption, missing formula results and unsupported objects. For incomplete evidence, request a readable PDF or a complete supported file.

See the [external Scanner guide](pilot/README.md#conversion) and [private team procedure](docs/TEAM.md#conversion).

<a id="en-claims"></a>
### Check the request and receipts

For **Petty Cash**, **Employee Reimbursement** or **Cheque Request**, open the message in **Review** and compare the form and receipts with the three results.

| Check | How to verify it |
| --- | --- |
| All receipts included | Match each form line to a distinct receipt reference and check the expected count. Several receipts can appear on one page. Investigate extra or duplicate references. |
| Individual amounts match | Compare each claimed amount with the paid amount on the corresponding receipt in the same currency. Swapped amounts can hide behind a correct total. |
| Total is accurate | Add the form lines and receipt amounts separately. Both sums must equal the requested amount. |

For scans, use **Check evidence** to view and zoom original pages while entering the rows. When clearly readable originals disagree, obtain corrected evidence and import the new message. Enter the form rows and actual receipt amounts separately with their references and source pages, then recheck. Leave missing evidence, mixed currencies and unresolved differences on hold. Automatic generation requires one clear form, complete fields, all three checks passing and no outstanding concerns. The PDF contains the form first, then the receipts and the email.

<a id="en-payroll"></a>
### Maintain the payroll review list

1. Open **Review list** and paste one name per line in `Last, First Middle` order. Put the comma after the entire family name. New installations start with an empty list. Sample 22 uses a fictional name to demonstrate a hold without adding it to your list.
2. The app checks the payee, message headers and body, filenames and extracted page text. A name match triggers **Check with payroll administrator** even when all amounts balance. Confirm identity and the payment route independently. A name in a forwarded message may refer to someone else.
3. When payroll clears the case, confirm the check and enter an internal reference of 3–80 characters. Keep personal and salary details out of the reference. Releasing the hold leaves PDF generation and payment approval as separate decisions.

Changing the list rechecks active, analyzed emails. Reimport and re-analyze older messages to check them against new names. Removing a name leaves existing holds in place.

<a id="en-team"></a>
### Use the browser without Microsoft 365

Local import accepts authorized EML and supported MSG exports. For counts only, use the [external Supervisor dashboard](#en-external). For shared history, review lists and PDF archives, see the [private team pilot guide](docs/TEAM.md). Team mode needs an approved HTTPS identity gateway and a single host with private storage. Installing the package does not deploy that service.

**Everyone in the workspace can see active emails, attachments, history and finished PDFs.** In team mode, files transfer to the private host. The `scanner` role can import, check, hold, preview and download. The `supervisor` role also manages the list, releases holds and can generate PDFs manually. Team mode disables mailbox connections and sample runs. Use separate workspaces for teams that cannot share records.

In team mode the visible dashboard, queue, scanner list and audit log check for changes every five seconds. Claim a task before editing it. Supervisors can assign work, resolve an exception with a reason, reopen it and export a filtered audit CSV. Closing a task never authorizes a payment. The [team guide](docs/TEAM.md) covers conflicts, restart recovery and audit retention.

**Manage internal Scanners.** Sign in as a Supervisor, open **Scanners**, and enter an approved **Gateway user ID** under **Add scanner**. Use **Revoke access** to turn off one account and return its claimed reviews to the queue. **Restore access** lets that person reopen the site. Other users, holds, archived PDFs and audit events remain in place. IT provisions company sign-in and Supervisor roles. External access files cannot sign in here.

**Compare workload.** Each distinct email counts toward the first Scanner who imports it. Repeated imports count separately. PDF, page, Express and download counts follow the operator who performed the action. Review counts show open work on each person's imports. Claims show work currently assigned to that person. The same task can appear in both columns. The workspace can include older records and Supervisor activity outside the Scanner totals. [Read the metric definitions](docs/TEAM.md#scanner-access).

<a id="en-language"></a>
### Interface language (中文 / English)

* Every page opens and reloads in English, including Scanner, Supervisor and the demo. Browser language and previous choices do not change the default.
* Select **中文** to use Chinese until you reload. You can switch back to English at any time.
* Program messages (warnings, review notes, history) switch too. Email content, file names and invoice data are never translated.
* The console is in English by default. Switch it with `python app.py --lang zh`, or set `AP_LANG=zh`.

<a id="en-data"></a>
### Local data and output

* **Upgrade and isolation.** Back up the ledger and archive together. Old files stay where they are. Reusing a prior `--state` preserves registered paths. Samples enter your selected ledger. Use separate `--state` and `--out` folders for live trials and for each personal Microsoft identity.
* **Preview and download.** Open a file in **Review** or **PDF library** and choose **Download PDF** in the viewer. The app verifies the registered SHA-256 digest and blocks downloads of held, missing or changed files. Protect the extra copy in your browser’s download folder. A later hold cannot recall it. Dashboard counts include files later held and do not measure approvals or payments.
* **Output folder.** PDFs go to `test/` inside the project, e.g. `AP-AutoDownload/test` by default. **Open folder** shows it. Keep it, and the ledger, on a local disk that only authorized people can reach, and check that it is not synced to a cloud drive. The program does not control the operating system's sync, backup, default browser extensions or device policies.
* **File names.** Invoice date, property or buyer, vendor, invoice number, currency, amount, a short business key, version, for example `20261210_Harbour-Court-P017_Northline-Mechanical_NM-1048_CAD_1260.00_2157e927_R01.pdf`. Non-critical fields that cannot be determined may show `NO-DATE`, `XXX` or `NA`. Leading zeros in invoice numbers are kept. PDF names contain business information.
* **Ledger.** `.state/history.sqlite3` is the permanent ledger: email digests, actions, archive paths, file fingerprints, page numbers and status. It does not store full email text or attachments. Do not delete or reset `.state` to "fix" duplicates. Protect and back it up together with the PDFs. The program does not encrypt the disk itself; use an approved restricted location and device encryption. Review list names and release references are stored in plain text in the ledger. Keep the ledger, actual rosters and downloads out of the repository.
* **Duplicates.** Checks across emails use the buyer, vendor, invoice number and attachment and page evidence. Emails with identical bytes skip automatic analysis. A resent old invoice keeps its own email record and links to the original file when the evidence matches; conflicting content is paused. Near-duplicates such as rescans or different short company names may still need a manual check.
* **Errors and fixes.** The program never overwrites existing files and does not re-run paused items after a restart. When something goes wrong, click **Hold this email**. After fixing it, import the original email again, click **Re-analyze**, check, then choose **Check and generate** for the single invoice. If the original itself is damaged or encrypted, supply a complete, authorized, readable replacement. If an output file is missing or changed, check the original archive record first. A corrected invoice with the same number is only flagged as a conflict in this version; it cannot overwrite or create a new version automatically.
* **Desktop and private team PDFs.** Invoice pages come first, followed by linked quotes and service orders, then the email. Keep the originals for digital signatures, interactive forms and source text. Check the final layout and any missing characters against the original.
* **Supported input and OCR.** Text PDFs, common single-frame images and supported Word and Excel attachments. On macOS the launcher compiles an Apple Vision OCR helper when developer tools exist. On Windows an installed `tesseract` command is used (`AP_OCR_LANG`, default `eng`). Scanned results always need a person to check. Voice messages are classified, not transcribed. Except for a supported Express conversation, nested emails, password protection, oversized items and unsupported Office attachments go to manual handling. Each email is limited to 60 attachments and 80 source pages, with conversion time and size limits.

<a id="en-m365"></a>
### Microsoft 365 (later)

When IT has registered a desktop app, open **Microsoft 365** and enter the tenant ID, the client ID and the shared AP mailbox address (for example `ap@example.com`; leave it blank to read your own mailbox). These three settings are saved only on this computer, in the local `.state` folder, which is never uploaded. Confirm, then click **Sign in to Microsoft and read this batch** and finish the organization sign-in and MFA on Microsoft's page. Each run reads the inbox of that mailbox and all of the inbox's subfolders. The first read takes the latest 50 emails. After that, each read takes everything received since the last read, oldest first, up to 1000 emails per read; if there are more, the next read continues from where this one stopped. Emails are picked by received time and the processing ledger, never by read/unread status, so an email already opened in Outlook is still processed. The app never marks mail as read or moves it. No password, secret or token is ever saved to disk.

**Reads run in the background.** After you click the button, the page stays usable: you can keep reviewing other emails while the read runs, and the progress is shown at the bottom of the page. Only one read runs at a time; a timed read that falls due during another read waits a minute.

**Weekly look-back.** Once a week, a read also looks back over the last 7 days in the inbox and all its subfolders. This catches emails that someone moved into a subfolder, or dragged back into the inbox, after the app had already read past them. Emails that were already imported are recognised and not processed again.

**Timed reads while open (optional).** On the same page, choose an interval (5, 10, 15, 30 or 60 minutes) and click **Sign in and turn on timed reads**. You sign in and do MFA once; the app reads right away and then on that interval for as long as it stays open, up to 12 hours. The sign-in is kept only in memory: click **Stop timed reads** or **Exit** and it is cleared. If your organization asks you to verify again, timed reads pause and the page turns red until you sign in again. While timed reads are on, the main button becomes **Read now**, and closing the browser tab does not stop the app; use **Exit**. This needs IT to approve the `offline_access` permission (see [IT-Graph.md](IT-Graph.md)). Without timed reads nothing runs in the background: each read starts when you click the button.

Read-only behaviour comes from both this program and the organization's app registration. The `Mail.Read.Shared` and `Mail.Read` permissions are broader than what the app reads; the inbox-and-subfolders scope and per-read limits are enforced by the app's code. Reading the shared mailbox also needs an Exchange admin to give your account read (Full Access) permission on it. This path has only been tested with simulated responses, not a real tenant. See [IT-Graph.md](IT-Graph.md) for the registration request. Never give the developer passwords, codes, keys, access tokens or email content.

**Mailbox reconciliation.** Each read first lists the whole batch, then downloads each email. Every listed email ends with one recorded outcome: imported, skipped (for example over 32 MiB or moved away), failed, or not read because reading stopped. After the batch the page shows how many emails the mailbox listed and how many have a recorded outcome. The banner turns red when the counts differ, when the batch stopped early, or when more new emails arrived than one read allows. Results are also saved in **History**.

The program remembers how far it has read, and moves that point forward only after every listed email has a recorded outcome. If a read stops partway, the next read covers the same period again (with a 15-minute overlap); emails already processed are recognised, not duplicated. Throttling and temporary network or service errors are retried automatically up to 3 times, waiting as long as Microsoft asks; each retry is written to **History**. An email that still cannot be downloaded is recorded as failed for review, and the rest of the batch continues.

What this cannot guarantee: only the inbox and its subfolders are read, so mail in Junk Email, Archive, Deleted Items or folders outside the inbox is never seen. An email moved into the inbox or a subfolder more than 7 days after it arrived is not found by the weekly look-back. Mail that was already in the inbox before the first read and is older than the latest 50 is not read. The read position is kept per mailbox in each program folder, so use one Microsoft account per program folder.

**Reconcile exceptions.** Unseen IDs have priority. Capped look-backs retain their starting point. Investigate skipped, failed and deferred items in Outlook. Earlier batches lacked mailbox scope and may download again within overlapping windows after an upgrade. Content-based checks still apply.

<a id="en-options"></a>
### Advanced options

* `python app.py --out "<folder>"` sets the output folder.
* `python app.py --sample` runs the fictional samples without the web page.
* `python app.py --no-browser` only prints the local address.
* `AP_FONT=<path to a TrueType font>` sets a local font for characters missing from the default font.

<p align="right">(<a href="#readme-top">back to top</a>)</p>

---

<a id="en-tests"></a>
## Running the tests

```sh
.venv/bin/python -B -m unittest -q
```

On Windows PowerShell:

```powershell
.\.venv\Scripts\python.exe -B -m unittest -q
```

Automated tests cover receipt checks, payroll holds, team permissions, analysis, PDF building, the ledger, the Microsoft Graph reader, the Chinese/English interface, and the PDF documents and the demo (current version, no real email addresses). They run automatically on macOS, Windows and Ubuntu on pull requests, main and version tags. See [CHANGELOG.md](CHANGELOG.md) for what changed in each version.

---

<a id="en-size"></a>
## Code size

Run `python docs/count_lines.py` in a Git checkout to count the current sources. See the [review](docs/REVIEW-v0.6.md#english-review) for implementation findings and test evidence.

| Kind | Files | Lines | Non-blank |
| --- | ---: | ---: | ---: |
| Program (Python) | 22 | 8,704 | 7,964 |
| Interface (HTML, CSS, JavaScript) | 41 | 9,164 | 8,887 |
| macOS text recognition (Objective-C) | 1 | 21 | 21 |
| Launchers (macOS, Windows) | 2 | 115 | 113 |
| Automatic tests (Python) | 29 | 5,589 | 4,982 |
| PDF, demo and sample builders (Python) | 7 | 1,019 | 899 |
| Documentation (Markdown) | 14 | 3,233 | 2,221 |
| **Program total** | **66** | **18,004** | **16,985** |

---

<a id="en-samples"></a>
## Expected results for the 26 samples

| Input | Expected |
| --- | --- |
| `example.eml` | NM-1048: original pages 1 and 2, supporting pages 4 and 5, then the email, 5 pages. NM-1049: original page 3, supporting page 4, then the email, 3 pages |
| `2-oak.eml` | Recognized as both a statement and a payment inquiry; nothing forwarded |
| `3-coast.eml` | Attachment is damaged on purpose; needs review, no PDF |
| `4-garden.eml` | HTML flyer; its external links are not opened |
| `5-bay.eml` | Chinese payment inquiry; no mail sent |
| `6-office.eml` | Chinese notice; no invoice generated |
| 7–8 | Put the invoice before the work order. Keep the same number from different suppliers separate. |
| 9 | Two identically named attachments yield two distinct PDFs. |
| 10–12 | One original PDF, one linked resend and one held revision. |
| 13–15 | Hold a bank change, a body invoice and an unassigned work order. |
| 16 | Mixed statement and invoice. Only invoice and email pages enter the PDF. |
| 17–20 | Hold ambiguous currency and a missing page. Classify credit and voicemail. |
| 21 · PC-101 | Petty Cash. Two receipts total CAD 23.10. One 4-page PDF. |
| 22 · ER-102 | Employee Reimbursement. CAD 54.60 balances. A fictional name triggers a payroll hold. |
| 23 · CQ-103 | Cheque Request. Two receipts total CAD 59.85. One 4-page PDF. |
| 24 · PC-104 | One of two receipts is missing. Request the CAD 25.20 receipt. |
| 25 · ER-105 | CAD 26.25 and 42.00 are swapped. The individual check fails despite a correct CAD 68.25 total. |
| 26 · CQ-106 | Receipts total CAD 42.00. The form requests CAD 43.00, a CAD 1.00 difference. |

Running again adds no PDFs. Passing the samples proves only these cases, not recognition accuracy on real vendors. For the first real emails, check every suggested split, the tax amounts, the property and the completeness of the body.

---

<a id="en-files"></a>
## Project files

| File | Purpose |
| --- | --- |
| `app.py` | Local web server (127.0.0.1 only) and command line |
| `ui.html` | Web interface, Chinese and English |
| `i18n.py` | Chinese/English messages for the interface and console |
| `documents.py` | Email parsing, attachments, OCR, PDF building |
| `analyze.py` | Classification, invoice grouping, quote and service order matching |
| `pilot/rich_html.py`, `pilot/office.py`, `pilot/docx.py`, `pilot/xlsx.py`, `pilot/rich_layout.py` | Shared email and attachment parsing and print layout |
| `claims.py`, `review.py` | Request detection, receipt reconciliation and manual review |
| `payroll.py` | Payroll review list and name matching |
| `team_scanners.py` | Private Scanner access, activity and workload |
| `team_work.py` | Private review queue, assignment checks and audit events |
| `team.py`, [`docs/TEAM.md`](docs/TEAM.md) | Private team configuration, roles and pilot guide |
| [`pilot/`](pilot/README.md) | Browser processing, encrypted archive and per-seat reporting |
| `supervisor/`, `relay/` | Supervisor dashboard, seat access controls and reporting service |
| `tools/build_claim_examples.py` | Build fictional samples 21–26 |
| `store.py`, `ledger.py` | Processing, duplicate checks and the SQLite ledger |
| `graph_reader.py` | Read-only Microsoft Graph source |
| `worker.py` | One limited conversion job per process |
| `ocr.m` | macOS Vision OCR helper |
| `Start-Auto-Download.command`, `Start-Auto-Download.bat` | Launchers for macOS and Windows |
| `IT-Graph.md`, `IT-Graph.zh-CN.md` | Microsoft 365 app registration request for IT (English, Chinese) |
| `docs/` | Documentation, user manual and management report as PDFs; sources in `docs/src/`, built by `docs/build_pdfs.py` |
| `README.md`, `README.zh-CN.md` | This guide in English and Chinese |
| `example.eml`, `examples/` | 26 fictional sample emails |
| `test_*.py` | Tests |

<p align="right">(<a href="#readme-top">back to top</a>)</p>

---

<a id="en-roadmap"></a>
## Roadmap and limits

- [x] One PDF per invoice with quote, service order and email body
- [x] Local ledger with duplicate checks
- [x] Chinese/English interface
- [x] Accepted on the 26 fictional samples
- [x] Three receipt checks, payroll review list and PDF downloads
- [x] Optional cross-device Supervisor dashboard for aggregate counts
- [x] Add external Scanner seats, compare workload with General and revoke or restore individual access
- [x] Drop EML or supported Outlook MSG files into Scanner and review eligible invoices in history
- [x] Add, revoke or restore internal Scanners and compare work by operator
- [ ] Validate team access and backup recovery in an approved private environment
- [ ] Test with real vendor layouts
- [ ] Test Microsoft 365 sign-in with a real tenant
- [ ] Test Windows on a real machine
- [x] Render supported HTML layouts and embedded images without loading remote resources
- [x] Convert supported DOCX and XLSX attachments and merge them into the PDF
- [x] Support common Word and Excel 97–2003 files and authorized password-protected PDF and Office review copies
- [ ] Create new versions for corrected invoices with the same number

For the first real batch, turn off **Create trial PDFs**, review the suggestions, then generate invoices one by one.

---

<a id="en-license"></a>
## License

Distributed under the MIT License. See [`LICENSE`](LICENSE) for details. The sample emails and PDFs are fictional demo data.

---

<a id="en-contact"></a>
## Contact

[@zeyongj](https://github.com/zeyongj)

Project link: [https://github.com/zeyongj/AP-AutoDownload](https://github.com/zeyongj/AP-AutoDownload)

---

<a id="en-ack"></a>
## Acknowledgments

* [UI UX Pro Max](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill) informed the dashboard design. No external UI assets are loaded at runtime.
* [Best-README-Template](https://github.com/othneildrew/Best-README-Template) for the layout of this README
* [Shields.io](https://shields.io) for the badges
* [pypdf](https://github.com/py-pdf/pypdf), [pypdfium2](https://github.com/pypdfium2-team/pypdfium2), [ReportLab](https://www.reportlab.com/) and [Pillow](https://python-pillow.org/)

<p align="right">(<a href="#readme-top">back to top</a>)</p>

<!-- MARKDOWN LINKS & IMAGES -->
[license-shield]: https://img.shields.io/badge/license-MIT-green.svg?style=for-the-badge
[license-url]: LICENSE
[python-shield]: https://img.shields.io/badge/python-3.12-3776AB.svg?style=for-the-badge&logo=python&logoColor=white
[version-shield]: https://img.shields.io/badge/version-0.19.1-informational.svg?style=for-the-badge
[version-url]: https://github.com/zeyongj/AP-AutoDownload/releases/tag/v0.19.1
[tests-shield]: https://img.shields.io/github/actions/workflow/status/zeyongj/AP-AutoDownload/tests.yml?branch=main&label=tests&style=for-the-badge
[tests-url]: https://github.com/zeyongj/AP-AutoDownload/actions/workflows/tests.yml
[platform-shield]: https://img.shields.io/badge/platform-macOS%20%7C%20Windows-lightgrey.svg?style=for-the-badge
[ui-shield]: https://img.shields.io/badge/UI-%E4%B8%AD%E6%96%87%20%7C%20English-orange.svg?style=for-the-badge
[readonly-shield]: https://img.shields.io/badge/mailbox-read--only-blue.svg?style=for-the-badge
[python-badge]: https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white
[python-url]: https://www.python.org/
[sqlite-badge]: https://img.shields.io/badge/SQLite-003B57?style=for-the-badge&logo=sqlite&logoColor=white
[sqlite-url]: https://www.sqlite.org/
[pypdf-badge]: https://img.shields.io/badge/pypdf-4B8BBE?style=for-the-badge
[pypdf-url]: https://github.com/py-pdf/pypdf
[pypdfium2-badge]: https://img.shields.io/badge/pypdfium2-306998?style=for-the-badge
[pypdfium2-url]: https://github.com/pypdfium2-team/pypdfium2
[reportlab-badge]: https://img.shields.io/badge/ReportLab-CC0000?style=for-the-badge
[reportlab-url]: https://www.reportlab.com/
[pillow-badge]: https://img.shields.io/badge/Pillow-2D3E50?style=for-the-badge
[pillow-url]: https://python-pillow.org/
[graph-badge]: https://img.shields.io/badge/Microsoft%20Graph-0078D4?style=for-the-badge&logo=microsoft&logoColor=white
[graph-url]: https://learn.microsoft.com/graph/
[vision-badge]: https://img.shields.io/badge/Apple%20Vision-000000?style=for-the-badge&logo=apple&logoColor=white
[vision-url]: https://developer.apple.com/documentation/vision
[lang-en-on]: https://img.shields.io/badge/English-selected-1f6feb.svg?style=for-the-badge
[lang-zh-off]: https://img.shields.io/badge/%E4%B8%AD%E6%96%87-%E6%9F%A5%E7%9C%8B-lightgrey.svg?style=for-the-badge
