from app.core.database import get_connection
from app.repositories.station_repository import StationRepository


class StationService:
    def list_stations(self):
        with get_connection() as conn:
            return StationRepository(conn).list_all()
