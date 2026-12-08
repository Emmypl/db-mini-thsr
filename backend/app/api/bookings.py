from flask import Blueprint, jsonify, request

from app.api._http import json_body
from app.services.booking_service import BookingService

bookings_bp = Blueprint("bookings", __name__)
booking_service = BookingService()


@bookings_bp.post("/bookings")
def create_booking():
    return jsonify(booking_service.create(json_body()))


@bookings_bp.get("/bookings")
def list_bookings():
    return jsonify(booking_service.list_for_user(request.args))


@bookings_bp.post("/bookings/<booking_id>/cancel")
def cancel_booking(booking_id: str):
    return jsonify(booking_service.cancel(booking_id, json_body()))
