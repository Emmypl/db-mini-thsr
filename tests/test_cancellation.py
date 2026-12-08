"""Cancellation preserves history and serializes with bookings."""

import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

import test_bookings
import test_schedules


@unittest.skipUnless(os.environ.get("TEST_DATABASE_URL"), "Set TEST_DATABASE_URL")
class CancellationTests(unittest.TestCase):
    setUp = test_bookings.BookingApiTests.setUp
    tearDown = test_bookings.BookingApiTests.tearDown
    connect = test_bookings.BookingApiTests.connect
    create = test_bookings.BookingApiTests.create
    error = test_bookings.BookingApiTests.error
    counts = test_bookings.BookingApiTests.counts

    def cancel(self, identifier, **body):
        return self.client.post(
            f"/bookings/{identifier}/cancel", json={"user_id": "U", **body}
        )

    def test_cancel_all_tickets_preserves_history_and_releases_seats(self):
        order = self.create(seat_count=2).get_json()
        self.error(self.create(), 409, "NO_SEAT")
        response = self.cancel(order["booking_id"])
        self.assertEqual(response.status_code, 200)
        order["status"] = "cancelled"
        self.assertEqual(response.get_json(), order)
        self.assertEqual(self.counts(), (1, 2))
        self.assertEqual(
            self.client.get(
                "/bookings",
                query_string=dict(user_id="U", booking_id=order["booking_id"]),
            ).get_json(),
            [order],
        )
        self.assertIsNotNone(
            self.conn.execute("SELECT cancelled_at FROM bookings").fetchone()[0]
        )
        self.assertEqual(self.create(seat_count=2).status_code, 200)
        self.error(self.cancel(order["booking_id"]), 409, "ALREADY_CANCELLED")

    def test_other_owner_and_missing_booking(self):
        order = self.create().get_json()
        self.conn.execute("INSERT INTO users VALUES ('OTHER','Other',NULL)")
        self.error(self.cancel(order["booking_id"], user_id="OTHER"), 404, "NOT_FOUND")
        for identifier in [str(uuid4()), "bad-id"]:
            self.error(self.cancel(identifier), 404, "NOT_FOUND")
        self.assertEqual(
            self.conn.execute("SELECT status FROM bookings").fetchone()[0], "confirmed"
        )

    def test_invalid_requests(self):
        identifier = self.create().get_json()["booking_id"]
        path = f"/bookings/{identifier}/cancel"
        self.error(
            self.client.post(path, data="{", content_type="application/json"),
            400,
            "INVALID_JSON",
        )
        for body in [
            {},
            [],
            {"user_id": None},
            {"user_id": 1},
            {"user_id": ""},
            {"user_id": "unknown"},
        ]:
            self.error(self.client.post(path, json=body), 422, "INVALID_PARAMETER")
        self.assertEqual(
            self.conn.execute("SELECT status FROM bookings").fetchone()[0], "confirmed"
        )

    def test_failure_rolls_back_cancellation(self):
        identifier = self.create().get_json()["booking_id"]
        self.conn.execute("""CREATE FUNCTION reject_cancel() RETURNS trigger LANGUAGE plpgsql AS $$
            BEGIN RAISE EXCEPTION 'forced failure'; END $$;
            CREATE TRIGGER reject_cancel BEFORE UPDATE ON bookings FOR EACH ROW EXECUTE FUNCTION reject_cancel();""")
        with self.assertLogs(level="ERROR"):
            self.assertEqual(self.cancel(identifier).status_code, 500)
        self.assertEqual(
            self.conn.execute("SELECT status, cancelled_at FROM bookings").fetchone(),
            ("confirmed", None),
        )
        self.conn.execute("DROP TRIGGER reject_cancel ON bookings")
        self.assertEqual(self.cancel(identifier).status_code, 200)

    def race(self, actions):
        barrier = Barrier(2)

        def request(action):
            with test_schedules.create_app().test_client() as client:
                barrier.wait(timeout=5)
                return action(client)

        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(request, action) for action in actions]
            return [f.result(timeout=15) for f in futures]

    def test_simultaneous_cancellations(self):
        identifier = self.create().get_json()["booking_id"]

        def cancel(client):
            return client.post(f"/bookings/{identifier}/cancel", json={"user_id": "U"})

        results = self.race([cancel, cancel])
        self.assertEqual(sorted(r.status_code for r in results), [200, 409])
        self.assertEqual(
            next(r for r in results if r.status_code == 409).get_json()["error"][
                "code"
            ],
            "ALREADY_CANCELLED",
        )
        self.assertEqual(self.counts(), (1, 1))

    def test_booking_races_cancellation(self):
        identifier = self.create(seat_count=2).get_json()["booking_id"]
        cancelled, booked = self.race(
            [
                lambda c: c.post(
                    f"/bookings/{identifier}/cancel", json={"user_id": "U"}
                ),
                lambda c: c.post("/bookings", json={**self.body, "seat_count": 2}),
            ]
        )
        self.assertEqual(cancelled.status_code, 200)
        self.assertIn(booked.status_code, (200, 409))
        if booked.status_code == 409:
            self.assertEqual(booked.get_json()["error"]["code"], "NO_SEAT")
            self.assertEqual(self.create(seat_count=2).status_code, 200)
        self.assertEqual(
            self.conn.execute(
                "SELECT count(*) FROM bookings WHERE status='confirmed'"
            ).fetchone()[0],
            1,
        )
        self.assertEqual(self.counts(), (2, 4))
