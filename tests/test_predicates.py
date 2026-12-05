"""Спільні перевірки предикатів (однакові за логікою для status і priority)."""

import copy

import pytest

from app.services import matches_priority, matches_status

ISSUE = {"id": 1, "title": "abc", "status": "IN_PROGRESS", "priority": "high"}

CASES = [
    (matches_status, "status", "IN_PROGRESS", "OPEN", "in_progress"),
    (matches_priority, "priority", "high", "low", "High"),
]


@pytest.mark.parametrize(("fn", "field", "same", "other", "wrong_case"), CASES)
def test_none_means_no_filter(fn, field, same, other, wrong_case):
    assert fn(ISSUE, None) is True


@pytest.mark.parametrize(("fn", "field", "same", "other", "wrong_case"), CASES)
def test_exact_match(fn, field, same, other, wrong_case):
    assert fn(ISSUE, same) is True
    assert fn(ISSUE, other) is False


@pytest.mark.parametrize(("fn", "field", "same", "other", "wrong_case"), CASES)
def test_case_sensitive_and_no_partial_match(fn, field, same, other, wrong_case):
    assert fn(ISSUE, wrong_case) is False
    assert fn(ISSUE, same[:2]) is False
    assert fn(ISSUE, "") is False


@pytest.mark.parametrize(("fn", "field", "same", "other", "wrong_case"), CASES)
def test_input_not_modified(fn, field, same, other, wrong_case):
    issue = copy.deepcopy(ISSUE)
    fn(issue, same)
    fn(issue, other)
    fn(issue, None)
    assert issue == ISSUE
