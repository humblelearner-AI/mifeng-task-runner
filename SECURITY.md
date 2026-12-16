# Security policy

This project automates a personal account on a personal iPhone. Treat device pairing data, session credentials, screenshots, logs, proxy certificates and captured traffic as sensitive.

## Before filing an issue

- Remove UDIDs, device names, account names, phone numbers, student IDs, school names, cookies, tokens and request signatures.
- Do not attach `config.toml`, `.jsonl`, PCAP, HAR, mitmproxy CA files, screenshots or full logs.
- Share the shortest reproducible snippet and the App/iOS version instead.

## Sensitive data that should stay local

- `User-id`, `User-tk`, `User-U`, `User-D`, `User-N`, `User-RC`, `User-ssn`
- `X-NR-SIGN`, `X-NR-TS`, cookies and Set-Cookie values
- mitmproxy CA private keys and `.mobileconfig` profiles
- Student-card/student-ID photos and any identity documents
- Device UDID and unredacted backup data

Report suspected vulnerabilities through the repository's private security reporting channel when available. If that channel is missing, open a minimal issue that describes the affected component without publishing exploit details or secrets.
