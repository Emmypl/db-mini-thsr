from flask import Blueprint, jsonify, request

from app.services.schedule_service import ScheduleService

schedules_bp = Blueprint("schedules", __name__)
schedule_service = ScheduleService()


@schedules_bp.get("/schedules")
def search_schedules():
    return jsonify(schedule_service.search(request.args))
