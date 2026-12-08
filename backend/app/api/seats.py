from flask import Blueprint, jsonify, request

from app.services.seat_service import SeatService

seats_bp = Blueprint("seats", __name__)
seat_service = SeatService()


@seats_bp.get("/seats")
def available_seats():
    return jsonify(seat_service.available(request.args))
