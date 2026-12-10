# Use cases

```mermaid
flowchart LR
  V([Visitor])
  D([Donor])
  C([Charity])
  A([Administrator])

  V --> U1[View impact and open food]
  V --> U2[Register]
  V --> U3[Sign in]

  D --> U4[List food]
  D --> U5[Edit or delete donation]
  D --> U6[Withdraw food]
  D --> U7[View incoming requests]

  C --> U8[Search food]
  C --> U9[Request food]
  C --> U10[Track requests]

  A --> U11[Approve or reject]
  A --> U12[Confirm handover]
  A --> U13[Manage donations and users]
  A --> U14[View reports and export]
```

## UC1 Register

**Actor:** visitor. **Result:** a donor or charity account, signed in.

1. Choose donor or charity.
2. Enter name, email, phone, city and password (charities also a registration
   number).
3. The system validates and creates the account.

*Alternatives:* email already used, weak password or missing field → the message
appears beside the field. Administrator accounts cannot be registered.

## UC2 Sign in

**Actor:** any account. Enter email and password; the role's dashboard opens.
*Alternatives:* wrong details → one general message; too many failures → wait.

## UC3 List a donation

**Actor:** donor.

1. Choose *New donation*.
2. Enter food name, category, quantity, unit, donation and expiry dates,
   optionally a description and pickup address.
3. The donation is listed as **Available**.

*Alternatives:* expiry in the past, or quantity not a positive whole number →
rejected.

## UC4 Edit, delete or withdraw a donation

**Actor:** donor (administrators may withdraw and delete).

- Edit: only while it is not expired and has no pending, approved or completed
  request.
- Delete: only while it has no pending, approved or completed request.
- Withdraw: give a reason; status becomes **Expired** and pending requests are
  closed. Approved quantities stay reserved.

## UC5 Request food

**Actor:** charity. **Precondition:** donation open and unexpired.

1. Search or filter the available food.
2. Open a donation and enter a quantity and optional note.
3. The request is **Pending**.

*Alternatives:* more than available → rejected; already has a pending request for
it → rejected.

## UC6 Approve a request

**Actor:** administrator.

1. Open the pending requests.
2. Approve. The quantity is reserved, the donation becomes **Partially** or
   **Fully Requested**, and contact details become visible.
3. Other pending requests that can no longer be met are closed with a reason.

*Alternatives:* already decided, food expired, or not enough left → refused with
an explanation.

## UC7 Reject a request

**Actor:** administrator. Give a reason; the request is **Rejected** and the
available quantity does not change.

## UC8 Complete a handover

**Actor:** administrator. For an approved request, confirm collection. The request
is **Completed**; when everything is handed over the donation is **Completed**.

## UC9 Reports

**Actor:** administrator. View totals by status, category and week, approval and
timing figures and most active participants; download donations, requests or
users as CSV.

## Worked example

| Step | Available | Donation status |
| --- | --- | --- |
| Donor lists 30 meals | 30 | Available |
| Charity A requests 10, charity B requests 15 | 30 | Available |
| Administrator approves A | 20 | Partially Requested |
| Administrator approves B | 5 | Partially Requested |
| A and B collect | 5 | Partially Requested |
| A third request for 5 is approved | 0 | Fully Requested |
| It is collected | 0 | Completed |
