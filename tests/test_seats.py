"""Seat availability contract against PostgreSQL, sharing timetable fixtures."""

import os
import unittest
from unittest.mock import patch

import test_schedules


@unittest.skipUnless(os.environ.get("TEST_DATABASE_URL"), "Set TEST_DATABASE_URL")
class SeatApiTests(unittest.TestCase):
    connect = test_schedules.ScheduleApiTests.connect
    book = test_schedules.ScheduleApiTests.book
    tearDown = test_schedules.ScheduleApiTests.tearDown

    def setUp(self):
        test_schedules.ScheduleApiTests.setUp(self)
        self.seat_patch = patch(
            "app.services.seat_service.get_connection", self.connect
        )
        self.seat_patch.start()
        self.addCleanup(self.seat_patch.stop)

    def search(self, **overrides):
        params = dict(
            train_no="0001", date="2026-12-07", from_station_id="A", to_station_id="C"
        )
        params.update(overrides)
        return self.client.get("/seats", query_string=params)

    def available(self, **params):
        response = self.search(**params)
        self.assertEqual(response.status_code, 200)
        result = response.get_json()
        self.assertEqual(result["available_seat_count"], len(result["seats"]))
        return [seat["seat_id"] for seat in result["seats"]]

    def test_contract_and_numeric_coordinate_order(self):
        self.conn.execute("UPDATE trains SET cars=10 WHERE train_no='0001'")
        self.conn.execute(
            "INSERT INTO seats VALUES ('0001',10,1,'A'),('0001',2,2,'E'),('0001',2,1,'C')"
        )
        self.assertEqual(self.available(), ["1-1A", "1-1B", "2-1C", "2-2E", "10-1A"])
        self.assertEqual(
            self.search().get_json()["seats"][0],
            dict(seat_id="1-1A", car_no=1, row_no=1, seat_letter="A"),
        )

    def test_overlapping_and_touching_intervals(self):
        self.book(start=1, end=2)
        self.assertEqual(self.available(), ["1-1B"])
        self.assertEqual(self.available(to_station_id="B"), ["1-1B"])
        self.assertEqual(self.available(from_station_id="B"), ["1-1A", "1-1B"])
        self.book(start=2, end=3)
        self.assertEqual(self.available(), ["1-1B"])

    def test_whole_journey_and_sold_out_response(self):
        self.book(start=1, end=2, letter="A")
        self.book(start=2, end=3, letter="B")
        self.assertEqual(self.available(to_station_id="B"), ["1-1B"])
        self.assertEqual(self.available(from_station_id="B"), ["1-1A"])
        self.assertEqual(
            self.search().get_json(), {"available_seat_count": 0, "seats": []}
        )

    def test_cancelled_other_dates_and_trains(self):
        self.book(start=1, end=3, cancelled=True)
        self.book(start=1, end=3, day="2026-12-08")
        self.book(start=1, end=3, train="0002")
        self.assertEqual(self.available(), ["1-1A", "1-1B"])

    def test_northbound_and_skipped_stops(self):
        self.book(start=1, end=2, train="0003")
        self.assertEqual(
            self.available(train_no="0003", from_station_id="C", to_station_id="A"),
            ["1-1B"],
        )
        self.assertEqual(
            self.available(train_no="0003", from_station_id="B", to_station_id="A"),
            ["1-1A", "1-1B"],
        )
        self.assertEqual(
            self.search(train_no="0004", to_station_id="B").status_code, 422
        )

    def test_missing_runs(self):
        for params in [
            dict(train_no="missing"),
            dict(train_no="1"),
            dict(date="2026-12-09"),
            dict(date="2027-02-01"),
        ]:
            with self.subTest(params=params):
                response = self.search(**params)
                self.assertEqual(response.status_code, 404)
                self.assertEqual(response.get_json()["error"]["code"], "NOT_FOUND")

    def test_invalid_parameters(self):
        cases = [
            dict(train_no=""),
            dict(train_no=" "),
            dict(date="20261207"),
            dict(date="2026-02-30"),
            dict(date="2026-1-01"),
            dict(from_station_id=""),
            dict(to_station_id="A"),
            dict(to_station_id="X"),
            dict(to_station_id="unknown"),
            dict(from_station_id="C", to_station_id="A"),
            dict(from_station_id="A' OR 1=1 --"),
        ]
        for params in cases:
            with self.subTest(params=params):
                response = self.search(**params)
                self.assertEqual(response.status_code, 422)
                self.assertEqual(
                    response.get_json()["error"]["code"], "INVALID_PARAMETER"
                )
        for missing in ["train_no", "date", "from_station_id", "to_station_id"]:
            params = dict(
                train_no="0001",
                date="2026-12-07",
                from_station_id="A",
                to_station_id="C",
            )
            del params[missing]
            self.assertEqual(
                self.client.get("/seats", query_string=params).status_code, 422
            )
