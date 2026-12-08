from dataclasses import dataclass

import psycopg

from app.core.errors import invalid, not_found
from app.repositories.station_repository import StationRepository
from app.repositories.train_repository import TrainRepository


@dataclass
class Trip:
    from_seq: int
    to_seq: int
    departure_time: object
    arrival_time: object


def resolve_trip(conn: psycopg.Connection, train_no, service_date, from_id, to_id) -> Trip:
    """422 for bad stations/order, 404 if the train does not run that day."""
    if from_id == to_id:
        raise invalid("from_station_id and to_station_id must be different")
    stations = StationRepository(conn)
    if not stations.exists(from_id) or not stations.exists(to_id):
        raise invalid("station does not exist")

    trains = TrainRepository(conn)
    if not trains.run_exists(train_no, service_date):
        raise not_found("train does not run on this date")

    fs = trains.get_stop(train_no, from_id)
    ts = trains.get_stop(train_no, to_id)
    if fs is None or ts is None:
        raise invalid("train does not stop at the given station")
    if fs["stop_seq"] >= ts["stop_seq"]:
        raise invalid("destination must come after origin in the train's direction")
    return Trip(fs["stop_seq"], ts["stop_seq"], fs["stop_time"], ts["stop_time"])
