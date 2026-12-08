from flask import Blueprint, jsonify, request
from werkzeug.exceptions import BadRequest, UnsupportedMediaType

from app.services.booking_service import BookingService, SeatConflictError
from app.services.seat_service import RunNotFoundError

bookings_bp = Blueprint("bookings", __name__)
booking_service = BookingService()


@bookings_bp.get("/bookings")
def list_bookings():
    try:
        result = booking_service.search(request.args)
    except ValueError as error:
        return jsonify(
            {"error": {"code": "INVALID_PARAMETER", "message": str(error)}}
        ), 422
    return jsonify(result)


@bookings_bp.post("/bookings")
def create_booking():
    return booking_request(booking_service.create)


@bookings_bp.post("/bookings/<booking_id>/cancel")
def cancel_booking(booking_id):
    return booking_request(lambda body: booking_service.cancel(booking_id, body))


def booking_request(action):
    try:
        body = request.get_json()
    except (BadRequest, UnsupportedMediaType):
        return jsonify(
            {"error": {"code": "INVALID_JSON", "message": "Valid JSON is required"}}
        ), 400
    try:
        result = action(body)
    except ValueError as error:
        return jsonify(
            {"error": {"code": "INVALID_PARAMETER", "message": str(error)}}
        ), 422
    except RunNotFoundError as error:
        return jsonify({"error": {"code": "NOT_FOUND", "message": str(error)}}), 404
    except SeatConflictError as error:
        return jsonify({"error": {"code": error.code, "message": str(error)}}), 409
    return jsonify(result)
