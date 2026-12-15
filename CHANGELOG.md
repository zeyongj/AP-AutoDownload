# Changelog

All notable changes to AP AutoDownload. Versions follow [Semantic Versioning](https://semver.org/). Before 1.0, the app has not been accepted against a real mailbox, so any minor version may change behaviour.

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
