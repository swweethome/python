from unittest.mock import Mock

import pytest

from bankscope.analysis import Verdict
from bankscope.config import Config
from bankscope.scenarios.consistency import (
    has_duplicates,
    poll_events,
    run
)


def test_no_duplicates():
    events = [
        {"event_id": "event_1"},
        {"event_id": "event_2"},
        {"event_id": "event_3"}
    ]

    assert not has_duplicates(events)


def test_duplicates():
    events = [
        {"event_id": "event_1"},
        {"event_id": "event_2"},
        {"event_id": "event_1"}
    ]

    assert has_duplicates(events)


def test_empty_events():
    assert not has_duplicates([])


def test_single_event():
    assert not has_duplicates([
        {"event_id": "event_1"}
    ])


def test_all_events_duplicated():
    events = [
        {"event_id": "event_1"},
        {"event_id": "event_1"},
        {"event_id": "event_1"}
    ]

    assert has_duplicates(events)


def test_same_task_different_events():
    events = [
        {"event_id": "event_1", "task_id": 1},
        {"event_id": "event_2", "task_id": 1}
    ]

    assert not has_duplicates(events)


def test_same_event_different_tasks():
    events = [
        {"event_id": "event_1", "task_id": 1},
        {"event_id": "event_1", "task_id": 2}
    ]

    assert has_duplicates(events)


def test_duplicates_preserve_input():
    events = [
        {"event_id": "event_1"},
        {"event_id": "event_2"}
    ]

    original = events.copy()

    has_duplicates(events)

    assert events == original


def test_poll_events_immediate():
    events = [
        {"event_id": "event_1"}
    ]

    fetch = Mock(return_value=events)

    result = poll_events(
        fetch,
        minimum=1,
        timeout=1
    )

    assert result == events
    fetch.assert_called_once()


def test_poll_events_multiple():
    events = [
        {"event_id": "event_1"},
        {"event_id": "event_2"},
        {"event_id": "event_3"}
    ]

    fetch = Mock(return_value=events)

    result = poll_events(
        fetch,
        minimum=3,
        timeout=1
    )

    assert len(result) == 3


def test_poll_events_delayed():
    events = [
        {"event_id": "event_1"}
    ]

    fetch = Mock(
        side_effect=[
            [],
            events
        ]
    )

    result = poll_events(
        fetch,
        minimum=1,
        timeout=2
    )

    assert result == events
    assert fetch.call_count == 2


def test_poll_events_gradual():
    events = [
        {"event_id": "event_1"},
        {"event_id": "event_2"}
    ]

    fetch = Mock(
        side_effect=[
            [],
            events[:1],
            events
        ]
    )

    result = poll_events(
        fetch,
        minimum=2,
        timeout=3
    )

    assert result == events
    assert fetch.call_count == 3


def test_poll_events_more_than_minimum():
    events = [
        {"event_id": "event_1"},
        {"event_id": "event_2"}
    ]

    fetch = Mock(return_value=events)

    result = poll_events(
        fetch,
        minimum=1,
        timeout=1
    )

    assert result == events


def test_poll_events_timeout():
    fetch = Mock(return_value=[])

    result = poll_events(
        fetch,
        minimum=1,
        timeout=0.1
    )

    assert result == []


@pytest.mark.parametrize(
    "profile, confirmation",
    [
        ("safe", False),
        ("safe", True),
        ("full", False)
    ]
)
def test_consistency_without_confirmation(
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


def test_consistency_without_config():
    transport = Mock()

    results = run(transport)

    assert len(results) == 1
    assert results[0].verdict == Verdict.SKIP

    transport.request.assert_not_called()


def test_consistency_network_error():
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