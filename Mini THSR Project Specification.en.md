---
title: Database Systems Final Project — Mini THSR High-Speed Rail Booking System
---

# Database Systems Final Project: Mini THSR High-Speed Rail Booking System

## 1. Project Overview

Working in groups, implement a simplified high-speed rail booking system that allows users to search trains, book tickets, look up bookings, and cancel bookings. The system must ensure that seats are sold correctly.

The project focuses on three areas:

1. **Database design:** Use an ERD and normalization to design tables for stations, trains, seats, and bookings. Ensure data integrity using primary keys, foreign keys, and CHECK constraints.
2. **Travel-segment conflict detection:** The same seat must not be sold twice for overlapping travel segments; adjoining segments may reuse the same seat.
3. **Transactions and concurrency control:** Concurrent bookings must not oversell or allocate the same seat twice. Multi-ticket bookings must succeed or fail as a whole.

The project **does not require** authentication or authorization, payment, QR codes, email, third-party APIs, cloud deployment, or visual interface enhancements. Implementing these earns no additional credit.

## 2. Basic Features

For basic features, each booking contains exactly one ticket, with a seat assigned automatically by the system. Complete definitions of terms such as train and seat appear in Appendix B.

**Users:** This project does not implement login. The teaching assistants (TAs) provide `users.csv`. The frontend switches the “current user” through a dropdown. Booking, booking lookup, and cancellation requests must include that user's `user_id`.

| ID | Feature | Acceptance Criteria |
| --- | --- | --- |
| B1 | Station list | Return all stations and their order. |
| B2 | Train search | Given a date, origin, and destination, return services operating that day that stop at both stations in the requested order. Include departure and arrival times and remaining seats for the segment, even when no seats remain. Sort by departure time. |
| B3 | Seat availability | Given a train, date, origin, and destination, return seats not occupied by valid tickets anywhere along the entire travel segment. |
| B4 | Create booking | Given a user, train, date, and origin–destination segment, assign any available seat and return the booking ID and seat. |
| B5 | Booking lookup | Return all bookings, including cancelled bookings, and their statuses for a `user_id`; support looking up an individual booking by booking ID. |
| B6 | Cancel booking | After cancellation, change the status to cancelled and immediately make the seat available for sale again on that segment. |

**Segment-based seat sales:** The same seat on the same train service may be sold to different passengers if their travel segments do not overlap. A passenger may board at the same station where the previous passenger gets off. For example, if a seat on a southbound train has already been sold for Taipei → Taichung:

- Banqiao → Hsinchu: overlaps; cannot be sold.
- Hsinchu → Zuoying: overlaps between Hsinchu and Taichung; cannot be sold.
- Taichung → Zuoying: adjoining but non-overlapping; may be sold.

**Preventing overselling:** Concurrent booking requests must still obey segment-based seat sales rules. The same seat on the same dated train service must not be assigned to valid bookings with overlapping segments. For example, if only one seat remains for a segment and multiple requests arrive simultaneously, at most one may succeed. Failed requests must leave no valid booking or seat reservation behind.

## 3. Advanced Features

Advanced features allow users to purchase 1–5 tickets in a single booking and specify seating requirements depending on the booking. For a single ticket, the user may request a window or aisle seat. For two or more tickets, the user may request consecutive seats in the same row. Seat preferences and adjacency requirements do not occur together in a single booking. All allocations must obey segment-based seat sales rules.

| ID | Feature | Acceptance Criteria |
| --- | --- | --- |
| A1 | Multi-ticket atomicity | A booking contains N tickets, where 1 ≤ N ≤ 5. If fewer than N seats remain, the entire booking fails. |
| A2 | Concurrent multi-ticket bookings | When four seats remain for a segment and two simultaneous bookings each request three tickets, exactly one succeeds. The failed request leaves no seats reserved. |
| A3 | Seat preference (one ticket only) | A single ticket may specify `window` or `aisle`. If a matching seat is available, it must be assigned; otherwise, return failure. |
| A4 | Adjacent seats (two or more tickets) | Bookings of 2–5 tickets may set `adjacent` to `true`. If there are too few available seats, or enough seats exist but no consecutive group can be found, return failure; see Appendix C for error codes. Any qualifying group may be assigned when multiple groups exist. Without this requirement, any available seats may be assigned. |

**Definitions of preferences and adjacency**

- Window seats: A and E. Aisle seats: C and D. B is a middle seat.
- Adjacent means consecutive seat letters in the same row and carriage. The aisle does not break adjacency: C and D count as adjacent.

## 4. Technical Requirements

The TAs provide a frontend template, API specification, and initial project data. Each group designs and implements the backend and database and may modify the frontend as needed. All requirements in this section are mandatory; violations are handled under Section 7.

### Architecture

| Component | Provided by TAs | Group Responsibilities |
| --- | --- | --- |
| Frontend | Working template with search, booking, booking history, and other pages | Connect it to your backend; modify or add pages as needed, such as advanced seat preference controls. |
| Backend | API specification: endpoints, request and response formats, and status-code semantics | Implement every endpoint and error handling according to the specification. |
| Database | Stations, train timetable, and user list | Schema, constraints, indexes, transactions and locking, and seat allocation logic. |

Regardless of frontend modifications, the backend API must comply with the TA specification. Automated tests call the API directly; required functionality must not depend on specific frontend behavior.

### Frontend

- Use primarily HTML, CSS, and JavaScript. Libraries that can be included directly, such as Bootstrap and jQuery, are allowed.
- Visual appearance is not graded, but all implemented features must be operable through the interface.
- Groups may modify the provided template to meet functional needs, but must not change the API specification.

### Backend

Only the following three backend languages are permitted. Each group must explain its chosen language and related technologies in the interim report.

| Language | Allowed Lightweight Frameworks | Database Drivers |
| --- | --- | --- |
| Python | Flask, FastAPI, or no framework | psycopg (PostgreSQL), PyMySQL (MySQL) |
| PHP | No framework | PDO |
| JavaScript (Node.js) | Express or no framework | pg, mysql2 |

- Service address: The backend API must be available at `http://localhost:8000`, with all endpoints directly under the root path, such as `GET http://localhost:8000/users`. Automated tests use this address.
- ORMs are prohibited, including SQLAlchemy ORM, Django ORM, Laravel Eloquent, Sequelize, and Prisma.
- Tools that automatically generate CRUD operations, database administration interfaces, or table structures are prohibited. Groups must design and implement database operations themselves.
- All data access must execute handwritten SQL through a database driver. External input must be handled using parameterized queries.
- Transaction start, commit, and rollback must be explicitly controlled by the program. Where concurrent access needs handling, groups must also design and implement locking, for example using `SELECT ... FOR UPDATE`.

### Database

- Any transactional relational database is allowed, such as PostgreSQL or MySQL with InnoDB. Explain the choice in the interim report.
- MySQL must be version 8.0.16 or later for CHECK constraints to take effect.
- All booking data must persist across service restarts.

## 5. Important Dates and Groups

The project has two submission stages. Groups consist of 3–4 members. All deadlines use the Asia/Taipei time zone.

| Stage | Deadline | Deliverable |
| --- | --- | --- |
| Group registration | 2026/10/22 23:59 | Member list and group leader's student ID and name |
| Stage 1: Interim design report | 2026/11/12 23:59 | Interim report PDF |
| Stage 2: Final deliverable | 2026/12/13 23:59 (tentative) | Source code ZIP |
| Final demo and defense | Class time during finals week; order to be announced | Live demonstration, questions, and live code modification |

- Each group has 3–4 members. If the group is understaffed or a member withdraws from the course, notify the TAs within one week so they can make adjustments.
- Late submissions receive zero credit.

## 6. Interim Report (100%)

Each group submits one interim report, limited to **four pages excluding references**. The interim assessment evaluates the design; completed code is not required.

1. **Entity Relationship Diagram (40%):** Identify entities, attributes, primary keys (PK), foreign keys (FK), and cardinalities (1:1, 1:N, N:M). Briefly explain what each entity represents.
2. **Normalization explanation (50%):** Select two tables and explain how an unnormalized design is progressively transformed into 1NF, 2NF, and 3NF. Identify the partial dependencies and transitive dependencies eliminated. If denormalization is deliberately retained, explain why.
3. **Database selection and rationale (10%):** State the chosen database and backend language and explain the reasons, such as transaction and locking support, default isolation level, and team familiarity.

## 7. Submission Format and Violations

Incorrect submission format incurs a 10-point deduction. Prohibited submission contents and services that cannot start are handled as shown below.

**Stage 1 (interim):** The group leader uploads one PDF named `DB_Final_P1_Group<group-number>.pdf`, for example `DB_Final_P1_Group07.pdf`.

**Stage 2 (final):**

1. Upload source code to E3 as `DB_Final_Group<group-number>.zip`.
2. The source-code root must contain:
   1. `README.md`: startup instructions and environment requirements.
   2. `schema/schema.sql`: table-creation DDL, including constraints and indexes. The TA template provides the `users` table as an example. Groups must design the other tables and write them in this file, which the initialization program executes at service startup.
   3. `data/`: the program must read the TA-provided CSVs (`stations.csv`, `timetable.csv`, `users.csv`) from this directory. **Leave the directory empty in the submission.**
   4. `docker-compose.yml`: on a fresh environment, a single command must start the database, backend, and frontend and import all data from `data/`.

**TA evaluation procedure:** The TAs download each group's code, place test CSVs with the **same filenames** in `data/`, and run `docker compose up`. All data must already be imported when the services start, without manual steps. Test stations, trains, and users may differ from the public data. Do not hard-code data in code or SQL.

The TAs reset data by running `docker compose down -v` and restarting. Ensure that this workflow works correctly.

| Violation | Consequence |
| --- | --- |
| Incorrect filename or report format | Deduct 10 points |
| Source submission includes large datasets, `node_modules`, virtual environments, or database backups | Deduct 10 points |
| Cannot start using the README | One correction is allowed within 48 hours of TA notification; functional-test credit is multiplied by 0.8. If it still cannot start, functional tests receive zero. |
| Hard-coded responses tailored to tests or an in-memory simulation of the database | Zero credit for functional tests |
| Plagiarism of another group's code or report | Zero credit for the entire project |

## 8. Final Demo, Defense, and Live Code Modification

Each group has approximately 30 minutes onsite. All operations use the group's frontend; presentation slides are not required.

| Activity | Duration | Content |
| --- | --- | --- |
| Scripted tests | Approximately 1 minute | Verify basic and advanced features using scripts. |
| Questions | Approximately 20 minutes | Topics include schema, constraints, transactions and locking, and index choices; questions are not limited to a member's assigned work. |
| Live code modification | Approximately 20 minutes | Draw a question from a question bank, modify the schema or backend onsite, and pass TA testing through the frontend. Permitted tools will be announced separately. |

- Questions and live coding are conducted as a group; TAs may designate a particular member to answer.
- Absent members receive zero for questions and live code modification.

## 9. Grading (100% of the Project Grade)

| Stage | Item | Weight | Assessment Basis | Assessed Unit |
| --- | --- | --- | --- | --- |
| Interim | Interim report | 15% | Section 6 | Group |
| Final | Basic feature tests | 20% | Public and hidden tests for B1–B6 | Group |
| Final | Advanced feature tests | 15% | Public and hidden tests for A1–A4 | Group |
| Final | Questions | 30% | Understanding of design rationale and code | Group |
| Final | Live code modification | 20% | Passing tests within the allotted time | Group |
| Final | Within-group peer assessment (optional) | (5%) | Other members' assessment of the member's contribution | Individual |

Basic and advanced functional tests are scored by the proportion of cases passed.

## 10. Academic Integrity and Specification Updates

- Groups must work independently. Discussing concepts is allowed; exchanging code or report content is not. Cite external code sources in the README.
- Rules for AI tools will be announced separately. Regardless of whether AI is used, members must be able to explain their submitted code during questions and live coding.
- Raise specification questions in the course discussion forum or message the TAs privately. Significant changes will be announced.

## Appendices

### A. Data File Formats

The TAs provide three CSV files. These files are **unnormalized**. Each group must design its schema and write import scripts. Decomposing these tables is the subject of the normalization explanation in the interim report. The following are format examples; the official dataset will be released separately.

`stations.csv`: station code, name, and southbound order.

```csv
station_id,name,seq
TPE,Taipei,1
BAQ,Banqiao,2
TYN,Taoyuan,3
HSZ,Hsinchu,4
TXG,Taichung,5
CYI,Chiayi,6
TNN,Tainan,7
ZUY,Zuoying,8
```

`timetable.csv`: one row per train number, with one column per station.

```csv
train_no,direction,days,cars,TPE,BAQ,TYN,HSZ,TXG,CYI,TNN,ZUY
0601,S,1234567,2,06:30,06:38,06:55,07:05,07:30,,,08:20
0603,S,12345,1,07:00,,07:20,,07:58,,08:40,08:55
0602,N,1234567,2,08:20,08:12,,,07:30,06:55,06:35,06:20
.
.
.
```

- `direction`: S means southbound; N means northbound. Station columns always appear in southbound order. For northbound trains, times increase from right to left.
- `days`: operating weekdays, where 1–7 mean Monday–Sunday. For example, `1234567` means daily and `12345` means weekdays only.
- `cars`: number of carriages.
- Station columns: departure time at that station, except that the final station gives the arrival time. An empty cell means the train does not stop there.

`users.csv`: user list for the frontend dropdown.

```csv
user_id,name,phone
U001,Tina,0912000001
U002,Sam,0912000002
U003,Kevin,0912000003
U004,Amy,0912000004
U005,Jason,0912000005
```

**Seat rules:** Each carriage has rows 1–4. Each row is laid out A B C | aisle | D E, giving 20 seats per carriage. No separate seat dataset is provided; groups must generate seats using these rules.

```text
         /---------------------\
         |      Carriage       |
         |                     |
         | A   B   C  | D   E  |
 --------|------------|--------|
 1       |  □   □   □ | □   □  |
 2       |  □   □   □ | □   □  |
 3       |  □   □   □ | □   □  |
 4       |  □   □   □ | □   □  |
         |            |        |
          \---------------------/

                      |
                      └─ Aisle
```

**Operating period:** 2026/12/01–2027/01/31.

### B. Definitions

| Term | Definition |
| --- | --- |
| Train | A train number in the timetable, including its direction, operating weekdays, carriage count, and times at each stop. |
| Stop sequence number | The order in which a train serves its stops in its travel direction, starting at 1. Travel segments are expressed using this order. |
| Seat ID | “Carriage-row and letter”; for example, `3-4A` means carriage 3, row 4, seat A. |
| Booking | One user's reservation containing 1–5 tickets. All tickets in a booking share the same train, date, and origin–destination segment. Cancellation applies to the whole booking. |
| Ticket | One ticket corresponds to one seat. |

Dates use `YYYY-MM-DD`; times use `HH:MM`. This project does not include services crossing midnight.

### C. API Endpoint Overview

The official API contract released by the TAs takes precedence. Unless otherwise stated, successful responses return HTTP 200 and JSON.

| Method | Path | Input | Responsibility |
| --- | --- | --- | --- |
| GET | /users | None | Retrieve users for selecting the current user. |
| GET | /stations | None | Retrieve stations. |
| GET | /schedules | Date, origin, destination; optional departure-time range | Search matching train services and times. |
| GET | /seats | Train identifier, date, origin, destination | Retrieve available seats for a travel segment. |
| POST | /bookings | User, train, date, origin, destination, ticket count; optional preference or adjacency | Create a booking and automatically assign seats. |
| GET | /bookings | Required user; optional booking ID | Retrieve all of a user's bookings or a specified booking. |
| POST | /bookings/{booking_id}/cancel | Booking ID in path, user in body | Verify ownership and cancel the entire booking. |

**1. Retrieve users**

| Item | Details |
| --- | --- |
| Method and path | GET /users |
| Request parameters | None |
| Response format | List of user objects |
| Fields per object | user_id, name |
| Behavior | Return all users |

Example response:

```json
[
  {
    "user_id": "U001",
    "name": "Tina"
  },
  {
    "user_id": "U002",
    "name": "Sam"
  }
]
```

**2. Retrieve stations**

| Item | Details |
| --- | --- |
| Method and path | GET /stations |
| Request parameters | None |
| Response format | List of station objects |
| Fields per object | station_id, name |
| Behavior | Return all stations, always ordered north to south |

**3. Search trains**

| Item | Details |
| --- | --- |
| Method and path | GET /schedules |
| Response format | See example response |
| Sorting | Ascending departure time at the requested origin; break ties by train number |
| No matching results | Return an empty list, including dates outside the operating period |

Request parameters:

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| date | String | Yes | Travel date |
| from_station_id | String | Yes | Origin |
| to_station_id | String | Yes | Destination |
| departure_time_from | String | No | Earliest departure time, inclusive |
| departure_time_to | String | No | Latest departure time, inclusive |

Example:

```http
GET /schedules?date=2026-12-07&from_station_id=TPE&to_station_id=TXG&departure_time_from=06:00&departure_time_to=09:00
```

Example response:

```json
[
  {
    "train_no": "0601",
    "date": "2026-12-07",
    "departure_time": "06:30",
    "arrival_time": "07:30",
    "remain_seats": 10
  }
]
```

Rules:

- The service must operate on the requested date and stop at the origin and destination in that order.
- Departure-time filters use the time at the requested origin, not the train's initial station.
- Omitting a time bound leaves that side unrestricted.
- Invalid date or time formats, nonexistent stations, or identical origin and destination return 422.

**4. Retrieve available seats**

| Item | Details |
| --- | --- |
| Method and path | GET /seats |
| Response | Available seat count and list of available seats |
| Sorting | By carriage, row, and seat letter |
| No available seats | Return count 0 and an empty seat list |

Request parameters:

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| train_no | String | Yes | Train service identifier |
| date | String | Yes | Travel date |
| from_station_id | String | Yes | Origin |
| to_station_id | String | Yes | Destination |

Example:

```http
GET /seats?train_no=0601&date=2026-12-07&from_station_id=TPE&to_station_id=TXG
```

Example response:

```json
{
  "available_seat_count": 2,
  "seats": [
    {
      "seat_id": "2-3A",
      "car_no": 2,
      "row_no": 3,
      "seat_letter": "A"
    },
    {
      "seat_id": "2-3B",
      "car_no": 2,
      "row_no": 3,
      "seat_letter": "B"
    }
  ]
}
```

Rules:

- Returned seats must be available throughout the entire travel segment.
- A nonexistent service, including a train not operating on the requested date, returns 404.
- Nonexistent origin or destination, stations not served, or an invalid station order return 422.

**5. Create booking**

| Item | Details |
| --- | --- |
| Method and path | POST /bookings |
| Request format | JSON |
| Response | Booking object shown below |
| Success status | 200 |

Request fields:

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| user_id | String | Yes | User making the booking |
| train_no | String | Yes | Train service identifier |
| date | String | Yes | Travel date |
| from_station_id | String | Yes | Origin |
| to_station_id | String | Yes | Destination |
| seat_count | Integer | Yes | 1 for the basic version; 1–5 for the advanced version |
| preference | String or null | No | `window` or `aisle`; **single-ticket bookings only** |
| adjacent | Boolean | No | `true` requests adjacent seats; only applicable to two or more tickets. Defaults to `false` when omitted. |

Example request:

```json
{
  "user_id": "U001",
  "train_no": "0601",
  "date": "2026-12-07",
  "from_station_id": "TPE",
  "to_station_id": "TXG",
  "seat_count": 1,
  "preference": null
}
```

Rules:

- When `preference` is specified, assign matching seats. When `adjacent` is `true`, assign consecutive seats in the same carriage and row. With neither requirement, any available seats may be assigned.
- Missing required fields, a nonexistent user, nonexistent origin or destination, stations not served, or an invalid station order return 422.
- An out-of-range `seat_count`, or a `preference` other than `window`, `aisle`, or `null`, returns 422.
- A `seat_count` greater than 1 with a preference, or a `seat_count` of 1 with `adjacent: true`, returns 422.
- A nonexistent service, including a train not operating on the requested date, returns 404.
- Evaluate seat conditions in this order: insufficient total available seats returns `409 NO_SEAT`; sufficient total seats but no matching preference returns `409 NO_PREFERENCE`; sufficient total seats but no qualifying adjacent group returns `409 NO_ADJACENT_SEATS`.
- Allocations must obey segment-based seat sales rules. Each group must design and explain its transaction and concurrency handling.

**Shared booking response format**

Creation and cancellation return the following booking object. Booking queries return a list of these objects.

```json
{
  "booking_id": "B001",
  "user_id": "U001",
  "train_no": "0601",
  "date": "2026-12-07",
  "from_station_id": "TPE",
  "to_station_id": "TXG",
  "departure_time": "06:30",
  "arrival_time": "07:30",
  "seat_count": 1,
  "seats": [
    {
      "seat_id": "2-3A",
      "car_no": 2,
      "row_no": 3,
      "seat_letter": "A"
    }
  ],
  "preference": "window",
  "preference_met": true,
  "adjacent_met": null,
  "status": "confirmed"
}
```

Field descriptions:

- `booking_id`: a unique string whose format is chosen by the group.
- `status`: either `confirmed` or `cancelled`.
- `preference_met`: `null` when no preference was specified; `true` when specified and satisfied.
- `adjacent_met`: `null` when adjacency was not requested; `true` when requested and satisfied.

**6. Retrieve a user's bookings**

| Item | Details |
| --- | --- |
| Method and path | GET /bookings |
| Response format | List of complete booking objects |
| Booking ID omitted | Return all of the user's bookings, including cancelled bookings |
| Booking ID specified | Return only a booking matching both user and booking ID, at most one |
| No matching results | Return an empty list |

Request parameters:

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| user_id | String | Yes | User whose bookings are requested |
| booking_id | String | No | Restrict the query to a particular booking |

Examples:

```http
GET /bookings?user_id=U001
GET /bookings?user_id=U001&booking_id=B001
```

Rules:

- Missing `user_id` or a nonexistent user returns 422.
- A nonexistent booking, or one not belonging to the specified user, returns 200 with an empty list.
- Both query forms return lists. There is no separate endpoint for querying by `booking_id` alone.

**7. Cancel booking**

| Item | Details |
| --- | --- |
| Method and path | POST /bookings/{booking_id}/cancel |
| Path parameter | booking_id |
| Request format | JSON with required user_id |
| Success status | 200 |
| Success response | Complete booking object with status changed to cancelled |
| Cancellation scope | Entire booking and all its tickets |

Example request:

```http
POST /bookings/B001/cancel
```

```json
{
  "user_id": "U001"
}
```

Rules:

- After successful cancellation, the previously occupied travel segment becomes available for booking again.
- Multi-ticket bookings must be cancelled in full; partial cancellation is not allowed.
- Retain the booking and originally assigned seats for historical lookup after cancellation, but those seats are no longer occupied by that booking.

**Shared error response**

```json
{
  "error": {
    "code": "NO_SEAT",
    "message": "Not enough seats are available for the specified segment"
  }
}
```

| Status | error.code | Meaning |
| --- | --- | --- |
| 400 | INVALID_JSON | Request JSON cannot be parsed |
| 422 | INVALID_PARAMETER | Missing required parameters, invalid formats, or invalid parameter combinations |
| 404 | NOT_FOUND | Service does not exist, or cancellation cannot find a booking belonging to the user |
| 409 | NO_SEAT | Total available seats are fewer than the requested ticket count |
| 409 | ALREADY_CANCELLED | The owning user attempts to cancel the same booking again |
| 409 | NO_PREFERENCE | The requested seat preference cannot be satisfied |
| 409 | NO_ADJACENT_SEATS | `adjacent` is `true` and enough seats are available in total, but no adjacent group meets the requested count |

TA tests should check the status code and `error.code`. The `message` text may be customized.
