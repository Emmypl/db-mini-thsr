from flask import Blueprint, jsonify

from app.services.station_service import StationService

stations_bp = Blueprint("stations", __name__)
station_service = StationService()


@stations_bp.get("/stations")
def list_stations():
    return jsonify(station_service.list_stations())
