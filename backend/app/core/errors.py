class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


def invalid(message: str) -> ApiError:
    """422 INVALID_PARAMETER"""
    return ApiError(422, "INVALID_PARAMETER", message)


def not_found(message: str) -> ApiError:
    """404 NOT_FOUND"""
    return ApiError(404, "NOT_FOUND", message)
