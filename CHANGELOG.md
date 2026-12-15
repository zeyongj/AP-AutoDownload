# Changelog

All notable changes to AP AutoDownload. Versions follow [Semantic Versioning](https://semver.org/). Before 1.0, the app has not been accepted against a real mailbox, so any minor version may change behaviour.

## [0.6.0] - 2026-12-15

### Added
- Shared mailbox: enter the shared AP mailbox address once on the Microsoft 365 page. It is saved only on this computer (in the local `.state` folder, never in the code or the repository). Uses the delegated `Mail.Read.Shared` permission; your account also needs read (Full Access) permission on that mailbox. Leave the field blank to read your own mailbox.
- The inbox and all its subfolders are read, merged into one list in received-time order.
- Weekly look-back: once a week one read also covers the last 7 days, to catch emails moved into a subfolder or dragged back into the inbox later. Emails already imported are not processed again.
- Plain-language documentation, user manual (English and Chinese) and a summary report for management, as PDFs in `docs/`.
- Tests that check the PDFs show the current version and that no file in the repository holds a real email address.
- Code size in the READMEs and the management report, counted by `docs/count_lines.py`.
- Click-through demo in `docs/demo/` (built by `docs/build_demo.py`): the real interface replaying the six fictional samples in any browser, with no server, sign-in or saving.

### Changed
- Reads run in the background. The page stays usable during a read, including a 1000-email start-of-month batch and while waiting for the Microsoft sign-in. Only one read runs at a time; a timed read that falls due during another read waits a minute.
- Closing the app during a read records the unread emails as not read, so the next read covers them again.
- The tenant ID and client ID are remembered on this computer.
- The read position and the weekly look-back are kept separately for each mailbox.

## [0.5.0] - 2026-12-15

### Added
- Timed reads while the app is open: sign in once, then read every 5, 10, 15, 30 or 60 minutes, for up to 12 hours. The sign-in stays in memory only and is cleared on Stop, Exit, the 12-hour limit or a refused renewal. Needs the optional `offline_access` permission.
- "Read now" while timed reads are on, a header indicator and the last read's result.
- Automatic tests on Ubuntu, macOS and Windows (GitHub Actions).

### Changed
- Emails in the 15-minute read overlap that were already imported are recorded without being downloaded again.
- Token expiry, the next timed read and the 12-hour limit use wall-clock time, so a computer waking from sleep renews the sign-in and reads straight away.
- The per-read cap is 1000 emails.

### Fixed
- Selection never depends on read/unread status. An email already opened in Outlook is still processed (regression test added).

## [0.4.0] - 2026-12-15

### Added
- Each read takes everything received since the last read, oldest first, following pages up to the cap; the rest is read next time.
- Throttling and temporary network or service errors are retried automatically up to 3 times.

## [0.3.0] - 2026-12-14

### Added
- Mailbox reconciliation: every listed email gets exactly one recorded outcome, and mismatches, stops or possible gaps turn the result red.

### Changed
- English is the default for the interface, server messages and console.
- README and IT guide split into English and Chinese files.

### Fixed
- Re-sent invoices with a differently written vendor or invoice number could produce a second PDF.
- Bank detail changes were missed for common wordings and in attachments.
- An emoji in the email body stopped every PDF for that email.
- "Sub Total" next to "Total" left the amount blank.

## [0.2.0] - 2026-12-14

### Added
- Chinese and English interface with a language switch.
- MIT license and bilingual README.

## [0.1.0] - 2026-12-14

### Added
- Local read-only AP email trial: classify invoices, quotes and work orders, split by invoice and build trial PDFs, with a local ledger and duplicate checks.

[0.5.0]: https://github.com/zeyongj/AP-AutoDownload/releases/tag/v0.5.0
