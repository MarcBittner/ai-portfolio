class Forbidden(Exception):
    status = 403


class NotFound(Exception):
    status = 404


class Invalid(Exception):
    status = 422
