% AP AutoDownload
%% User manual
%%% Version {VERSION} · December 2026 · Step-by-step guide for the Accounts Payable team

## Before you start

You need:

- A company computer (Mac or Windows) where IT has installed the program.
- For the real mailbox: the two ID numbers from IT, the shared AP mailbox address, and read access to that mailbox for your work account.

You do not need to know anything about programming. Everything is done by clicking on a web page that only your own computer can open.

> The program only reads emails. It never pays, sends, forwards, deletes or moves anything, and it never marks an email as read.

## 1. Start the program

1. Open the program folder.
2. On a Mac, double-click the file ending in **.command**. On Windows, double-click the file ending in **.bat**.
3. A small black window opens. Leave it open while you work.
4. Your web browser opens the program's page. If it does not, copy the full link shown in the black window and paste it into your browser.

> Do not share that link with anyone. It only works on your computer, and it contains a private key for this session.

The page opens in English. Click **中文** at the top right to switch to Chinese, or **EN** to switch back. The program remembers your choice.

## 2. Try the samples first

1. On the **Import email** page, click **Run samples**.
2. You should see 6 emails, 2 PDFs and 1 email that needs review.

The samples are made up. They show what normal results look like, including an email with two invoices, a payment question and a damaged attachment.

## 3. Connect to the shared AP mailbox (one time)

1. Click **Microsoft 365** at the top.
2. Type the two ID numbers from IT into **Directory (tenant) ID** and **Application (client) ID**.
3. Type the shared AP mailbox address into **Shared AP mailbox address**. (The example on screen, ap@example.com, is only a placeholder.) Leave this box empty only if you want to read your own mailbox instead.
4. Tick **I have my organization's approval and agree to this read.**
5. Click **Sign in to Microsoft and read this batch**.
6. Microsoft's sign-in page opens in your browser. Choose your work account and complete the usual security check.
7. Go back to the program's page.

The three settings are saved on your computer only, so next time they are filled in for you.

## 4. Reading new emails

Each time you click **Sign in to Microsoft and read this batch**, the program reads everything that arrived since the last read, from the inbox and every folder inside it.

- **The first read** takes only the latest 50 emails.
- **After that**, each read takes every new email, oldest first, up to 1,000 at a time. If there are more, the result is shown in red and the next read continues from the same place.
- **Once a week**, one read also looks back over the last 7 days. This picks up emails that someone moved into a folder, or dragged back into the inbox, after they had already been read past. Emails already handled are not processed again.

**You can keep working while it reads.** The progress is shown at the bottom of the page. You can open **Review** and check other emails at the same time. When the read finishes, the new emails appear in **Review**.

## 5. Reading automatically on a timer (optional)

1. On the **Microsoft 365** page, choose how often to read: every 5, 10, 15, 30 or 60 minutes.
2. Tick the approval box and click **Sign in and turn on timed reads**.
3. Sign in once. The program reads straight away and then on the timer, for up to 12 hours.

While timed reads are on:

- The top of the page says **Timed reads on**.
- The main button changes to **Read now**, for an extra read at any time.
- The page shows when the last read happened, how many emails it imported and how many need review.

To stop, click **Stop timed reads**. Closing the program also stops them. After 12 hours they stop by themselves and you sign in again.

If the page turns red and asks you to sign in again, the company's security rules want a fresh check. Turn timed reads on again and sign in.

> This needs one extra approval from IT. Without it, use the button for each read instead.

## 6. Check the result of each read

After every read a coloured message appears:

| Colour | What it means | What to do |
| --- | --- | --- |
| Green | Every email the mailbox listed has a recorded result. | Nothing. Go on to review. |
| Red | Something does not add up: the read stopped early, some emails could not be fetched, or there were more new emails than one read allows. | Read the message. Usually reading again fixes it. Check any emails it names in Outlook. |
| Amber | A note to read, for example a skipped email. | Check the named email in Outlook. |

The message always says how many emails the mailbox listed and how many were imported, skipped, failed or not read.

## 7. Review emails and PDFs

1. Click **Review**.
2. The list on the left shows each email with a tag: **Needs review**, the number of PDFs made, or how it was classified. Click **Needs review** at the top of the list to see only the emails that need you.
3. Click an email to see its subject, sender, attachments and pages.

For each email, check:

- The pages: open any page to see it full size.
- The invoice details the program found: number, supplier, buyer, date, currency and amount.
- Any warnings in amber. These are the reasons the email was not filed automatically.

## 8. Make or correct a PDF

1. Next to an invoice, click **Check and generate**.
2. Correct any details that are wrong or missing.
3. Check which pages are the invoice and which are supporting pages (quote or service order). Pages are numbered across the whole email. Example: pages 1 and 2 are the front and back of the invoice, page 4 is a quote and page 5 a service order. Enter invoice pages 1,2 and supporting pages 4,5.
4. Click **Generate**.

If the program did not find an invoice at all, use **Specify one invoice by hand** and enter the pages yourself.

If the invoice is written in the text of the email instead of an attachment, open **Check and generate**, expand **Open only if the invoice is written in the email body**, clear the invoice page numbers and paste the invoice text there.

If you are not sure, click **Hold this email**. It stays on the review list and nothing is filed.

## 9. Find the PDFs

Click **Open folder** to see the PDF folder. Each PDF contains:

1. the invoice pages,
2. any quote or service order that clearly belongs to that invoice,
3. the text of the email.

File names follow one pattern: date, property or buyer, supplier, invoice number, currency, amount, a short check code and a version number. A detail that could not be found shows as NO-DATE, XXX or NA.

## 10. History

Click **History** to see everything the program has done: every read, every email, every PDF, every hold and every retry, with the time. Use it to answer "did we receive this invoice, and what happened to it?"

## 11. Finish for the day

Click **Exit** at the top of the page, then confirm. The program clears its temporary copies of emails and attachments and keeps the PDFs and the history.

Closing the browser tab alone does not stop the program straight away. Without timed reads it stops by itself after about an hour of no use.

## Common questions

**Will someone opening an email in Outlook stop it from being processed?**
No. The program does not look at read or unread.

**Someone moved an invoice email into a folder. Will it be missed?**
No. Folders inside the inbox are read. If it was moved after the program had already read past it, the weekly look-back finds it, as long as it arrived within the last 7 days.

**The same invoice was sent twice. Will there be two PDFs?**
No. The program recognises the same email and the same invoice and links to the existing PDF.

**An email asks us to change the supplier's bank details.**
The program flags it. Always confirm bank changes by phone or another independent way, never by replying to the email.

**The page says a read is already running.**
Only one read runs at a time. Wait for the progress at the bottom of the page to finish, then try again.

**The red message says there were more new emails than one read allows.**
Click the read button again. It continues from where it stopped.

**The red message says I need permission for the shared mailbox.**
Ask IT to check that the program's read-only permission for shared mailboxes is approved and that your account can read the shared AP mailbox.

## Getting help

- For sign-in, permission or installation problems, contact IT.
- For questions about a specific invoice, check the email in Outlook and the History page.
- Never send passwords, security codes or email contents to the person who built the program.
