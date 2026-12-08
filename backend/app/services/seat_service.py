import re
from datetime import date

from app.core.database import get_connection
from app.repositories.seat_repository import SeatRepository


class RunNotFoundError(Exception):
    pass


class SeatService:
    def search(self, params) -> dict:
        train = params.get("train_no", "")
        raw_date = params.get("date", "")
        origin = params.get("from_station_id", "")
        destination = params.get("to_station_id", "")
        if not train.strip():
            raise ValueError("train_no is required")
        if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", raw_date):
            raise ValueError("date must use YYYY-MM-DD")
        day = date.fromisoformat(raw_date)
        if not origin or not destination or origin == destination:
            raise ValueError("Two different station IDs are required")
        with get_connection() as conn:
            repository = SeatRepository(conn)
            if not repository.run_exists(train, day):
                raise RunNotFoundError("Train does not operate on the requested date")
            journey = repository.journey(train, origin, destination)
            if journey is None:
                raise ValueError("Stations must be served by the train in travel order")
            rows = repository.available(train, day, journey["start"], journey["end"])
        seats = [
            {"seat_id": f"{row['car_no']}-{row['row_no']}{row['seat_letter']}", **row}
            for row in rows
        ]
        return {"available_seat_count": len(seats), "seats": seats}
