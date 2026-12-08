import psycopg


class BookingRepository:
    def __init__(self, conn: psycopg.Connection):
        self.conn = conn

    def for_user(self, user_id, booking_id=None):
        # One statement keeps order status and seats in the same read snapshot.
        return self.conn.execute(
            """
            SELECT b.booking_id, b.user_id, b.train_no, b.service_date,
                   departure.station_id AS from_station_id,
                   arrival.station_id AS to_station_id,
                   departure.stop_time AS departure_time,
                   arrival.stop_time AS arrival_time,
                   b.status, b.preference, b.adjacent,
                   t.car_no, t.row_no, t.seat_letter
            FROM bookings b
            JOIN train_stops departure ON departure.train_no=b.train_no
                                      AND departure.stop_seq=b.from_stop_seq
            JOIN train_stops arrival ON arrival.train_no=b.train_no
                                    AND arrival.stop_seq=b.to_stop_seq
            JOIN tickets t ON t.booking_id=b.booking_id AND t.train_no=b.train_no
            WHERE b.user_id=%s AND (%s::uuid IS NULL OR b.booking_id=%s::uuid)
            ORDER BY b.created_at DESC, b.booking_id, t.car_no, t.row_no, t.seat_letter
            """,
            (user_id, booking_id, booking_id),
        ).fetchall()
