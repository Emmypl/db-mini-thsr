"""Create tables and import CSV data if the database is not initialized.

users.csv     -> users                                   (generic import)
stations.csv  -> stations                                (generic import)
timetable.csv -> trains, train_operating_days, train_stops  (un-pivot)
generated     -> train_runs, seats
All inside ONE transaction: any failure rolls everything back.
"""

import csv
import logging

import psycopg
from psycopg import sql

from app.core import config
from app.core.database import get_connection

logger = logging.getLogger("db_init")

SIMPLE_TABLES = ["users", "stations"]
TIMETABLE_FIXED = ["train_no", "direction", "days", "cars"]


def is_initialized(conn: psycopg.Connection) -> bool:
    row = conn.execute("SELECT to_regclass('users') IS NOT NULL AS ok").fetchone()
    return row["ok"]


def read_csv(table: str):
    """Read data/<table>.csv -> (column names, rows). Blank cells become None."""
    path = config.DATA_DIR / f"{table}.csv"
    with path.open(encoding="utf-8-sig", newline="") as f:  # utf-8-sig strips Excel's BOM
        reader = csv.reader(f)
        columns = [name.strip() for name in next(reader)]
        rows = [
            [value.strip() or None for value in row]
            for row in reader
            if any(value.strip() for value in row)
        ]
    return columns, rows


def import_csv(conn: psycopg.Connection, table: str) -> None:
    columns, rows = read_csv(table)
    query = sql.SQL("INSERT INTO {} ({}) VALUES ({})").format(
        sql.Identifier(table),
        sql.SQL(", ").join(map(sql.Identifier, columns)),
        sql.SQL(", ").join(sql.Placeholder() * len(columns)),
    )
    with conn.cursor() as cur:
        cur.executemany(query, rows)
    logger.info("import %s.csv: %d rows", table, len(rows))


def import_timetable(conn: psycopg.Connection) -> None:
    """One wide CSV row per train -> trains + operating days + stops."""
    columns, rows = read_csv("timetable")
    if columns[: len(TIMETABLE_FIXED)] != TIMETABLE_FIXED:
        raise ValueError(f"timetable.csv must start with columns {TIMETABLE_FIXED}")
    station_cols = columns[len(TIMETABLE_FIXED):]   # every other column is a station_id

    # north->south order comes from stations.seq, not from CSV column order
    station_seq = {
        r["station_id"]: r["seq"]
        for r in conn.execute("SELECT station_id, seq FROM stations").fetchall()
    }
    unknown = [c for c in station_cols if c not in station_seq]
    if unknown:
        raise ValueError(f"timetable.csv has stations not in stations.csv: {unknown}")

    trains, op_days, stops = [], [], []
    for row in rows:
        train_no, direction, days, cars = row[:4]
        direction = direction.upper()
        trains.append((train_no, direction, int(cars)))

        for ch in sorted(set(days)):                 # "12345" -> weekdays 1..5
            op_days.append((train_no, int(ch)))

        # keep only stations with a time (empty cell = train does not stop)
        visited = [
            (station_seq[col], col, cell)
            for col, cell in zip(station_cols, row[len(TIMETABLE_FIXED):], strict=True)
            if cell is not None
        ]
        # Southbound goes seq ascending; northbound goes seq DESCENDING
        visited.sort(key=lambda v: v[0], reverse=(direction == "N"))
        for stop_seq, (_, station_id, cell) in enumerate(visited, start=1):
            stops.append((train_no, stop_seq, station_id, cell))

    with conn.cursor() as cur:
        cur.executemany(
            "INSERT INTO trains (train_no, direction, cars) VALUES (%s, %s, %s)", trains
        )
        cur.executemany(
            "INSERT INTO train_operating_days (train_no, weekday) VALUES (%s, %s)", op_days
        )
        cur.executemany(
            "INSERT INTO train_stops (train_no, stop_seq, station_id, stop_time)"
            " VALUES (%s, %s, %s, %s)",
            stops,
        )
    logger.info(
        "import timetable.csv: %d trains, %d operating-day rows, %d stops",
        len(trains), len(op_days), len(stops),
    )


def generate_train_runs(conn: psycopg.Connection) -> None:
    """One row per (train, date) in the operating period, on the train's weekdays."""
    cur = conn.execute(
        """
        INSERT INTO train_runs (train_no, service_date)
        SELECT od.train_no, g.d::date
        FROM train_operating_days od
        JOIN generate_series(%s::date, %s::date, interval '1 day') AS g(d)
          ON EXTRACT(ISODOW FROM g.d) = od.weekday
        """,
        (config.SERVICE_START, config.SERVICE_END),
    )
    logger.info("generate train_runs: %d rows", cur.rowcount)


def generate_seats(conn: psycopg.Connection) -> None:
    """cars x 4 rows x letters A..E for every train."""
    cur = conn.execute(
        """
        INSERT INTO seats (train_no, car_no, row_no, seat_letter)
        SELECT t.train_no, c.car_no, r.row_no, l.letter
        FROM trains t
        CROSS JOIN LATERAL generate_series(1, t.cars) AS c(car_no)
        CROSS JOIN generate_series(1, %s) AS r(row_no)
        CROSS JOIN unnest(%s::text[]) AS l(letter)
        """,
        (config.ROWS_PER_CAR, config.SEAT_LETTERS),
    )
    logger.info("generate seats: %d rows", cur.rowcount)


def main() -> None:
    logging.basicConfig(
        level=config.LOG_LEVEL,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    with get_connection() as conn:
        if is_initialized(conn):
            logger.info("database already initialized, skip")
            return
        with conn.transaction():
            logger.info("run %s", config.SCHEMA_FILE.name)
            conn.execute(config.SCHEMA_FILE.read_text(encoding="utf-8"))
            for table in SIMPLE_TABLES:
                import_csv(conn, table)
            import_timetable(conn)
            generate_train_runs(conn)
            generate_seats(conn)
    logger.info("database initialized")


if __name__ == "__main__":
    main()
