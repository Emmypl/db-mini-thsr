import json

from flask import request

from app.core.errors import ApiError


def json_body():
    """Empty body -> {} (service then answers 422 for missing fields);
    unparseable body -> 400 INVALID_JSON."""
    raw = request.get_data(as_text=True)
    if not raw.strip():
        return {}
    try:
        return json.loads(raw)
    except ValueError:
        raise ApiError(400, "INVALID_JSON", "請求 JSON 無法解析") from None
