import functools
import inspect

from fastapi.routing import APIRoute
from sqlalchemy.orm import Session


def _release_sessions_after(fn):
    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        finally:
            for value in kwargs.values():
                if isinstance(value, Session):
                    value.close()

    return wrapper


class DBRoute(APIRoute):
    """Closes the request's DB session at the end of a sync endpoint, *inside its worker thread*.

    Why: FastAPI finishes the response (serialization, dependency teardown) after the endpoint returns, and some of
    that needs another threadpool slot. If the session were still holding its connection then, a burst of requests can
    deadlock: every worker thread waits for a connection, and every connection belongs to a finished request waiting
    for a worker thread. Releasing the connection before the thread is given back makes that impossible.
    Endpoints return plain dicts built inside the endpoint, so nothing touches the session afterwards."""

    def __init__(self, path, endpoint, **kwargs):
        if not inspect.iscoroutinefunction(endpoint):
            endpoint = _release_sessions_after(endpoint)
        super().__init__(path, endpoint, **kwargs)
