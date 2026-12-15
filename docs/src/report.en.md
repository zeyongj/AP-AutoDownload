% AP AutoDownload
%% Technical report for the General Manager and the Accounting Director
%%% Version {VERSION} · December 2026 · Prepared by the Accounts Payable Supervisor

## Summary

AP AutoDownload is a small program, built in-house, that takes over the repetitive part of handling invoice emails in the shared Accounts Payable (AP) mailbox. It reads each email, picks out the invoices, and produces one tidy PDF per invoice with its supporting documents, ready for a person to review and file.

- **It only reads.** It cannot pay, send, forward, delete or move emails, and it does not change anything in Outlook.
- **Everything stays on a company computer.** No email or invoice is sent to an outside company or online service.
- **People stay in control.** Anything unclear is held for review. Nothing is filed on a guess.
- **Status:** working and tested with made-up sample emails and simulated Microsoft 365 responses. It has not yet been connected to the real mailbox.

> **Decision requested:** approval for IT to review the program and its read-only permissions, followed by a supervised trial on the real shared AP mailbox, run alongside the current process.

## The problem today

Invoices arrive by email in the shared AP mailbox, often several invoices, quotes and service orders in one email, and sometimes the same invoice more than once. Each one has to be opened, saved, matched to its supporting documents, named and filed. At the start of each month the mailbox can receive around a thousand emails in a short time.

This work is repetitive, takes time at the busiest point of the month, and leaves room for small mistakes: a missed email, an attachment saved twice, or a quote matched to the wrong invoice.

## What the program does

1. **Reads the mailbox safely.** Staff sign in with their normal work account and security check. The program reads the inbox and every folder inside it.
2. **Sorts each email.** Invoice, quote, service order, statement, payment question, notice, or other.
3. **Builds one PDF per invoice.** Invoice pages first, then the quote or service order that clearly belongs to it, then the email text.
4. **Names files consistently.** Date, property or buyer, supplier, invoice number, currency and amount.
5. **Prevents double filing.** It recognises the same email or invoice sent again.
6. **Flags risk.** It warns when an email talks about changing bank details, so the change can be confirmed by an independent route.
7. **Keeps a full record.** Every read, every email and every file is logged with the time.

## Benefits

- **Time back at month start.** Saving, splitting, matching and naming are automatic. Staff time moves to checking and exceptions.
- **No email left behind.** After every read, the program checks that each email the mailbox listed has a recorded result, and shows any gap in red. A weekly look-back catches emails that were moved between folders.
- **Fewer filing errors.** One consistent order and naming rule for every PDF, and no duplicates.
- **Better audit trail.** A clear history answers "did we receive this invoice, and what happened to it?"
- **Fraud awareness.** Bank-detail change requests are highlighted every time.

We have not put a number on the time saved yet. The trial is designed to measure it (see "Proposed next steps").

## Controls and risks

| Risk | How it is handled |
| --- | --- |
| The program changes or sends email | Its Microsoft 365 permission is read-only. The program's own code also refuses any request other than reading. |
| Confidential data leaves the company | All processing is on a company computer. No outside service or artificial intelligence service is used. The mailbox address is not part of the published program. |
| Passwords or sign-ins are exposed | Sign-in uses Microsoft's own page and the company's security checks. No password is stored. The temporary sign-in is kept in memory only and ends when the program stops or after 12 hours at most. |
| An invoice email is missed | Every listed email gets a recorded result; gaps are shown in red; the read position only moves forward when everything is accounted for; weekly 7-day look-back. |
| A wrong or duplicate PDF is filed | Unclear items are held for a person. Duplicates are recognised. Existing files are never overwritten. |
| Bank-detail fraud | Change requests are flagged for independent confirmation. The program never pays anything. |
| The PDFs and history contain financial information | Store them in a restricted, encrypted location according to company policy. IT should confirm the folder and backup arrangements. |
| The program is new and untested on real mail | Run a supervised trial alongside the current process before relying on it. |

## Cost and resources

- **Software:** free. The program is open source under the MIT licence, with no subscription or licence fee.
- **Computer:** runs on an existing company Mac or Windows computer.
- **IT time:** register the program with Microsoft 365, approve its read-only permission for the shared mailbox, give read access to the staff who will use it, and install it.
- **Staff time:** a short walkthrough using the user manual, then normal review work during the trial.

## What it does not do

- It does not pay invoices, enter them into the accounting system or approve anything.
- It does not reply to or forward emails.
- It does not read Junk Email, Archive, Deleted Items, Sent Items or folders outside the inbox.
- It cannot find an email moved into the inbox more than 7 days after it arrived.
- Scanned documents read by text recognition always need a person to check them.

## Current status

- Version {VERSION}, with English and Chinese screens, user manual and documentation.
- More than 100 automatic checks run on Mac, Windows and Linux every time the program changes.
- Tested only with made-up emails and simulated Microsoft 365 responses. It has not yet read the real mailbox, so results with real supplier emails still need to be confirmed.

## Size of the program

For a sense of scale, the program is about **3,700 lines** of instructions, plus about **1,800 lines** of automatic checks that test those instructions, and about **1,500 lines** of written guides.

| Part | Lines |
| --- | --- |
| The program itself (reading email, sorting, building PDFs, the screen staff use) | about 3,700 |
| Automatic checks that confirm the program still works after every change | about 1,800 |
| Written guides, the user manual and this report | about 1,500 |

In plain terms: this is a small, focused tool, not a large system. That is deliberate. A small program is easier for IT to review, easier to hand over to another person, and has fewer places for things to go wrong. Roughly one line of checks exists for every two lines of program, which is a healthy ratio for a tool that handles financial documents.

## Proposed next steps

1. **IT review.** IT reviews the program, registers it as a company desktop app with read-only permission for the shared AP mailbox, and installs it on one AP computer.
2. **Supervised trial.** Run the program for a few weeks, including one month-start peak, alongside the current process. Staff check every PDF it produces.
3. **Measure.** During the trial, record: how many emails were read, how many PDFs were produced automatically, how many needed review, any missed or wrong items, and the staff time spent compared with the current process.
4. **Decide.** Report the trial results to the General Manager and the Accounting Director, with a recommendation to adopt, adjust or stop.

## Plain-language glossary

| Term | Meaning |
| --- | --- |
| Shared AP mailbox | The team email address where suppliers send invoices. |
| Read-only | The program can look at emails but cannot change, send or delete them. |
| Sign-in | Logging in with your normal work account and security check on Microsoft's own page. |
| Look-back | A weekly second look at the last 7 days to catch emails that were moved. |
| Needs review | An email the program was not sure about, waiting for a person. |
| History | The program's log of everything it did, with times. |
| Open source | The program's instructions are published for anyone to inspect, at no cost. |
