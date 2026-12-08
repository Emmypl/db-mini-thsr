import psycopg


class SeatRepository:
    def __init__(self, conn: psycopg.Connection):
        self.conn = conn

    def list_available(self, train_no, service_date, from_seq, to_seq):
        """Seats that no ACTIVE booking occupies anywhere in [from_seq, to_seq).

        Rides [a,b) and [c,d) overlap  <=>  a < d AND c < b.
        Touching rides (b == c) do NOT overlap, so the seat can be resold.
        Cancelled bookings are ignored, which is what frees a seat again.
        """
        return self.conn.execute(
            """
            SELECT s.car_no, s.row_no, s.seat_letter
            FROM seats s
            WHERE s.train_no = %(train)s
              AND NOT EXISTS (
                SELECT 1
                FROM bookings b
                JOIN tickets t ON t.booking_id = b.booking_id
                              AND t.train_no   = b.train_no
                WHERE b.train_no     = %(train)s
                  AND b.service_date = %(date)s
                  AND b.status       = 'confirmed'
                  AND b.from_stop_seq < %(to)s
                  AND b.to_stop_seq   > %(from)s
                  AND t.car_no = s.car_no
                  AND t.row_no = s.row_no
                  AND t.seat_letter = s.seat_letter
              )
            ORDER BY s.car_no, s.row_no, s.seat_letter
            """,
            {"train": train_no, "date": service_date, "from": from_seq, "to": to_seq},
        ).fetchall()
