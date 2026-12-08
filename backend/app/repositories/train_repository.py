from datetime import date

import psycopg


class TrainRepository:
    def __init__(self, conn: psycopg.Connection):
        self.conn = conn

    def run_exists(self, train_no: str, service_date: date) -> bool:
        """Does this train operate on this date? (= is there a train_runs row)"""
        row = self.conn.execute(
            "SELECT 1 FROM train_runs WHERE train_no = %s AND service_date = %s",
            (train_no, service_date),
        ).fetchone()
        return row is not None

    def lock_run(self, train_no: str, service_date: date) -> None:
        """Row lock on the run. Used by booking in Step 4, INSIDE a transaction."""
        self.conn.execute(
            "SELECT 1 FROM train_runs WHERE train_no = %s AND service_date = %s FOR UPDATE",
            (train_no, service_date),
        )

    def get_stop(self, train_no: str, station_id: str):
        """stop_seq and time of a station on a train; None if the train skips it."""
        return self.conn.execute(
            "SELECT stop_seq, stop_time FROM train_stops"
            " WHERE train_no = %s AND station_id = %s",
            (train_no, station_id),
        ).fetchone()

    def search_schedules(self, service_date, from_id, to_id, time_from, time_to):
        """Trains running that day that stop at from_id and then to_id,
        plus the number of seats free for the WHOLE from->to ride."""
        sql = """
            SELECT r.train_no,
                   fs.stop_time AS departure_time,
                   ts.stop_time AS arrival_time,
                   (
                     SELECT count(*)
                     FROM seats s
                     WHERE s.train_no = r.train_no
                       AND NOT EXISTS (
                         SELECT 1
                         FROM bookings b
                         JOIN tickets t ON t.booking_id = b.booking_id
                                       AND t.train_no   = b.train_no
                         WHERE b.train_no     = r.train_no
                           AND b.service_date = r.service_date
                           AND b.status       = 'confirmed'
                           AND b.from_stop_seq < ts.stop_seq
                           AND b.to_stop_seq   > fs.stop_seq
                           AND t.car_no = s.car_no
                           AND t.row_no = s.row_no
                           AND t.seat_letter = s.seat_letter
                       )
                   ) AS remain_seats
            FROM train_runs r
            JOIN train_stops fs ON fs.train_no = r.train_no AND fs.station_id = %s
            JOIN train_stops ts ON ts.train_no = r.train_no AND ts.station_id = %s
                               AND ts.stop_seq > fs.stop_seq
            WHERE r.service_date = %s
        """
        params = [from_id, to_id, service_date]
        if time_from is not None:  # filter on the departure time AT the origin station
            sql += " AND fs.stop_time >= %s"
            params.append(time_from)
        if time_to is not None:
            sql += " AND fs.stop_time <= %s"
            params.append(time_to)
        sql += " ORDER BY fs.stop_time, r.train_no"
        return self.conn.execute(sql, params).fetchall()
