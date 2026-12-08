import re
from datetime import date
from uuid import UUID

from app.core.database import get_connection
from app.repositories.booking_repository import BookingRepository
from app.repositories.seat_repository import SeatRepository
from app.services.seat_service import RunNotFoundError


class SeatConflictError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def select_seats(seats, count, preference, adjacent):
    if len(seats) < count:
        raise SeatConflictError("NO_SEAT")
    if preference is not None:
        letters = "AE" if preference == "window" else "CD"
        matches = [seat for seat in seats if seat["seat_letter"] in letters]
        if not matches:
            raise SeatConflictError("NO_PREFERENCE")
        return matches[:1]
    if adjacent:
        for index in range(len(seats) - count + 1):
            group = seats[index : index + count]
            first = group[0]
            if all(
                seat["car_no"] == first["car_no"]
                and seat["row_no"] == first["row_no"]
                and ord(seat["seat_letter"]) == ord(first["seat_letter"]) + offset
                for offset, seat in enumerate(group)
            ):
                return group
        raise SeatConflictError("NO_ADJACENT_SEATS")
    return seats[:count]


class BookingService:
    def cancel(self, booking_id, body):
        if (
            not isinstance(body, dict)
            or not isinstance(body.get("user_id"), str)
            or not body["user_id"].strip()
        ):
            raise ValueError("user_id is required")
        user_id = body["user_id"]
        with get_connection() as conn, conn.transaction():
            conn.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")
            if (
                conn.execute(
                    "SELECT 1 FROM users WHERE user_id=%s", (user_id,)
                ).fetchone()
                is None
            ):
                raise ValueError("Unknown user_id")
            try:
                identifier = UUID(booking_id)
            except ValueError:
                raise RunNotFoundError("Booking not found") from None
            booking = conn.execute(
                "SELECT train_no, service_date FROM bookings WHERE booking_id=%s AND user_id=%s",
                (identifier, user_id),
            ).fetchone()
            if booking is None:
                raise RunNotFoundError("Booking not found")
            # Same lock order as creation: run first, then recheck the order.
            conn.execute(
                "SELECT 1 FROM train_runs WHERE train_no=%s AND service_date=%s FOR UPDATE",
                (booking["train_no"], booking["service_date"]),
            )
            current = conn.execute(
                "SELECT status FROM bookings WHERE booking_id=%s AND user_id=%s FOR UPDATE",
                (identifier, user_id),
            ).fetchone()
            if current is None:
                raise RunNotFoundError("Booking not found")
            if current["status"] == "cancelled":
                raise SeatConflictError("ALREADY_CANCELLED")
            conn.execute(
                "UPDATE bookings SET status='cancelled', cancelled_at=CURRENT_TIMESTAMP WHERE booking_id=%s",
                (identifier,),
            )
        # Tickets remain intact; occupancy queries ignore the cancelled order.
        return self.search({"user_id": user_id, "booking_id": str(identifier)})[0]

    def search(self, params):
        user_id = params.get("user_id", "")
        if not user_id.strip():
            raise ValueError("user_id is required")
        with get_connection() as conn:
            if (
                conn.execute(
                    "SELECT 1 FROM users WHERE user_id=%s", (user_id,)
                ).fetchone()
                is None
            ):
                raise ValueError("Unknown user_id")
            booking_id = params.get("booking_id")
            if booking_id is not None:
                try:
                    booking_id = UUID(booking_id)
                except ValueError:
                    # IDs that cannot identify a stored UUID are simply no matches.
                    return []
            rows = BookingRepository(conn).for_user(user_id, booking_id)
        bookings = {}
        for row in rows:
            key = str(row["booking_id"])
            if key not in bookings:
                bookings[key] = {
                    "booking_id": key,
                    "user_id": row["user_id"],
                    "train_no": row["train_no"],
                    "date": row["service_date"].isoformat(),
                    "from_station_id": row["from_station_id"],
                    "to_station_id": row["to_station_id"],
                    "departure_time": row["departure_time"].strftime("%H:%M"),
                    "arrival_time": row["arrival_time"].strftime("%H:%M"),
                    "seat_count": 0,
                    "seats": [],
                    "preference": row["preference"],
                    "preference_met": True if row["preference"] else None,
                    "adjacent_met": True if row["adjacent"] else None,
                    "status": row["status"],
                }
            bookings[key]["seats"].append(
                {
                    "seat_id": f"{row['car_no']}-{row['row_no']}{row['seat_letter']}",
                    "car_no": row["car_no"],
                    "row_no": row["row_no"],
                    "seat_letter": row["seat_letter"],
                }
            )
            bookings[key]["seat_count"] += 1
        return list(bookings.values())

    def create(self, body):
        if not isinstance(body, dict):
            raise ValueError("A JSON object is required")
        for field in (
            "user_id",
            "train_no",
            "date",
            "from_station_id",
            "to_station_id",
        ):
            if not isinstance(body.get(field), str) or not body[field].strip():
                raise ValueError(f"{field} must be a nonempty string")
        if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", body["date"]):
            raise ValueError("date must use YYYY-MM-DD")
        day = date.fromisoformat(body["date"])
        count = body.get("seat_count")
        preference = body.get("preference")
        adjacent = body.get("adjacent", False)
        if type(count) is not int or not 1 <= count <= 5:
            raise ValueError("seat_count must be an integer from 1 to 5")
        if preference not in (None, "window", "aisle"):
            raise ValueError("Invalid preference")
        if type(adjacent) is not bool:
            raise ValueError("adjacent must be a boolean")
        if (count > 1 and preference is not None) or (count == 1 and adjacent):
            raise ValueError("Options are incompatible with seat_count")
        train = body["train_no"]
        with get_connection() as conn, conn.transaction():
            # A new snapshot after waiting for the run lock must see the winner's tickets.
            conn.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")
            if (
                conn.execute(
                    "SELECT 1 FROM users WHERE user_id=%s", (body["user_id"],)
                ).fetchone()
                is None
            ):
                raise ValueError("Unknown user_id")
            run = conn.execute(
                "SELECT 1 FROM train_runs WHERE train_no=%s AND service_date=%s FOR UPDATE",
                (train, day),
            ).fetchone()
            if run is None:
                raise RunNotFoundError("Train does not operate on the requested date")
            repository = SeatRepository(conn)
            journey = repository.journey(
                train, body["from_station_id"], body["to_station_id"]
            )
            if journey is None:
                raise ValueError("Stations must be served by the train in travel order")
            seats = select_seats(
                repository.available(train, day, journey["start"], journey["end"]),
                count,
                preference,
                adjacent,
            )
            booking = conn.execute(
                """INSERT INTO bookings
                (user_id,train_no,service_date,from_stop_seq,to_stop_seq,preference,adjacent)
                VALUES (%s,%s,%s,%s,%s,%s,%s) RETURNING booking_id""",
                (
                    body["user_id"],
                    train,
                    day,
                    journey["start"],
                    journey["end"],
                    preference,
                    adjacent,
                ),
            ).fetchone()
            for seat in seats:
                conn.execute(
                    "INSERT INTO tickets (booking_id,train_no,car_no,row_no,seat_letter) VALUES (%s,%s,%s,%s,%s)",
                    (
                        booking["booking_id"],
                        train,
                        seat["car_no"],
                        seat["row_no"],
                        seat["seat_letter"],
                    ),
                )
            result = {
                "booking_id": str(booking["booking_id"]),
                "user_id": body["user_id"],
                "train_no": train,
                "date": day.isoformat(),
                "from_station_id": body["from_station_id"],
                "to_station_id": body["to_station_id"],
                "departure_time": journey["departure_time"].strftime("%H:%M"),
                "arrival_time": journey["arrival_time"].strftime("%H:%M"),
                "seat_count": count,
                "seats": [
                    {"seat_id": f"{s['car_no']}-{s['row_no']}{s['seat_letter']}", **s}
                    for s in seats
                ],
                "preference": preference,
                "preference_met": True if preference else None,
                "adjacent_met": True if adjacent else None,
                "status": "confirmed",
            }
        # Only report success after the entire transaction has committed.
        return result
