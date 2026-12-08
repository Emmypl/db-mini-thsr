# Database constraint checks

Run from the repository root against a test PostgreSQL 17 database:

```sh
psql "$TEST_DATABASE_URL" -X -f tests/schema_constraints.sql
```

The script creates an isolated schema inside a transaction, loads the current DDL, verifies valid records and 25 expected constraint rejections, and rolls everything back. It does not modify public tables. It exits on the first unexpected result. An existing schema named thsr_constraint_test causes a safe failure rather than deletion.

For the local test container, copy the SQL files to a fresh temporary directory in the container, preserving the tests/ and schema/ layout, and run psql with -f pointing to tests/schema_constraints.sql. The relative include loads schema/schema.sql.

Coverage includes foreign keys, seat coordinates, operating dates, timetable precision, journey order, matching trains, option compatibility and cancellation state. This is not a booking API or concurrency test. Ticket count, actual seat availability, operating weekdays and adjacency allocation still require importer/backend tests.

## CSV import integration tests

With backend dependencies installed, set TEST_DATABASE_URL to a disposable PostgreSQL 17 database and run from the repository root:

```sh
python -m unittest discover -s tests -p test_import.py -v
```

Each test creates a uniquely named schema and removes only that schema afterwards. Coverage includes public CSVs, custom station IDs and reordered headers, northbound stop order, leading zeros, weekday and weekend dates, seat generation, empty precreated schemas, rollback and retry after malformed inputs, preservation of orders on restart, safe rejection of legacy data and simultaneous initializers. The connection needs permission to create schemas. Without TEST_DATABASE_URL these integration tests are skipped, not passed.

## Station API tests

With TEST_DATABASE_URL set as above, run all Python integration tests:

```sh
python -m unittest discover -s tests -p 'test_*.py' -v
```

The station tests call the real Flask route, service and SQL repository against an isolated PostgreSQL schema. They verify HTTP 200, JSON fields, empty results, custom station IDs, Unicode names, north-to-south sorting and fresh reads without login. They do not exercise Nginx or browser rendering.

## Schedule API tests

`test_schedules.py` adds eight integration tests for response fields and sorting, both directions and skipped stops, dates without runs, inclusive time bounds at the requested station, parameter errors, overlapping versus adjoining intervals, sold-out trains and whole-journey availability, and exclusion of cancelled or unrelated bookings. Use the all-tests command above, or select `-p test_schedules.py` to run only these cases. The suite uses test ticket records directly; booking creation/concurrency is not tested by these cases.

## Seat availability API tests

`test_seats.py` adds seven PostgreSQL integration tests for `GET /seats`: exact seat fields and numeric ordering, overlapping and adjoining journeys, whole-journey availability and sold-out responses, cancelled tickets, other dates/trains, northbound journeys, skipped stops, 404 for absent runs, and 422 for invalid parameters. Run the all-tests command above, or select `-p test_seats.py`. These are read-only availability checks; they do not reserve seats or test concurrent booking creation.

Example request (use a train and station IDs present in your imported CSV files):

```sh
curl 'http://localhost:8000/seats?train_no=0601&date=2026-12-07&from_station_id=TPE&to_station_id=TXG'
```

The response contains `available_seat_count` and `seats`, each with `seat_id` (for example `2-3A`), `car_no`, `row_no`, and `seat_letter`. Availability is a snapshot, not a guarantee that a later booking will succeed.

## Booking creation tests

`test_bookings.py` tests `POST /bookings` against PostgreSQL, including the response contract, input errors, segment reuse, cancellation-state handling, date/train isolation, preferences, adjacency across the aisle, and atomic multi-ticket allocation. Two concurrent HTTP requests use separate connections: one seat/two single-ticket orders and four seats/two three-ticket orders must each produce exactly one success. A database trigger deliberately rejects the second ticket to verify rollback of both the booking and the first ticket.

Run all integration tests with the command above, or select `-p test_bookings.py`. Booking creation supports 1–5 tickets, single-ticket `window`/`aisle` preference, and multi-ticket `adjacent: true`. History and cancellation are covered separately below.

### Booking transaction design

Creation explicitly uses READ COMMITTED and locks the `train_runs` row for the train/date with `SELECT ... FOR UPDATE`. Availability is queried in a subsequent SQL statement after the lock is acquired, so a waiting request sees tickets committed by the preceding request. Allocation, the order, and all tickets belong to one transaction; success is returned only after commit. Requests for different runs lock different rows. Requests for the same run serialize, including those for disjoint journey segments: a deliberate simplicity/throughput tradeoff.

All future booking writers and cancellation must follow the same run-lock protocol. Direct SQL inserts can bypass this application-level protection; the schema alone does not prevent overlapping tickets. Availability reads do not reserve a seat.

## Booking history tests

`test_booking_history.py` tests `GET /bookings?user_id=...` and optional `booking_id`. Responses are always arrays, include cancelled orders and their original tickets, and are restricted to the requested user. Unknown users return 422; missing, malformed, or differently owned booking IDs return an empty list. Orders are sorted newest first, with booking ID as a tie-breaker; seats are ordered by car, row and letter.

The five history tests verify equality with the creation response, multiple and cancelled orders, owner filtering, invalid users, missing IDs, multi-ticket options and northbound times. Run them with `-p test_booking_history.py` or use the full suite above.

In the frontend, select a user on Booking Overview and click Search Bookings. Leave the booking ID blank for all orders, or enter an ID to find one. View Details opens a page that fetches the same API with both identifiers. Use Cancel Booking on the details page to cancel the entire order.

## Cancellation tests

`test_cancellation.py` covers whole-order cancellation, seat reuse, preserved tickets and history, owner checks, invalid requests, repeated cancellation, database-failure rollback, simultaneous cancellations, and booking racing cancellation. Run the full suite or select `-p test_cancellation.py`.

`POST /bookings/{booking_id}/cancel` accepts JSON `{ "user_id": "U001" }`. It locks the train/date before rechecking the owner and status, then updates the order in one transaction. Missing or differently owned orders return 404; repeated cancellation returns 409 `ALREADY_CANCELLED`. The returned object uses the same format as creation and history. No tickets are deleted.
