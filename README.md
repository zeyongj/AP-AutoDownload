<a id="readme-top"></a>

<!-- LANGUAGE SWITCH -->
<div align="center">

[![English][lang-en-on]](README.md) [![中文][lang-zh-off]](README.zh-CN.md)

</div>

<!-- PROJECT SHIELDS -->
<div align="center">

[![License: MIT][license-shield]][license-url]
[![Python 3.12][python-shield]][python-url]
[![Version 0.6.0][version-shield]][version-url]
[![Tests][tests-shield]][tests-url]
[![Platform][platform-shield]](#en-getting-started)
[![UI: 中文 | English][ui-shield]](#en-language)
[![Read-only][readonly-shield]](#en-about)

</div>

<!-- PROJECT HEADER -->
<br />
<div align="center">
  <h1 align="center">AP AutoDownload</h1>

  <p align="center">
    A local, read-only trial tool that turns accounts payable emails into one PDF per invoice.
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

<details open>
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
    <li><a href="#en-demo">Demo</a></li>
    <li><a href="#en-docs">Documents (PDF)</a></li>
    <li>
      <a href="#en-usage">Usage</a>
      <ul>
        <li><a href="#en-language">Interface language</a></li>
        <li><a href="#en-data">Local data and output</a></li>
        <li><a href="#en-m365">Microsoft 365 (later)</a></li>
        <li><a href="#en-options">Advanced options</a></li>
      </ul>
    </li>
    <li><a href="#en-tests">Running the tests</a></li>
    <li><a href="#en-size">Code size</a></li>
    <li><a href="#en-samples">Expected results for the six samples</a></li>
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

AP AutoDownload is a local, read-only trial tool for an accounts payable mailbox. It classifies vendor emails, splits invoices and builds one PDF per invoice, with the related quote, service order and the original email body. Everything runs on your own computer, through a small web page served only on `127.0.0.1`.

| Email content | What the program does |
| --- | --- |
| Invoice | One PDF per invoice, starting with the invoice pages |
| Invoice + quote + service order | Links the supporting documents only when the email or documents name the invoice clearly |
| Several invoices in one email | One PDF per invoice, each with the full email body at the end |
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

<a id="en-prerequisites"></a>
### Prerequisites

* **Python 3.12** with the packages in `requirements.txt`: Pillow, pypdf, pypdfium2 and reportlab.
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

<a id="en-demo"></a>
## Demo

**[Open the demo](https://zeyongj.github.io/AP-AutoDownload/demo/)**: the real interface, running in your browser on the six fictional sample emails. Click **Run samples**, then open **Review** to see the invoices, the PDFs and the email that needs review. Switch between English and Chinese at the top right.

The demo has no server. It cannot read a mailbox, sign in, save files or send anything; those buttons explain what they would do. Every name, address and amount in it is fictional.

To show it without internet, download [`docs/demo/index.html`](https://github.com/zeyongj/AP-AutoDownload/blob/main/docs/demo/index.html) and double-click it. After changing the program or the samples, rebuild it with `python docs/build_demo.py`.

<p align="right">(<a href="#readme-top">back to top</a>)</p>

---

<a id="en-docs"></a>
## Documents (PDF)

Plain-language documents for people who do not work with software. No technical background needed.

| Document | English | Chinese |
| --- | --- | --- |
| Documentation: what it is and how it works | [PDF](https://github.com/zeyongj/AP-AutoDownload/blob/main/docs/AP-AutoDownload_Documentation_EN.pdf) | [PDF](https://github.com/zeyongj/AP-AutoDownload/blob/main/docs/AP-AutoDownload_Documentation_ZH.pdf) |
| User manual: step by step | [PDF](https://github.com/zeyongj/AP-AutoDownload/blob/main/docs/AP-AutoDownload_User-Manual_EN.pdf) | [PDF](https://github.com/zeyongj/AP-AutoDownload/blob/main/docs/AP-AutoDownload_User-Manual_ZH.pdf) |
| Report for management: benefits, controls, risks, next steps | [PDF](https://github.com/zeyongj/AP-AutoDownload/blob/main/docs/AP-AutoDownload_Report_for_Management.pdf) | |

The sources are in `docs/src/`. After changing them or the version, rebuild with `python docs/build_pdfs.py`.

<p align="right">(<a href="#readme-top">back to top</a>)</p>

---

<a id="en-usage"></a>
## Usage

1. **Start it.** On a Mac, open the program folder in Finder and double-click `启动只读试用.command` ("start read-only trial"). On Windows 11, double-click `启动只读试用.bat`. Keep the Terminal window open. If the browser does not open, paste the full local link shown in Terminal into a browser on this computer. Do not share that link: it carries a temporary session key.
2. **Run the samples.** Click **Run samples** first. You should see 6 emails, 2 PDFs and 1 email that needs review. All samples are fictional. A batch that was already accepted reuses its existing files.
3. **Load your own email.** Click **Choose local email** or drag in `.eml` files: 1 to 50 per batch, up to 32 MiB each. Run one instance on one computer at a time. Save `.msg` and other formats as original EML first with an approved app on this computer.
4. **Generate PDFs.** **Create trial PDFs** is on by default. Only invoices with no recognition warnings, clear attachments and all required fields are generated automatically. Turn it off to see the suggested split only. Changing the setting does not re-run emails that were already processed.
5. **Review.** In **Review**, check the headers, body, original attachment pages and page order. Use **Check and generate** to edit fields, or **Specify one invoice by hand** for unknown layouts. Page numbers are counted across the whole email. Example: pages 1 and 2 are the front and back of the first invoice, 4 is a quote and 5 a service order: enter invoice pages `1,2` and supporting pages `4,5`. The email body is added automatically. Supporting pages that clearly belong to several invoices can be used by each of them.
6. **Invoices in the email body.** If the invoice is written in the email body, open **Check and generate**, expand **Open only if the invoice is written in the email body**, clear the invoice page numbers and paste the continuous invoice block there. The program outputs that block first and keeps the headers and full text at the end. A short covering note cannot stand in for a missing invoice.
7. **Exit.** Click **Exit** at the top when done. Closing the tab alone does not stop the background process right away; it stops after about 60 idle minutes (not while timed reads are on). A normal exit cleans up the temporary copies of emails and attachments. A forced stop or power loss may leave operating system temporary files.

<a id="en-language"></a>
### Interface language (中文 / English)

* The web page opens in English by default.
* Click **EN** / **中文** at the top right to switch. The choice is remembered on this computer.
* Program messages (warnings, review notes, history) switch too. Email content, file names and invoice data are never translated.
* The console is in English by default. Switch it with `python app.py --lang zh`, or set `AP_LANG=zh`.

<a id="en-data"></a>
### Local data and output

* **Output folder.** PDFs go to the `试用PDF` ("trial PDF") folder next to the program folder by default. **Open folder** shows it. Keep it, and the ledger, on a local disk that only authorized people can reach, and check that it is not synced to a cloud drive. The program does not control the operating system's sync, backup, default browser extensions or device policies.
* **File names.** Invoice date, property or buyer, vendor, invoice number, currency, amount, a short business key, version, for example `20261210_Harbour-Court-P017_Northline-Mechanical_NM-1048_CAD_1260.00_2157e927_R01.pdf`. Non-critical fields that cannot be determined may show `NO-DATE`, `XXX` or `NA`. Leading zeros in invoice numbers are kept. PDF names contain business information.
* **Ledger.** `.state/history.sqlite3` is the permanent ledger: email digests, actions, archive paths, file fingerprints, page numbers and status. It does not store full email text or attachments. Do not delete or reset `.state` to "fix" duplicates. Protect and back it up together with the PDFs. The program does not encrypt the disk itself; use an approved restricted location and device encryption.
* **Duplicates.** Checks across emails use the buyer, vendor, invoice number and attachment and page evidence. Emails with identical bytes skip automatic analysis. A resent old invoice keeps its own email record and links to the original file when the evidence matches; conflicting content is paused. Near-duplicates such as rescans or different short company names may still need a manual check.
* **Errors and fixes.** The program never overwrites existing files and does not re-run paused items after a restart. When something goes wrong, click **Hold this email**. After fixing it, import the original email again, click **Re-analyze**, check, then choose **Check and generate** for the single invoice. If the original itself is damaged or encrypted, supply a complete, authorized, readable replacement. If an output file is missing or changed, check the original archive record first. A corrected invoice with the same number is only flagged as a conflict in this version; it cannot overwrite or create a new version automatically.
* **PDF contents.** Each PDF contains the invoice pages, then the quote and service order, then the email body. Attachment pages are rendered as images so active content is not carried over; digital signatures, interactive forms and text selection from the source are not kept. The email body is re-typeset as selectable text, preferring plain text; HTML is reduced to text and external images are never loaded, so complex tables, signatures and inline images may not be fully reproduced. If characters are missing or key information is absent, check the original email and wait for the vendor to send it.
* **Supported input and OCR.** Text PDFs and common single-frame images. On macOS the launcher compiles an Apple Vision OCR helper when developer tools exist. On Windows an installed `tesseract` command is used (`AP_OCR_LANG`, default `eng`). Scanned results always need a person to check. Voice messages are classified, not transcribed. Nested emails, password protection, oversized items and Office attachments go to manual handling. Each email is limited to 60 attachments and 80 source pages, with conversion time and size limits.

<a id="en-m365"></a>
### Microsoft 365 (later)

When IT has registered a desktop app, open **Microsoft 365** and enter the tenant ID, the client ID and the shared AP mailbox address (for example `ap@example.com`; leave it blank to read your own mailbox). These three settings are saved only on this computer, in the local `.state` folder, which is never uploaded. Confirm, then click **Sign in to Microsoft and read this batch** and finish the organization sign-in and MFA on Microsoft's page. Each run reads the inbox of that mailbox and all of the inbox's subfolders. The first read takes the latest 50 emails. After that, each read takes everything received since the last read, oldest first, up to 1000 emails per read; if there are more, the next read continues from where this one stopped. Emails are picked by received time and the processing ledger, never by read/unread status, so an email already opened in Outlook is still processed. The app never marks mail as read or moves it. No password, secret or token is ever saved to disk.

**Reads run in the background.** After you click the button, the page stays usable: you can keep reviewing other emails while the read runs, and the progress is shown at the bottom of the page. A start-of-month batch of 1000 emails no longer freezes the page. Only one read runs at a time; a timed read that falls due during another read waits a minute.

**Weekly look-back.** Once a week, a read also looks back over the last 7 days in the inbox and all its subfolders. This catches emails that someone moved into a subfolder, or dragged back into the inbox, after the app had already read past them. Emails that were already imported are recognised and not processed again.

**Timed reads while open (optional).** On the same page, choose an interval (5, 10, 15, 30 or 60 minutes) and click **Sign in and turn on timed reads**. You sign in and do MFA once; the app reads right away and then on that interval for as long as it stays open, up to 12 hours. The sign-in is kept only in memory: click **Stop timed reads** or **Exit** and it is cleared. If your organization asks you to verify again, timed reads pause and the page turns red until you sign in again. While timed reads are on, the main button becomes **Read now**, and closing the browser tab does not stop the app; use **Exit**. This needs IT to approve the `offline_access` permission (see [IT-Graph.md](IT-Graph.md)). Without timed reads nothing runs in the background: each read starts when you click the button.

Read-only behaviour comes from both this program and the organization's app registration. The `Mail.Read.Shared` and `Mail.Read` permissions are broader than what the app reads; the inbox-and-subfolders scope and per-read limits are enforced by the app's code. Reading the shared mailbox also needs an Exchange admin to give your account read (Full Access) permission on it. This path has only been tested with simulated responses, not a real tenant. See [IT-Graph.md](IT-Graph.md) for the registration request. Never give the developer passwords, codes, keys, access tokens or email content.

**Mailbox reconciliation.** Each read first lists the whole batch, then downloads each email. Every listed email ends with one recorded outcome: imported, skipped (for example over 32 MiB or moved away), failed, or not read because reading stopped. After the batch the page shows how many emails the mailbox listed and how many have a recorded outcome. The banner turns red when the counts differ, when the batch stopped early, or when more new emails arrived than one read allows. Results are also saved in **History**.

The program remembers how far it has read, and moves that point forward only after every listed email has a recorded outcome. If a read stops partway, the next read covers the same period again (with a 15-minute overlap); emails already processed are recognised, not duplicated. Throttling and temporary network or service errors are retried automatically up to 3 times, waiting as long as Microsoft asks; each retry is written to **History**. An email that still cannot be downloaded is recorded as failed for review, and the rest of the batch continues.

What this cannot guarantee: only the inbox and its subfolders are read, so mail in Junk Email, Archive, Deleted Items or folders outside the inbox is never seen. An email moved into the inbox or a subfolder more than 7 days after it arrived is not found by the weekly look-back. Mail that was already in the inbox before the first read and is older than the latest 50 is not read. The read position is kept per mailbox in each program folder, so use one Microsoft account per program folder.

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

118 tests cover analysis, PDF building, the ledger, the Microsoft Graph reader, the Chinese/English interface, and the PDF documents and the demo (current version, no real email addresses). They run automatically on macOS, Windows and Ubuntu for every push. See [CHANGELOG.md](CHANGELOG.md) for what changed in each version.

---

<a id="en-size"></a>
## Code size

Lines in the files tracked by git, for version 0.6.0. Recount with `python docs/count_lines.py`.

| Kind | Files | Lines | Non-blank |
| --- | ---: | ---: | ---: |
| Program (Python) | 8 | 3,209 | 2,929 |
| Interface (HTML, CSS, JavaScript) | 1 | 326 | 326 |
| macOS text recognition (Objective-C) | 1 | 21 | 21 |
| Launchers (macOS, Windows) | 2 | 115 | 113 |
| Automatic tests (Python) | 9 | 1,827 | 1,599 |
| PDF and demo builders (Python) | 3 | 426 | 373 |
| Documentation (Markdown) | 10 | 1,542 | 1,125 |
| **Program total** | **12** | **3,671** | **3,389** |

The interface file is dense (about 150 characters per line), so its line count understates its size. Blank lines are left out of the "non-blank" column.

<p align="right">(<a href="#readme-top">back to top</a>)</p>

---

<a id="en-samples"></a>
## Expected results for the six samples

| Input | Expected |
| --- | --- |
| `example.eml` | NM-1048: original pages 1 and 2, supporting pages 4 and 5, then the email, 5 pages. NM-1049: original page 3, supporting page 4, then the email, 3 pages |
| `2-oak.eml` | Recognized as both a statement and a payment inquiry; nothing forwarded |
| `3-coast.eml` | Attachment is damaged on purpose; needs review, no PDF |
| `4-garden.eml` | HTML flyer; its external links are not opened |
| `5-bay.eml` | Chinese payment inquiry; no mail sent |
| `6-office.eml` | Chinese notice; no invoice generated |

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
| `store.py`, `ledger.py` | Processing, duplicate checks and the SQLite ledger |
| `graph_reader.py` | Read-only Microsoft Graph source |
| `worker.py` | One limited conversion job per process |
| `ocr.m` | macOS Vision OCR helper |
| `启动只读试用.command`, `启动只读试用.bat` | Launchers for macOS and Windows |
| `IT-Graph.md`, `IT-Graph.zh-CN.md` | Microsoft 365 app registration request for IT (English, Chinese) |
| `docs/` | Documentation, user manual and management report as PDFs; sources in `docs/src/`, built by `docs/build_pdfs.py` |
| `README.md`, `README.zh-CN.md` | This guide in English and Chinese |
| `example.eml`, `examples/` | Six fictional sample emails |
| `test_*.py` | Tests |

<p align="right">(<a href="#readme-top">back to top</a>)</p>

---

<a id="en-roadmap"></a>
## Roadmap and limits

- [x] One PDF per invoice with quote, service order and email body
- [x] Local ledger with duplicate checks
- [x] Chinese/English interface
- [x] Accepted on the six fictional samples
- [ ] Test with real vendor layouts
- [ ] Test Microsoft 365 sign-in with a real tenant
- [ ] Test Windows on a real machine
- [ ] Handle complex HTML, Office attachments and encrypted files without manual steps
- [ ] Create new versions for corrected invoices with the same number

For the first real batch, turn off **Create trial PDFs**, review the suggestions, then generate invoices one by one.

---

<a id="en-license"></a>
## License

Distributed under the MIT License. See [`LICENSE`](LICENSE) for details. The sample emails and PDFs are fictional demo data.

---

<a id="en-contact"></a>
## Contact

Zeyong Jin · [@zeyongj](https://github.com/zeyongj)

Project link: [https://github.com/zeyongj/AP-AutoDownload](https://github.com/zeyongj/AP-AutoDownload)

---

<a id="en-ack"></a>
## Acknowledgments

* [Best-README-Template](https://github.com/othneildrew/Best-README-Template) for the layout of this README
* [Shields.io](https://shields.io) for the badges
* [pypdf](https://github.com/py-pdf/pypdf), [pypdfium2](https://github.com/pypdfium2-team/pypdfium2), [ReportLab](https://www.reportlab.com/) and [Pillow](https://python-pillow.org/)

<p align="right">(<a href="#readme-top">back to top</a>)</p>

<!-- MARKDOWN LINKS & IMAGES -->
[license-shield]: https://img.shields.io/badge/license-MIT-green.svg?style=for-the-badge
[license-url]: LICENSE
[python-shield]: https://img.shields.io/badge/python-3.12-3776AB.svg?style=for-the-badge&logo=python&logoColor=white
[version-shield]: https://img.shields.io/badge/version-0.6.0-informational.svg?style=for-the-badge
[version-url]: CHANGELOG.md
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
