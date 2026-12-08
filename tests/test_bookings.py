"""Booking creation, rollback and concurrent requests against PostgreSQL."""

import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest.mock import patch

import test_schedules


@unittest.skipUnless(os.environ.get("TEST_DATABASE_URL"), "Set TEST_DATABASE_URL")
class BookingApiTests(unittest.TestCase):
    connect = test_schedules.ScheduleApiTests.connect
    book = test_schedules.ScheduleApiTests.book
    tearDown = test_schedules.ScheduleApiTests.tearDown

    def setUp(self):
        test_schedules.ScheduleApiTests.setUp(self)
        self.patch = patch("app.services.booking_service.get_connection", self.connect)
        self.patch.start()
        self.addCleanup(self.patch.stop)
        self.body = dict(
            user_id="U",
            train_no="0001",
            date="2026-12-07",
            from_station_id="A",
            to_station_id="C",
            seat_count=1,
        )

    def create(self, **changes):
        return self.client.post("/bookings", json={**self.body, **changes})

    def counts(self):
        return self.conn.execute(
            "SELECT (SELECT count(*) FROM bookings), (SELECT count(*) FROM tickets)"
        ).fetchone()

    def error(self, response, status, code):
        self.assertEqual(response.status_code, status)
        self.assertEqual(response.get_json()["error"]["code"], code)

    def full_row(self):
        self.conn.execute(
            "INSERT INTO seats VALUES ('0001',1,1,'C'),('0001',1,1,'D'),('0001',1,1,'E')"
        )

    def test_success_contract_and_persistence(self):
        response = self.create()
        self.assertEqual(response.status_code, 200)
        result = response.get_json()
        self.assertEqual(
            result,
            {
                **self.body,
                "booking_id": result["booking_id"],
                "departure_time": "06:00",
                "arrival_time": "07:00",
                "status": "confirmed",
                "seats": [dict(seat_id="1-1A", car_no=1, row_no=1, seat_letter="A")],
                "preference": None,
                "preference_met": None,
                "adjacent_met": None,
            },
        )
        self.assertEqual(self.counts(), (1, 1))
        self.assertEqual(self.create().get_json()["seats"][0]["seat_id"], "1-1B")
        self.error(self.create(), 409, "NO_SEAT")
        self.assertEqual(self.counts(), (2, 2))

    def test_invalid_json_types_and_parameters(self):
        self.error(
            self.client.post("/bookings", data="{", content_type="application/json"),
            400,
            "INVALID_JSON",
        )
        self.error(self.client.post("/bookings", data="text"), 400, "INVALID_JSON")
        for value in ([], None, 1, "text"):
            self.error(
                self.client.post(
                    "/bookings",
                    data=__import__("json").dumps(value),
                    content_type="application/json",
                ),
                422,
                "INVALID_PARAMETER",
            )
        for key in self.body:
            body = self.body.copy()
            del body[key]
            self.error(
                self.client.post("/bookings", json=body), 422, "INVALID_PARAMETER"
            )
        for changes in [dict(seat_count=x) for x in (0, 6, True, 1.5, "1", None)] + [
            dict(user_id="missing"),
            dict(user_id=[]),
            dict(train_no=1),
            dict(date="2026-02-30"),
            dict(date="20261207"),
            dict(from_station_id="X"),
            dict(to_station_id="A"),
            dict(from_station_id="C", to_station_id="A"),
            dict(preference=[]),
            dict(preference="middle"),
            dict(adjacent="false"),
            dict(adjacent=True),
            dict(seat_count=2, preference="window"),
        ]:
            with self.subTest(changes=changes):
                self.error(self.create(**changes), 422, "INVALID_PARAMETER")
        self.assertEqual(self.counts(), (0, 0))

    def test_missing_run(self):
        for changes in [
            dict(train_no="missing"),
            dict(date="2026-12-09"),
            dict(date="2027-02-01"),
        ]:
            self.error(self.create(**changes), 404, "NOT_FOUND")
        self.assertEqual(self.counts(), (0, 0))

    def test_adjoining_segments_and_cancelled_tickets(self):
        first = self.create(to_station_id="B").get_json()
        second = self.create(from_station_id="B").get_json()
        self.assertEqual(first["seats"], second["seats"])
        self.assertEqual(self.create().get_json()["seats"][0]["seat_id"], "1-1B")
        self.conn.execute("UPDATE bookings SET status='cancelled', cancelled_at=now()")
        self.assertEqual(self.create().get_json()["seats"][0]["seat_id"], "1-1A")

    def test_other_runs_and_northbound(self):
        self.create(seat_count=2)
        self.assertEqual(self.create(date="2026-12-08").status_code, 200)
        self.assertEqual(self.create(train_no="0002").status_code, 200)
        result = self.create(
            train_no="0003", from_station_id="C", to_station_id="A"
        ).get_json()
        self.assertEqual(result["departure_time"], "08:00")
        self.assertEqual(result["arrival_time"], "09:00")

    def test_multi_ticket_atomicity_and_preferences(self):
        self.error(self.create(seat_count=3), 409, "NO_SEAT")
        self.assertEqual(self.counts(), (0, 0))
        self.error(self.create(preference="aisle"), 409, "NO_PREFERENCE")
        result = self.create(preference="window").get_json()
        self.assertTrue(result["preference_met"])
        self.error(self.create(preference="window"), 409, "NO_PREFERENCE")
        self.create()
        self.error(self.create(preference="window"), 409, "NO_SEAT")

    def test_adjacent_crosses_aisle_and_five_seats(self):
        self.full_row()
        result = self.create(seat_count=5, adjacent=True).get_json()
        self.assertEqual([s["seat_letter"] for s in result["seats"]], list("ABCDE"))
        self.assertTrue(result["adjacent_met"])
        self.assertEqual(self.counts(), (1, 5))

    def test_fragmented_seats_rejected_only_when_adjacent(self):
        self.full_row()
        self.book(letter="B", end=3)
        self.book(letter="D", end=3)
        self.error(self.create(seat_count=3, adjacent=True), 409, "NO_ADJACENT_SEATS")
        self.assertEqual(self.counts(), (2, 2))
        self.assertEqual(self.create(seat_count=3).status_code, 200)

    def test_ticket_insert_failure_rolls_back_entire_order(self):
        self.conn.execute("""CREATE FUNCTION reject_second() RETURNS trigger LANGUAGE plpgsql AS $$
            BEGIN IF NEW.seat_letter='B' THEN RAISE EXCEPTION 'forced ticket failure'; END IF; RETURN NEW; END $$;
            CREATE TRIGGER reject_second BEFORE INSERT ON tickets FOR EACH ROW EXECUTE FUNCTION reject_second();""")
        with self.assertLogs(level="ERROR"):
            self.assertEqual(self.create(seat_count=2).status_code, 500)
        self.assertEqual(self.counts(), (0, 0))
        self.conn.execute("DROP TRIGGER reject_second ON tickets")
        self.assertEqual(self.create(seat_count=2).status_code, 200)

    def concurrent(self, count):
        barrier = Barrier(2)

        def request():
            # Separate HTTP clients and real database connections for each worker.
            with test_schedules.create_app().test_client() as client:
                barrier.wait(timeout=5)
                response = client.post(
                    "/bookings", json={**self.body, "seat_count": count}
                )
                return response.status_code, response.get_json()

        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(request) for _ in range(2)]
            results = [future.result(timeout=15) for future in futures]
        self.assertEqual(sorted(status for status, _ in results), [200, 409])
        self.assertEqual(
            next(body for status, body in results if status == 409)["error"]["code"],
            "NO_SEAT",
        )

    def test_concurrent_last_seat(self):
        self.conn.execute("DELETE FROM seats WHERE train_no='0001' AND seat_letter='B'")
        self.concurrent(1)
        self.assertEqual(self.counts(), (1, 1))

    def test_concurrent_three_tickets_with_four_available(self):
        self.conn.execute("INSERT INTO seats VALUES ('0001',1,1,'C'),('0001',1,1,'D')")
        self.concurrent(3)
        self.assertEqual(self.counts(), (1, 3))
