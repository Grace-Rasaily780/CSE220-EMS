# Non-Functional Requirements Specification

| Field | Value |
|---|---|
| Document ID | DOC-01-NFR |
| Version | V-1.0 |
| Project | Event Management & Ticketing System (EMS) |
| Author | Grace Rasaily |
| Stakeholder | Product Owner: Maya Shrestha, Horizon Events |
| Reviewed By | Siddhartha Kohar |
| Approved By | Maya Shrestha (Client, Horizon Events) |
| Created On | 2026-12-14 |
| Last Updated | 2026-12-14 |
| Status | Draft |
| Change Description | Initial baseline, NFR-01 to NFR-08 |

## Version history

| Version | Date | Author | Change |
|---|---|---|---|
| V-1.0 | 2026-12-14 | Grace Rasaily | Initial baseline |

## Requirements

| ID | Category | Measurable target |
|---|---|---|
| NFR-01 | Performance | Catalog and search queries return within 2.0 seconds under normal load; QR gate validation responds within 1.5 seconds. |
| NFR-02 | Concurrency and integrity | Atomic database transactions/locking guarantee zero overselling when users buy the last ticket simultaneously. |
| NFR-03 | Security | Passwords hashed with bcrypt or Argon2; traffic over HTTPS (TLS 1.2+); payment credentials never stored in plain text. |
| NFR-04 | Availability | Target 99.5% uptime, with priority stability during ticket launches and venue check-in. |
| NFR-05 | Usability and responsiveness | All user views, especially e-ticket display and QR scanning, are responsive without horizontal scrolling. |
| NFR-06 | Backup and recovery | Automated daily database backups, 30-day retention, Recovery Point Objective of 24 hours. |
| NFR-07 | Maintainability | Separation of presentation, business logic and data access; Git branching and pull request workflow. |
| NFR-08 | Compatibility | Latest two major versions of Chrome, Firefox, Safari and Edge on Windows, macOS, Android and iOS. |
