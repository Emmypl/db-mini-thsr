# Mini THSR – High-Speed Rail Booking System
 
Final project for Database Systems. A simplified THSR booking system: search trains, book seats, view and cancel bookings, with correct seat sales under concurrent requests.
 
| Layer | Technology |
| --- | --- |
| Backend | Python 3.12, Flask, psycopg 3 (no ORM; all SQL is hand-written and parameterized) |
| Database | PostgreSQL 17 |
| Frontend | HTML / CSS / JavaScript, served by Nginx |
| Runtime | Docker Compose |
 
## Requirements
 
- Docker Desktop, or Docker Engine with Docker Compose v2 (the `docker compose` command must work)
- Free ports: `8080` (frontend), `8000` (backend API), `5432` (PostgreSQL)
- Nothing else needs to be installed (no Python, PostgreSQL or Node.js on the host)
- **No `.env` file is needed.** Every setting has a default. A `.env` file is optional and only overrides them (see `.env.example`).
 
## Quick start
 
1. Put `stations.csv`, `timetable.csv` and `users.csv` into the `data/` folder.
2. From the project root, run:
 
```bash
docker compose up --build
```
 
3. When the log shows `database initialized` and Flask has started, open:
   - Frontend: <http://localhost:8080>
   - Backend API: <http://localhost:8000> (for example <http://localhost:8000/stations>)
 
No manual step is needed after `docker compose up`: the schema is created and all CSV data is imported automatically.
 
### Stop and reset
 
```bash
docker compose down        # stop; the database volume (and all bookings) is kept
docker compose down -v     # stop and DELETE the database volume
docker compose up --build  # start again; schema and CSVs are re-imported from scratch
```
 
Bookings survive a normal restart (`down` without `-v`), because PostgreSQL data lives in a Docker volume.
Initialization runs only when the database is empty. After changing `schema/schema.sql` or any CSV, run `docker compose down -v` first.
 
## Services
 
| Service | Role |
| --- | --- |
| `db` | PostgreSQL 17 |
| `db-init` | One-off job: runs `schema/schema.sql`, imports the CSVs, generates runs and seats, then exits |
| `backend` | Flask API on port 8000 (starts only after `db-init` succeeded) |
| `frontend` | Nginx on port 8080: serves the pages and forwards `/users`, `/stations`, `/schedules`, `/seats` and `/bookings...` to the backend |
 
## Data initialization
 
`backend/db_init.py` runs everything inside **one transaction**; if any step fails, all changes are rolled back and the database stays empty.
 
| Source | Target table(s) | How |
| --- | --- | --- |
| `users.csv` | `users` | direct import |
| `stations.csv` | `stations` | direct import |
| `timetable.csv` | `trains`, `train_operating_days`, `train_stops` | the wide CSV is split: one row per train, one row per digit of `days`, one row per non-empty station cell |
| generated | `train_runs` | one row per train for every operating date between 2026-12-01 and 2027-01-31 |
| generated | `seats` | for every car: 4 rows x seats A-E = 20 seats |
 
Nothing is hard-coded. Stations, trains and users all come from the CSV files, and the station columns of `timetable.csv` are read from its header. Northbound trains get their `stop_seq` in descending station order, so `stop_seq = 1` is always the train's first stop.
 
## Database design
 
Tables (see `schema/schema.sql` for constraints and indexes):
 
| Table | Purpose |
| --- | --- |
| `users` | users (from `users.csv`) |
| `stations` | stations with their north-to-south order `seq` |
| `trains` | train number, direction (`S`/`N`), number of cars |
| `train_operating_days` | weekdays (1 = Mon ... 7 = Sun) on which a train runs |
| `train_stops` | stops of each train in its own travel order (`stop_seq`) with times |
| `train_runs` | one train on one date; also the lock target for booking |
| `seats` | every physical seat of every train |
| `bookings` | one order (1 to 5 tickets): user, train, date, from/to `stop_seq`, status, preference, adjacent |
| `tickets` | one ticket = one seat of one booking |
 
Constraints and indexes:
 
- Primary keys on every table; composite foreign keys keep data consistent:
  - a booking must reference an existing run (`train_no`, `service_date`) and real stops of that train (`from_stop_seq`, `to_stop_seq`);
  - a ticket's seat must belong to the same train as its booking (`train_no` is stored on `tickets` on purpose, to make this composite foreign key possible).
- `CHECK` constraints: `status IN ('confirmed','cancelled')`, `preference IN ('window','aisle')`, `from_stop_seq < to_stop_seq`, preference and adjacent never both set, `cancelled_at` set exactly when status is `cancelled`, valid direction / weekday / seat letter / row number.
- Indexes:
  - `idx_bookings_active_run` is a partial index on `(train_no, service_date, from_stop_seq, to_stop_seq) WHERE status = 'confirmed'`; it speeds up the overlap check by scanning only active bookings of one run;
  - `idx_tickets_seat` helps find the tickets of a given seat;
  - `idx_bookings_user` is used for "my bookings" lookups;
  - `idx_train_stops_station` is used for station-based schedule searches.
 
## Segment (interval) rule
 
A ride is the half-open interval `[from_stop_seq, to_stop_seq)` of the train's own stop numbers.
Two rides overlap if and only if `a.from < b.to AND b.from < a.to`.
Rides that only touch (one ends at the station where the other starts) do **not** overlap, so the same seat can be sold again.
 
A seat is free for a ride if no booking with `status = 'confirmed'` on the same train and date overlaps that ride and holds that seat. Cancelling a booking only sets its status to `cancelled`; its tickets stay for history but no longer block the seat, so the seat is sellable again immediately.
 
## Transactions and concurrency
 
`POST /bookings` runs in a single transaction (default isolation level `READ COMMITTED`):
 
1. `SELECT ... FROM train_runs WHERE train_no = ? AND service_date = ? FOR UPDATE` locks the run. All bookings of the same train and date are therefore processed one after another; concurrent requests wait at this line.
2. Only after the lock is held, the free seats are read. Under `READ COMMITTED` every statement sees the latest committed data, so a request that waited sees the previous request's booking.
3. Seats are chosen. The failure checks run in this order: `NO_SEAT` (not enough free seats), then `NO_PREFERENCE` or `NO_ADJACENT_SEATS`.
4. The booking row and all its ticket rows are inserted together, then `COMMIT`.
 
Any failure causes `ROLLBACK`, so a failed request never leaves a booking, a ticket or a held seat. Because the whole order is one transaction, a multi-ticket order either gets all its seats or fails completely.
 
Bookings of different trains or different dates do not block each other.
 
`POST /bookings/{id}/cancel` locks the booking row with `FOR UPDATE`, so simultaneous cancels of the same order produce exactly one success; the others receive `409 ALREADY_CANCELLED`.
 
## Seat allocation
 
- Seat id format: `car-rowletter`, for example `3-4A` (car 3, row 4, seat A).
- Window seats are `A` and `E`; aisle seats are `C` and `D`; `B` is the middle seat.
- Preference (`window` / `aisle`) applies to a single ticket only.
- `adjacent = true` applies to 2-5 tickets: the seats must be in the same car and row with consecutive letters. The aisle does not count as a gap, so `C` and `D` are neighbours.
- If no preference or adjacency is requested, the first free seats (ordered by car, row, letter) are assigned.
 
## API
 
All endpoints are served at `http://localhost:8000`. Successful responses are JSON with status 200.
 
| Method | Path | Description |
| --- | --- | --- |
| GET | `/users` | list users |
| GET | `/stations` | list stations, north to south |
| GET | `/schedules?date=&from_station_id=&to_station_id=[&departure_time_from=&departure_time_to=]` | trains that run on the date and stop at both stations, with remaining seats for that ride |
| GET | `/seats?train_no=&date=&from_station_id=&to_station_id=` | seats free for the whole ride |
| POST | `/bookings` | create a booking of 1-5 tickets with automatic seat allocation |
| GET | `/bookings?user_id=[&booking_id=]` | all bookings of a user (including cancelled), or a single one |
| POST | `/bookings/{booking_id}/cancel` | cancel the whole booking (body: `{"user_id": "..."}`) |
 
Error format: `{"error": {"code": "...", "message": "..."}}`
 
| Status | Code | Meaning |
| --- | --- | --- |
| 400 | `INVALID_JSON` | request body is not valid JSON |
| 404 | `NOT_FOUND` | train does not run on that date; booking not found for that user |
| 409 | `NO_SEAT` | fewer free seats than requested |
| 409 | `NO_PREFERENCE` | enough seats, but none matches the window/aisle preference |
| 409 | `NO_ADJACENT_SEATS` | enough seats, but no adjacent group of the requested size |
| 409 | `ALREADY_CANCELLED` | the booking was already cancelled |
| 422 | `INVALID_PARAMETER` | missing or malformed parameter, unknown user or station, train does not stop at the station, wrong direction, invalid combination of fields |
 
## Project structure
 
```text
.
├── docker-compose.yml          # db, db-init, backend, frontend
├── schema/schema.sql           # all CREATE TABLE statements, constraints and indexes
├── data/                       # CSV input files (stations, timetable, users)
├── backend/
│   ├── db_init.py              # schema + CSV import + generation of runs and seats
│   └── app/
│       ├── api/                # routes (Flask blueprints)
│       ├── services/           # business logic, transactions, seat allocation
│       ├── repositories/       # all SQL statements
│       └── core/               # configuration, DB connection, errors, input validation
└── frontend/                   # HTML, CSS, JS and nginx.conf
```
 
## Troubleshooting
 
- **Port already in use:** stop whatever uses ports 8080, 8000 or 5432, or stop an old stack with `docker compose down`.
- **Changed code or CSV files but nothing changed:** the code is copied into the images at build time, so use `docker compose up --build`. For schema or CSV changes also run `docker compose down -v` first.
- **Backend does not start:** look at the logs with `docker compose logs db-init backend`.
 
## External code
 
The project skeleton (Docker setup, frontend template, the `GET /users` example and the layered backend structure) comes from the course template provided by the teaching assistants. All other code was written by our group.
 
