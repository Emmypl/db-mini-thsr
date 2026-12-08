import uuid

from app.core.database import get_connection
from app.core.errors import ApiError, invalid, not_found
from app.core.validation import parse_date, require_str
from app.repositories.booking_repository import BookingRepository
from app.repositories.seat_repository import SeatRepository
from app.repositories.train_repository import TrainRepository
from app.repositories.user_repository import UserRepository
from app.services.seat_allocator import pick_seats
from app.services.seat_service import seat_dict
from app.services.trip import resolve_trip


def _to_uuid(value):
    """booking_id is a UUID column; a malformed id can never match -> None."""
    try:
        return uuid.UUID(str(value))
    except ValueError:
        return None


def booking_response(b: dict) -> dict:
    """DB row (+ seats) -> the booking JSON from the API contract."""
    return {
        "booking_id": str(b["booking_id"]),
        "user_id": b["user_id"],
        "train_no": b["train_no"],
        "date": b["service_date"].isoformat(),
        "from_station_id": b["from_station_id"],
        "to_station_id": b["to_station_id"],
        "departure_time": b["departure_time"].strftime("%H:%M"),
        "arrival_time": b["arrival_time"].strftime("%H:%M"),
        "seat_count": len(b["seats"]),
        "seats": [seat_dict(s) for s in b["seats"]],
        "preference": b["preference"],
        # a stored order is always one that succeeded: requested == met
        "preference_met": True if b["preference"] is not None else None,
        "adjacent_met": True if b["adjacent"] else None,
        "status": b["status"],
    }


def _validate_create(data) -> dict:
    if not isinstance(data, dict):
        raise invalid("request body must be a JSON object")

    req = {
        "user_id": require_str(data.get("user_id"), "user_id"),
        "train_no": require_str(data.get("train_no"), "train_no"),
        "from_station_id": require_str(data.get("from_station_id"), "from_station_id"),
        "to_station_id": require_str(data.get("to_station_id"), "to_station_id"),
        "date": parse_date(data.get("date")),
    }

    count = data.get("seat_count")
    # bool is a subclass of int in Python, so reject it explicitly
    if not isinstance(count, int) or isinstance(count, bool) or not 1 <= count <= 5:
        raise invalid("seat_count must be an integer from 1 to 5")
    req["seat_count"] = count

    preference = data.get("preference")
    if preference is not None and preference not in ("window", "aisle"):
        raise invalid("preference must be window, aisle or null")
    adjacent = data.get("adjacent")
    if adjacent is None:
        adjacent = False
    if not isinstance(adjacent, bool):
        raise invalid("adjacent must be a boolean")

    if count > 1 and preference is not None:
        raise invalid("preference only applies to a single ticket")
    if count == 1 and adjacent:
        raise invalid("adjacent only applies to 2 or more tickets")
    req["preference"] = preference
    req["adjacent"] = adjacent
    return req


class BookingService:
    def create(self, data) -> dict:
        """POST /bookings: validate, then allocate seats in ONE transaction."""
        req = _validate_create(data)

        with get_connection() as conn:
            if not UserRepository(conn).exists(req["user_id"]):
                raise invalid("user does not exist")
            trip = resolve_trip(
                conn, req["train_no"], req["date"],
                req["from_station_id"], req["to_station_id"],
            )

            trains = TrainRepository(conn)
            seats_repo = SeatRepository(conn)
            bookings = BookingRepository(conn)

            # BEGIN ... COMMIT. Any exception inside the block -> ROLLBACK, so a
            # failed booking never leaves a booking row, a ticket or a held seat.
            with conn.transaction():
                # (1) SERIALIZE: only one booking per train+date passes this line at a
                #     time. Others wait here until the holder commits or rolls back.
                trains.lock_run(req["train_no"], req["date"])

                # (2) Read free seats AFTER the lock. READ COMMITTED gives each statement
                #     a fresh snapshot, so we see what the previous holder committed.
                free = seats_repo.list_available(
                    req["train_no"], req["date"], trip.from_seq, trip.to_seq
                )

                # (3) Decide (raises NO_SEAT / NO_PREFERENCE / NO_ADJACENT_SEATS)
                chosen = pick_seats(
                    free, req["seat_count"], req["preference"], req["adjacent"]
                )

                # (4) Write the order and ALL its tickets together
                booking_id = bookings.insert(
                    req["user_id"], req["train_no"], req["date"],
                    trip.from_seq, trip.to_seq, req["preference"], req["adjacent"],
                )
                bookings.insert_tickets(booking_id, req["train_no"], chosen)

            return booking_response(bookings.find(req["user_id"], booking_id)[0])
    def list_for_user(self, args) -> list[dict]:
        """GET /bookings?user_id=...[&booking_id=...]"""
        user_id = require_str(args.get("user_id"), "user_id")
        raw_id = args.get("booking_id")

        with get_connection() as conn:
            if not UserRepository(conn).exists(user_id):
                raise invalid("user does not exist")
            booking_id = None
            if raw_id:
                booking_id = _to_uuid(raw_id)
                if booking_id is None:
                    return []   # a malformed id cannot exist -> 200 with []
            rows = BookingRepository(conn).find(user_id, booking_id)
        return [booking_response(b) for b in rows]

    def cancel(self, raw_booking_id: str, data) -> dict:
        """POST /bookings/{id}/cancel: the whole order, never a single ticket."""
        if not isinstance(data, dict):
            raise invalid("request body must be a JSON object")
        user_id = require_str(data.get("user_id"), "user_id")
        booking_id = _to_uuid(raw_booking_id)
        if booking_id is None:
            raise not_found("booking not found")

        with get_connection() as conn:
            bookings = BookingRepository(conn)
            with conn.transaction():
                # Lock the row: two simultaneous cancels -> the second waits, then
                # sees 'cancelled' and gets ALREADY_CANCELLED instead of cancelling twice.
                row = bookings.lock_owned(booking_id, user_id)
                if row is None:   # does not exist OR belongs to someone else
                    raise not_found("booking not found")
                if row["status"] == "cancelled":
                    raise ApiError(409, "ALREADY_CANCELLED", "訂單已經取消")
                bookings.mark_cancelled(booking_id)
            return booking_response(bookings.find(user_id, booking_id)[0])
