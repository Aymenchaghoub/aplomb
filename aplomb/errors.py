"""Errors shown to the reader. The message is in French and says what to do next."""

from __future__ import annotations


class AplombError(Exception):
    """An expected failure, with a stable code for the interface and a message for the reader."""

    status = 400

    def __init__(self, code: str, message: str, **details: object) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.details = details

    def as_dict(self) -> dict:
        return {"code": self.code, "message": self.message, **self.details}


class NotFoundError(AplombError):
    status = 404


class UnavailableError(AplombError):
    status = 503


class Cancelled(Exception):  # noqa: N818 - not an error: the reader asked for it
    """The reader cancelled the import."""
