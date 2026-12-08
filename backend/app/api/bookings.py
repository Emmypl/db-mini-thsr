from flask import Blueprint, jsonify

from app.api._http import json_body
from app.services.booking_service import BookingService

bookings_bp = Blueprint("bookings", __name__)
booking_service = BookingService()


@bookings_bp.post("/bookings")
def create_booking():
    return jsonify(booking_service.create(json_body()))
