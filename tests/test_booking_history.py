"""History includes cancelled orders and filters every lookup by user."""

import os
import unittest
from uuid import uuid4

import test_bookings


@unittest.skipUnless(os.environ.get("TEST_DATABASE_URL"), "Set TEST_DATABASE_URL")
class BookingHistoryTests(unittest.TestCase):
    setUp = test_bookings.BookingApiTests.setUp
    tearDown = test_bookings.BookingApiTests.tearDown
    connect = test_bookings.BookingApiTests.connect
    create = test_bookings.BookingApiTests.create
    full_row = test_bookings.BookingApiTests.full_row

    def lookup(self, **params):
        return self.client.get("/bookings", query_string={"user_id": "U", **params})

    def test_create_then_lookup_exact_response(self):
        created = self.create(preference="window").get_json()
        response = self.lookup(booking_id=created["booking_id"])
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), [created])
        self.assertEqual(self.lookup().get_json(), [created])

    def test_multiple_orders_and_cancelled_seats_preserved(self):
        first = self.create().get_json()
        second = self.create().get_json()
        self.conn.execute(
            "UPDATE bookings SET status='cancelled',cancelled_at=now() WHERE booking_id=%s",
            (first["booking_id"],),
        )
        first["status"] = "cancelled"
        self.assertEqual(self.lookup().get_json(), [second, first])
        self.assertEqual(
            self.lookup(booking_id=first["booking_id"]).get_json(), [first]
        )

    def test_owner_filter_and_missing_ids(self):
        created = self.create().get_json()
        self.conn.execute("INSERT INTO users VALUES ('OTHER','Other',NULL)")
        for params in [
            dict(user_id="OTHER"),
            dict(user_id="OTHER", booking_id=created["booking_id"]),
            dict(booking_id=str(uuid4())),
            dict(booking_id="B001"),
            dict(booking_id="' OR 1=1 --"),
            dict(booking_id=""),
        ]:
            with self.subTest(params=params):
                response = self.lookup(**params)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.get_json(), [])

    def test_invalid_user_and_empty_history(self):
        self.assertEqual(self.lookup().get_json(), [])
        for params in [
            {},
            {"user_id": ""},
            {"user_id": "missing"},
            {"user_id": "missing", "booking_id": "bad"},
        ]:
            response = self.client.get("/bookings", query_string=params)
            self.assertEqual(response.status_code, 422)
            self.assertEqual(response.get_json()["error"]["code"], "INVALID_PARAMETER")

    def test_multiple_tickets_options_and_northbound(self):
        self.full_row()
        created = self.create(seat_count=5, adjacent=True).get_json()
        self.assertEqual(
            self.lookup(booking_id=created["booking_id"]).get_json(), [created]
        )
        north = self.create(
            train_no="0003", from_station_id="C", to_station_id="A"
        ).get_json()
        self.assertEqual(
            self.lookup(booking_id=north["booking_id"]).get_json(), [north]
        )
