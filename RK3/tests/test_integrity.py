from unittest.mock import Mock

import pytest

from bankscope.analysis import Verdict
from bankscope.config import Config
from bankscope.scenarios.integrity import (
    TRACKED_FIELDS,
    snapshot,
    changed_fields,
    run
)


@pytest.fixture
def sample_task():
    return {
        "id": 1,
        "title": "Test task",
        "description": "Original description",
        "status": "new",
        "assignee": None,
        "to_department": 2,
        "priority": "medium",
        "deadline": None,
        "updated_at": "2026-12-01T10:00:00",
        "version": 1
    }


def test_snapshot(sample_task):
    result = snapshot(sample_task)

    assert result == {
        field: sample_task[field]
        for field in TRACKED_FIELDS
    }


def test_snapshot_excludes_untracked_fields(sample_task):
    sample_task["extra_field"] = "ignored"

    result = snapshot(sample_task)

    assert "id" not in result
    assert "extra_field" not in result


def test_snapshot_empty():
    assert snapshot({}) == {}


def test_snapshot_missing_version(sample_task):
    del sample_task["version"]

    result = snapshot(sample_task)

    assert "version" not in result
    assert result["status"] == "new"


def test_snapshot_preserves_none(sample_task):
    result = snapshot(sample_task)

    assert "assignee" in result
    assert result["assignee"] is None
    assert result["deadline"] is None


def test_snapshot_independence(sample_task):
    result = snapshot(sample_task)

    sample_task["status"] = "done"

    assert result["status"] == "new"


def test_no_changes(sample_task):
    before = snapshot(sample_task)
    after = snapshot(sample_task)

    assert changed_fields(before, after) == []


@pytest.mark.parametrize(
    "field, new_value",
    [
        ("status", "done"),
        ("assignee", 5),
        ("to_department", 3),
        ("description", "Changed description"),
        ("title", "Changed title"),
        ("priority", "critical"),
        ("deadline", "2026-12-30T12:00:00"),
        ("updated_at", "2026-12-01T11:00:00"),
        ("version", 2)
    ]
)
def test_single_field_change(
    sample_task,
    field,
    new_value
):
    before = snapshot(sample_task)

    sample_task[field] = new_value

    after = snapshot(sample_task)

    assert changed_fields(before, after) == [field]


def test_multiple_changes(sample_task):
    before = snapshot(sample_task)

    sample_task["status"] = "in_progress"
    sample_task["assignee"] = 10
    sample_task["version"] = 2

    after = snapshot(sample_task)

    assert changed_fields(before, after) == [
        "assignee",
        "status",
        "version"
    ]


def test_removed_field():
    before = {"status": "new"}
    after = {}

    assert changed_fields(before, after) == ["status"]


def test_added_field():
    before = {}
    after = {"version": 1}

    assert changed_fields(before, after) == ["version"]


def test_removed_null_field():
    before = {"assignee": None}
    after = {}

    assert changed_fields(before, after) == ["assignee"]


def test_added_null_field():
    before = {}
    after = {"assignee": None}

    assert changed_fields(before, after) == ["assignee"]


def test_empty_snapshots():
    assert changed_fields({}, {}) == []


def test_untracked_field_change(sample_task):
    before = snapshot(sample_task)

    sample_task["id"] = 999

    after = snapshot(sample_task)

    assert changed_fields(before, after) == []


@pytest.mark.parametrize(
    "profile, confirmation",
    [
        ("safe", False),
        ("safe", True),
        ("full", False)
    ]
)
def test_integrity_without_confirmation(
    profile,
    confirmation
):
    transport = Mock()

    config = Config(
        profile=profile,
        confirm_disposable_db=confirmation
    )

    results = run(
        transport,
        config=config
    )

    assert len(results) == 1
    assert results[0].verdict == Verdict.SKIP

    transport.request.assert_not_called()


def test_integrity_without_config():
    transport = Mock()

    results = run(transport)

    assert len(results) == 1
    assert results[0].verdict == Verdict.SKIP

    transport.request.assert_not_called()


def test_integrity_network_error():
    transport = Mock()

    transport.request.side_effect = RuntimeError(
        "Synthetic network error"
    )

    config = Config(
        profile="full",
        confirm_disposable_db=True
    )

    results = run(
        transport,
        login="test_user",
        password="synthetic_password",
        config=config
    )

    assert len(results) == 1
    assert results[0].verdict == Verdict.ERROR