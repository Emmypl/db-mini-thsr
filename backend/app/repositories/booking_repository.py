import uuid

import psycopg


class BookingRepository:
    def __init__(self, conn: psycopg.Connection):
        self.conn = conn

    def insert(self, user_id, train_no, service_date, from_seq, to_seq,
               preference, adjacent) -> uuid.UUID:
        row = self.conn.execute(
            """
            INSERT INTO bookings
                (user_id, train_no, service_date, from_stop_seq, to_stop_seq,
                 status, preference, adjacent)
            VALUES (%s, %s, %s, %s, %s, 'confirmed', %s, %s)
            RETURNING booking_id
            """,
            (user_id, train_no, service_date, from_seq, to_seq, preference, adjacent),
        ).fetchone()
        return row["booking_id"]

    def insert_tickets(self, booking_id, train_no, seats) -> None:
        with self.conn.cursor() as cur:
            cur.executemany(
                "INSERT INTO tickets (booking_id, train_no, car_no, row_no, seat_letter)"
                " VALUES (%s, %s, %s, %s, %s)",
                [
                    (booking_id, train_no, s["car_no"], s["row_no"], s["seat_letter"])
                    for s in seats
                ],
            )

    # ---- used in Step 5 (cancel) ----
    def lock_owned(self, booking_id, user_id):
        """Lock one booking row if it belongs to user_id. Use inside a transaction."""
        return self.conn.execute(
            "SELECT booking_id, status FROM bookings"
            " WHERE booking_id = %s AND user_id = %s FOR UPDATE",
            (booking_id, user_id),
        ).fetchone()

    def mark_cancelled(self, booking_id) -> None:
        # tickets stay (history); availability ignores them because status != 'confirmed'
        self.conn.execute(
            "UPDATE bookings SET status = 'cancelled', cancelled_at = now()"
            " WHERE booking_id = %s",
            (booking_id,),
        )

    # ---- read back an order together with its seats ----
    def find(self, user_id, booking_id=None):
        """Bookings of a user (newest first), optionally only one booking_id.
        Each returned dict also has a `seats` list."""
        sql = """
            SELECT b.booking_id, b.user_id, b.train_no, b.service_date, b.status,
                   b.preference, b.adjacent,
                   fs.station_id AS from_station_id, fs.stop_time AS departure_time,
                   ts.station_id AS to_station_id,   ts.stop_time AS arrival_time
            FROM bookings b
            JOIN train_stops fs ON fs.train_no = b.train_no AND fs.stop_seq = b.from_stop_seq
            JOIN train_stops ts ON ts.train_no = b.train_no AND ts.stop_seq = b.to_stop_seq
            WHERE b.user_id = %s
        """
        params = [user_id]
        if booking_id is not None:
            sql += " AND b.booking_id = %s"
            params.append(booking_id)
        sql += " ORDER BY b.created_at DESC, b.booking_id"
        bookings = self.conn.execute(sql, params).fetchall()
        if not bookings:
            return []

        tickets = self.conn.execute(
            "SELECT booking_id, car_no, row_no, seat_letter FROM tickets"
            " WHERE booking_id = ANY(%s) ORDER BY car_no, row_no, seat_letter",
            ([b["booking_id"] for b in bookings],),
        ).fetchall()
        by_booking = {}
        for t in tickets:
            by_booking.setdefault(t["booking_id"], []).append(t)
        for b in bookings:
            b["seats"] = by_booking.get(b["booking_id"], [])
        return bookings
