from datetime import date

import psycopg


class SeatRepository:
    def __init__(self, conn: psycopg.Connection):
        self.conn = conn

    def run_exists(self, train: str, day: date) -> bool:
        return (
            self.conn.execute(
                "SELECT 1 FROM train_runs WHERE train_no = %s AND service_date = %s",
                (train, day),
            ).fetchone()
            is not None
        )

    def journey(self, train: str, origin: str, destination: str):
        return self.conn.execute(
            """
            SELECT departure.stop_seq AS start, arrival.stop_seq AS end,
                   departure.stop_time AS departure_time,
                   arrival.stop_time AS arrival_time
            FROM train_stops departure
            JOIN train_stops arrival ON arrival.train_no = departure.train_no
            WHERE departure.train_no = %s AND departure.station_id = %s
              AND arrival.station_id = %s
              AND departure.stop_seq < arrival.stop_seq
            """,
            (train, origin, destination),
        ).fetchone()

    def available(self, train: str, day: date, start: int, end: int) -> list[dict]:
        # Half-open intervals allow a seat to be reused at a shared endpoint.
        return self.conn.execute(
            """
            SELECT s.car_no, s.row_no, s.seat_letter
            FROM seats s
            WHERE s.train_no = %s AND NOT EXISTS (
                SELECT 1 FROM bookings b
                JOIN tickets t ON t.booking_id = b.booking_id
                              AND t.train_no = b.train_no
                WHERE b.train_no = s.train_no AND b.service_date = %s
                  AND b.status = 'confirmed'
                  AND t.car_no = s.car_no AND t.row_no = s.row_no
                  AND t.seat_letter = s.seat_letter
                  AND b.from_stop_seq < %s AND %s < b.to_stop_seq
            )
            ORDER BY s.car_no, s.row_no, s.seat_letter
            """,
            (train, day, end, start),
        ).fetchall()
