"""Guarded-tool pattern + input validation helpers.

Design principle for the whole series: an LLM (or any client) can only
call the tools we define, with inputs we validate. There is no endpoint
that runs arbitrary code, arbitrary queries, or arbitrary file access.
Every tool function is wrapped in :func:`guarded`, so a bad input comes
back as a clean ``{"error": ...}`` result instead of a crashed server.

These helpers are dataset-agnostic and are reused by every industry
module under ``datasets/``.
"""

from functools import wraps


class ToolInputError(ValueError):
    """Raised when a tool receives an invalid input.

    The :func:`guarded` wrapper converts this into an error result the
    client can read, instead of letting the server raise.
    """


def require_choice(value, allowed, name):
    """Return ``value`` if it is one of ``allowed``, else raise.

    ``allowed`` may be any container of valid values (list, dict keys...).
    The error message lists the valid options so the caller can self-correct.
    """
    if value not in allowed:
        options = ", ".join(str(a) for a in allowed)
        raise ToolInputError(f"Invalid {name}: {value!r}. Valid options: {options}")
    return value


def require_int_range(value, minimum, maximum, name):
    """Return ``value`` if it is an int within [minimum, maximum]."""
    if not isinstance(value, int) or isinstance(value, bool):
        raise ToolInputError(f"Invalid {name}: {value!r}. Must be a whole number.")
    if value < minimum or value > maximum:
        raise ToolInputError(
            f"Invalid {name}: {value}. Must be between {minimum} and {maximum}."
        )
    return value


def guarded(fn):
    """Wrap a tool function so input errors return ``{"error": ...}``.

    Unexpected exceptions are also caught and reported generically, so a
    single bad call can never take the server down.
    """

    @wraps(fn)
    def wrapper(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except ToolInputError as exc:
            return {"error": str(exc)}
        except Exception as exc:  # defensive: never crash the server
            return {"error": f"Unexpected error in {fn.__name__}: {exc}"}

    return wrapper
