# Functional Requirements Specification

| Field | Value |
|---|---|
| Document ID | DOC-01-FR |
| Version | V-1.1 |
| Project | Event Management & Ticketing System (EMS) |
| Author | Grace Rasaily |
| Stakeholder | Product Owner: Maya Shrestha, Horizon Events |
| Reviewed By | Siddhartha Kohar |
| Approved By | Maya Shrestha (Client, Horizon Events) |
| Created On | 2026-12-14 |
| Last Updated | 2026-12-14 |
| Status | Draft |
| Change Description | Added FR-17 (CR-01) and FR-18 (CR-02) |

## Version history

| Version | Date | Author | Change |
|---|---|---|---|
| V-1.0 | 2026-12-14 | Grace Rasaily | Initial baseline |
| V-1.1 | 2026-12-14 | Grace Rasaily | Promo codes (FR-17) and waitlist (FR-18) |

## Requirements

| ID | Story | Requirement | Priority | Sprint |
|---|---|---|---|---|
| FR-01 | US-01 | The system shall allow users to register with a unique email address and password, and require email verification before activating the account. | High | SP-1 |
| FR-02 | US-01 | The system shall enforce Role-Based Access Control restricting Organizer, Gate Staff and Admin dashboards to authorized roles only. | High | SP-1 |
| FR-03 | US-02 | The system shall provide a secure password-reset workflow using time-limited reset tokens sent to the user's registered email. | Medium | SP-1 |
| FR-04 | US-03 | The system shall allow Administrators to approve, reject or suspend Organizer accounts and moderate or unpublish policy-violating events. | High | SP-1 |
| FR-05 | US-04 | The system shall allow Organizers to create and edit events with title, description, category, venue, start/end date-time, banner image and total capacity. | High | SP-1 |
| FR-06 | US-04 | The system shall support the event statuses Draft, Published, Cancelled and Completed; only Published events shall appear in public search. | High | SP-1 |
| FR-07 | US-05 | The system shall allow Organizers to define multiple ticket tiers per event with distinct prices, quantity caps and sales start/end dates. | High | SP-1 |
| FR-08 | US-06 | The system shall allow visitors and logged-in users to search events by title or venue and filter by category, date range and price range (including Free). | High | SP-1 |
| FR-09 | US-06 | The system shall display real-time remaining ticket counts per tier on each event page and label depleted tiers as Sold Out. | High | SP-1 |
| FR-10 | US-07 | The system shall allow attendees to select up to 10 tickets per transaction and lock the selected inventory for 10 minutes during checkout. | High | SP-2 |
| FR-11 | US-08 | The system shall integrate with a simulated payment gateway (card/digital wallet) and handle both payment success and failure. | High | SP-2 |
| FR-12 | US-08 | Upon successful payment, the system shall generate a unique Booking ID and a downloadable PDF/web E-Ticket with a unique QR code for each ticket. | High | SP-2 |
| FR-13 | US-09 | The system shall allow Gate Staff to validate tickets by QR scan or manual Ticket ID entry, showing Valid (Checked In), Already Used (with timestamp) or Invalid/Cancelled. | High | SP-2 |
| FR-14 | US-10 | The system shall send automated email notifications for account verification, booking confirmation (with e-ticket), 24-hour reminders and event cancellations. | Medium | SP-2 |
| FR-15 | US-11 | The system shall allow attendees to cancel bookings up to 48 hours before event start to trigger a refund request; later cancellations are blocked unless the organizer cancels the event. | Medium | SP-2 |
| FR-16 | US-12 | The system shall provide an Organizer/Admin dashboard showing tickets sold, remaining inventory, gross revenue and live check-in counts, with CSV/Excel export. | Medium | SP-2 |
| FR-17 | US-13 | The system shall allow Organizers to create percentage-based promo codes with an expiration date and maximum usage limit, validated at checkout. | Low | SP-2 |
| FR-18 | US-14 | When an event reaches 0 remaining tickets, the system shall allow attendees to join a waitlist and notify waitlisted users in FIFO order if tickets are released. | Low | SP-2 |
