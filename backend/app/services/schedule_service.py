from app.core.database import get_connection
from app.core.errors import invalid
from app.core.validation import check_time, parse_date, require_str
from app.repositories.station_repository import StationRepository
from app.repositories.train_repository import TrainRepository


def _hhmm(t) -> str:
    return t.strftime("%H:%M")


class ScheduleService:
    def search(self, args) -> list[dict]:
        service_date = parse_date(args.get("date"))
        from_id = require_str(args.get("from_station_id"), "from_station_id")
        to_id = require_str(args.get("to_station_id"), "to_station_id")
        time_from = args.get("departure_time_from") or None
        time_to = args.get("departure_time_to") or None
        if time_from is not None:
            check_time(time_from, "departure_time_from")
        if time_to is not None:
            check_time(time_to, "departure_time_to")
        if from_id == to_id:
            raise invalid("from_station_id and to_station_id must be different")

        with get_connection() as conn:
            stations = StationRepository(conn)
            if not stations.exists(from_id) or not stations.exists(to_id):
                raise invalid("station does not exist")
            rows = TrainRepository(conn).search_schedules(
                service_date, from_id, to_id, time_from, time_to
            )

        # a date outside the operating period has no train_runs -> []
        return [
            {
                "train_no": r["train_no"],
                "date": service_date.isoformat(),
                "departure_time": _hhmm(r["departure_time"]),
                "arrival_time": _hhmm(r["arrival_time"]),
                "remain_seats": r["remain_seats"],
            }
            for r in rows
        ]
