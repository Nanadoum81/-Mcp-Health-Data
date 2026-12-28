"""Tests for the reusable core: validation helpers + guarded wrapper."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest

from core.guard import ToolInputError, guarded, require_choice, require_int_range


def test_require_choice_accepts_valid():
    assert require_choice("age", ["age", "sex"], "factor") == "age"


def test_require_choice_rejects_invalid():
    with pytest.raises(ToolInputError):
        require_choice("zipcode", ["age", "sex"], "factor")


def test_require_int_range():
    assert require_int_range(5, 1, 10, "n") == 5
    with pytest.raises(ToolInputError):
        require_int_range(0, 1, 10, "n")
    with pytest.raises(ToolInputError):
        require_int_range(11, 1, 10, "n")
    with pytest.raises(ToolInputError):
        require_int_range(True, 1, 10, "n")  # bool is not a valid count


def test_guarded_returns_error_dict_instead_of_raising():
    @guarded
    def bad_tool():
        raise ToolInputError("nope")

    assert bad_tool() == {"error": "nope"}


def test_guarded_passes_through_good_results():
    @guarded
    def good_tool():
        return {"ok": True}

    assert good_tool() == {"ok": True}
