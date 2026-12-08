from flask import Blueprint, jsonify, request

from app.services.seat_service import RunNotFoundError, SeatService

seats_bp = Blueprint("seats", __name__)
seat_service = SeatService()


@seats_bp.get("/seats")
def list_seats():
    try:
        result = seat_service.search(request.args)
    except ValueError as error:
        return jsonify(
            {"error": {"code": "INVALID_PARAMETER", "message": str(error)}}
        ), 422
    except RunNotFoundError as error:
        return jsonify({"error": {"code": "NOT_FOUND", "message": str(error)}}), 404
    return jsonify(result)
