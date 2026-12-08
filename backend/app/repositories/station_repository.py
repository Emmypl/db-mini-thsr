import psycopg


class StationRepository:
    def __init__(self, conn: psycopg.Connection):
        self.conn = conn

    def list_all(self):
        """All stations, north to south."""
        return self.conn.execute(
            "SELECT station_id, name FROM stations ORDER BY seq"
        ).fetchall()

    def exists(self, station_id: str) -> bool:
        row = self.conn.execute(
            "SELECT 1 FROM stations WHERE station_id = %s", (station_id,)
        ).fetchone()
        return row is not None
