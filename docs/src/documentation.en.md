% AP AutoDownload
%% Documentation: what it is and how it works
%%% Version {VERSION} · December 2026 · For the Accounts Payable team, managers and IT

## In one page

AP AutoDownload is a small program that runs on one office computer. It reads the invoice emails that arrive in the shared Accounts Payable (AP) mailbox and turns each invoice into one tidy PDF file, ready for review and filing.

> The program only reads. It never pays, sends, forwards, deletes or moves an email, and it never marks an email as read. Every PDF is checked by a person.

What it does for each email:

- Works out what kind of email it is: an invoice, a quote, a service order, a statement, a payment question, a notice or something else.
- For each invoice, builds one PDF: the invoice pages first, then any quote or service order that clearly belongs to it, then the text of the email.
- Gives each PDF a clear file name: date, property or buyer, supplier, invoice number, currency and amount.
- Remembers every email it has handled, so the same invoice is never filed twice.
- Puts anything unclear on a "needs review" list instead of guessing. Nothing unclear is filed automatically.
- Warns when an email mentions a change of bank details, so the change can be checked by phone or another independent way.

## Why it is useful

Handling invoice emails by hand means opening each email, saving each attachment, matching quotes and service orders to the right invoice, and naming and filing each file. At the start of each month the shared AP mailbox can receive around a thousand emails. The program does the repetitive part and leaves the decisions to people.

- **Less repetitive work.** Saving, splitting, matching and naming are done automatically.
- **Nothing missed.** Every email the mailbox shows is given a recorded result, and the program reports any gap in red.
- **No double filing.** A resent or forwarded invoice is recognised.
- **Consistent files.** Every PDF follows the same order and naming rule.
- **A clear record.** Every action is written to a history log that can be reviewed later.

## How it works, step by step

1. **Sign in.** The user signs in once with their normal work account and the usual extra security check (for example a code on their phone). Nobody types a password into the program.
2. **List the emails.** The program asks Microsoft 365 for the list of emails in the shared AP mailbox: the inbox and every folder inside the inbox.
3. **Fetch each email.** It downloads a copy of each email on the list. The original stays exactly where it was in Outlook.
4. **Read and sort.** On the computer, it reads the email and its attachments, works out what each page is, and groups the pages by invoice.
5. **Build the PDFs.** Invoices that are complete and clear become PDF files straight away. Anything unclear waits for a person.
6. **Check the count.** At the end it compares "how many emails the mailbox listed" with "how many have a recorded result" and shows the answer in green (all accounted for) or red (something needs attention).

## How it makes sure no email is missed

- **It remembers where it stopped.** Each read starts from the time of the last email it read, with a 15-minute overlap, so nothing falls between two reads.
- **It reads the whole inbox.** Emails in folders inside the inbox are read too, so mail moved by a rule or by a colleague is not lost.
- **Weekly look-back.** Once a week, one read also looks back over the last 7 days. This catches emails that were moved into a folder, or dragged back into the inbox, after the program had already read past them.
- **Read and unread do not matter.** An email someone has already opened in Outlook is still processed.
- **Big days are handled.** Up to 1,000 emails are read in one go. If there are more, the program says so in red and continues from the same place next time.
- **Every email gets one result:** imported, skipped (for example, too large), failed (could not be downloaded) or not read (the read was stopped). The count is shown after every read and kept in the history.
- **Temporary problems are retried.** If Microsoft is busy or the network drops, the program waits and tries again, up to three times.
- **The read position only moves forward when everything is accounted for.** If a read stops halfway, the next read covers the same period again. Emails already handled are recognised and not duplicated.

## Keeping information safe

- **Read-only.** The permissions the program asks for can only read mail. It cannot send, change or delete anything.
- **Stays on the computer.** Emails are processed on the office computer. Nothing is sent to any other company or online service, and no artificial intelligence service is used.
- **No passwords stored.** The sign-in is handled by Microsoft's own sign-in page. The temporary sign-in pass is kept only in the computer's memory and is thrown away when the program stops.
- **The mailbox address is kept private.** The shared mailbox address is typed in once and saved only on that computer. It is not part of the published program.
- **Only this computer can open the page.** The program's web page is only reachable from the same computer, and each session uses a private link.
- **Protect the output folder.** The PDFs and the history log contain financial information. Keep them in a folder only authorised staff can reach, on an encrypted computer, following company policy.

## Reading on a timer

The program can read automatically while it is open: every 5, 10, 15, 30 or 60 minutes, for up to 12 hours after one sign-in. Reading happens in the background, so the screen stays usable even during a large start-of-month batch. Stopping timed reads, closing the program or reaching the 12-hour limit ends the sign-in. If the company's security rules ask the user to sign in again, timed reads pause and the screen turns red.

## What it does not do

- It does not pay invoices, enter them into the accounting system, or approve anything.
- It does not reply to or forward emails.
- It does not read Junk Email, Archive, Deleted Items, Sent Items, or folders outside the inbox.
- It cannot find an email that was moved into the inbox more than 7 days after it arrived.
- On the very first read it only takes the latest 50 emails. Older emails are not read.
- It does not translate the contents of emails or invoices.
- Scanned documents read by text recognition always need a person to check them.

## What is needed to use it with the real mailbox

- **IT approval.** IT registers the program with Microsoft 365 as a company desktop app and approves its read-only permission for shared mailboxes. IT gives the user two ID numbers to type into the program.
- **Mailbox access.** The user's work account needs read access to the shared AP mailbox.
- **Optional timed reads.** IT approves one extra permission that lets the program stay signed in while it is open.
- **A suitable computer.** A company Mac or Windows computer with the program installed by IT, and a protected folder for the PDFs.

## Current status

- Version {VERSION}. The program is free and open source under the MIT licence.
- It has been tested with fictional sample emails and with simulated Microsoft 365 responses. It has not yet read the real mailbox.
- More than 100 automatic checks run on Mac, Windows and Linux every time the program changes.
- The next step is a supervised trial with IT, using the real shared mailbox and comparing the results with the current process.

## For IT (technical names)

These names are for IT only. Other readers can skip this section.

| Item | Setting |
| --- | --- |
| App registration | Single-tenant public client (mobile and desktop), redirect URI http://localhost, authorization code flow with PKCE |
| Microsoft Graph permission | Delegated Mail.Read.Shared (Mail.Read only if a user reads their own mailbox) |
| Optional | Delegated offline_access, only for timed reads while the program is open |
| Exchange Online | Full Access (read) for each user on the shared AP mailbox; no Send As |
| Not needed | Application permissions, any write or send permission, client secret |
| Network | login.microsoftonline.com and graph.microsoft.com only; the user interface listens on 127.0.0.1 only |

The full request for IT is in IT-Graph.md in the program folder.
