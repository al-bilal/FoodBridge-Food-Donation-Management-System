# Project overview

## Summary

FoodBridge is a food donation management system with three kinds of user. It
records who is offering what food, who has asked for it, what has been promised
and what has been handed over.

## Problem statement

Surplus food is perishable and time-critical. Coordinating it informally leads to
the same food being promised twice, expired food being offered, and no record of
what actually reached anyone. FoodBridge makes the quantity and state of every
donation explicit and enforces the rules in one place.

## Objectives

1. Record donations with category, quantity, unit and expiry date.
2. Let charities discover and request food.
3. Put every request through an approval step.
4. Keep quantities and statuses consistent automatically.
5. Report on activity and impact from real records.
6. Apply object-oriented programming to a realistic problem.

## Users

| Role | Wants to |
| --- | --- |
| Donor (individual, restaurant, grocery, hotel, caterer, bakery) | Give food away with little effort and know where it went |
| Charity (registered organisation) | Find suitable food and know when it can be collected |
| Administrator | Review requests, keep listings valid, report on the platform |

## Business rules

| Rule | Enforced in |
| --- | --- |
| A donor needs a name, email, phone and city; a charity also a registration number | `domain/users.py` |
| Quantity is a whole number from 1 to 10,000 | `FoodDonation.validate_quantity` |
| Expiry cannot be before the donation date, or already past, when listing | `FoodDonation.check_listing_dates` |
| Food can be requested only while it is open and unexpired | `FoodDonation.ensure_accepts_request` |
| A request cannot exceed the available quantity | `FoodDonation.ensure_can_allocate` |
| One pending request per charity per donation | `DonationManager.submit_request` |
| Only an approval reserves quantity; rejection reserves nothing | `FoodRequest.approve`, `.reject` |
| Pending → Approved or Rejected; Approved → Completed; no other changes | `FoodRequest.TRANSITIONS` |
| Pending requests that can no longer be met are closed automatically, with a reason | `FoodDonation.refresh_status` |
| A donation with a pending, approved or completed request cannot be edited or deleted; expired food cannot be edited | `FoodDonation.ensure_editable`, `.ensure_deletable` |
| Pickup and contact details are shared only after approval | `api/presenters.py` |
| Administrator accounts cannot be created by public registration | `User.SELF_REGISTRATION` |

## How a donation's status is decided

The status is computed from the requests and the date, never typed in by hand
(`FoodDonation.compute_status`):

```mermaid
stateDiagram-v2
  [*] --> Available
  Available --> PartiallyRequested: part approved
  Available --> FullyRequested: all approved
  PartiallyRequested --> FullyRequested: rest approved
  FullyRequested --> Completed: all handed over
  Available --> Expired: date passed or withdrawn
  PartiallyRequested --> Expired: date passed or withdrawn
```

Food already approved stays reserved when the rest expires.

## Scope

**Included:** registration and sign-in, the donation and request workflows,
role-specific dashboards, search and filtering, reports with CSV export,
responsive web interface, command-line tools.

**Not included:** email or SMS notifications, password reset by email,
verification of charity registration numbers with an authority, maps and delivery
routing, photo uploads, and more than one language.

## Known limitations

- Each request loads the whole data set to rebuild the object model. This keeps
  the design simple and correct, and suits a project of this size, but would need
  per-record queries for very large data.
- Writes are serialised (one at a time) to guarantee consistency.
- Sign-in throttling is kept in memory, so on serverless hosting it applies per
  server instance.
- Anyone can register as a charity; a real deployment should verify charities.
