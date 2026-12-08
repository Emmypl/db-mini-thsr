from app.core.database import get_connection
from app.core.validation import parse_date, require_str
from app.repositories.seat_repository import SeatRepository
from app.services.trip import resolve_trip


def seat_dict(s: dict) -> dict:
    return {
        "seat_id": f"{s['car_no']}-{s['row_no']}{s['seat_letter']}",
        "car_no": s["car_no"],
        "row_no": s["row_no"],
        "seat_letter": s["seat_letter"],
    }


class SeatService:
    def available(self, args) -> dict:
        train_no = require_str(args.get("train_no"), "train_no")
        service_date = parse_date(args.get("date"))
        from_id = require_str(args.get("from_station_id"), "from_station_id")
        to_id = require_str(args.get("to_station_id"), "to_station_id")

        with get_connection() as conn:
            trip = resolve_trip(conn, train_no, service_date, from_id, to_id)
            free = SeatRepository(conn).list_available(
                train_no, service_date, trip.from_seq, trip.to_seq
            )
        return {"available_seat_count": len(free), "seats": [seat_dict(s) for s in free]}
