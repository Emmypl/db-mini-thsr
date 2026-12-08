import logging

from flask import Flask, jsonify
from flask_cors import CORS
from werkzeug.exceptions import HTTPException

from app.api import register_blueprints
from app.core import config
from app.core.errors import ApiError

log = logging.getLogger("app")


def create_app() -> Flask:
    logging.basicConfig(
        level=config.LOG_LEVEL,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    app = Flask(__name__)
    app.json.ensure_ascii = False
    app.json.sort_keys = False
    CORS(app)
    register_blueprints(app)
    register_error_handlers(app)
    return app


def register_error_handlers(app: Flask) -> None:
    """Every error leaves the API as {"error": {"code": ..., "message": ...}}."""

    def body(code: str, message: str):
        return jsonify({"error": {"code": code, "message": message}})

    @app.errorhandler(ApiError)
    def handle_api_error(e: ApiError):
        return body(e.code, e.message), e.status

    @app.errorhandler(HTTPException)  # unknown URL (404), wrong method (405)
    def handle_http_error(e: HTTPException):
        code = "NOT_FOUND" if e.code == 404 else "HTTP_ERROR"
        return body(code, e.description or e.name), e.code

    @app.errorhandler(Exception)  # a bug or DB failure: log it, don't leak details
    def handle_unexpected(e: Exception):
        log.exception("unhandled error")
        return body("INTERNAL_ERROR", "internal server error"), 500
