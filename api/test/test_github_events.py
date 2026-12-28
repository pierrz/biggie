"""
The /events routes, on documents of the shape the orchestrator writes into Mongo.
They need Mongo, with no event in it.
"""

from datetime import datetime, timedelta, timezone

import pytest
from config import diagrams_dir, main_config
from fastapi.testclient import TestClient
from src.db.mongo.mongo_db import init_pymongo_client

# invented: GitHub allows no underscore in an account name
HELLO = "invented_owner/hello"
OTHER = "invented_owner/other"
START = datetime(2026, 1, 2, 3, 0, 0)


def event(number: int, event_type: str, repo_name: str, seconds: int) -> dict:
    """One stored event, the given time after the first one."""
    return {
        "event_id": str(900000000000 + number),
        "type": event_type,
        "public": "true",
        "created_at": START + timedelta(seconds=seconds),
        "actor_id": 999000000101,
        "actor_login": "invented_owner",
        "actor_display_login": "invented_owner",
        "actor_gravatar_id": "",
        "actor_url": "https://api.github.com/users/invented_owner",
        "actor_avatar_url": "https://avatars.githubusercontent.com/u/999000000101?",
        "repo_id": 999000000202,
        "repo_name": repo_name,
        "repo_url": f"https://api.github.com/repos/{repo_name}",
    }


# the pull requests of HELLO are 60, 120 and 240 seconds apart: 140 on average
HELLO_PRS = [
    event(number, "PullRequestEvent", HELLO, seconds)
    for number, seconds in enumerate((0, 60, 180, 420), start=1)
]
EVENTS = HELLO_PRS + [
    event(5, "WatchEvent", HELLO, 500),
    event(6, "PullRequestEvent", OTHER, 30),
    event(7, "IssuesEvent", OTHER, 40),
]


@pytest.fixture
def events_collection():
    """The events collection, which has to be empty: the counts below are exact."""
    client = init_pymongo_client()
    collection = client[main_config.DB_NAME]["events"]
    assert (
        collection.count_documents({}) == 0
    ), "run these tests on a database with no event"
    yield collection
    collection.delete_many({})  # only what the test inserted
    client.close()


@pytest.fixture
def stored_events(events_collection):
    events_collection.insert_many([dict(document) for document in EVENTS])


@pytest.fixture
def diagrams():
    """Lets a test write diagrams, and removes them afterwards."""
    before = set(diagrams_dir.glob("*.html"))
    yield
    for path in set(diagrams_dir.glob("*.html")) - before:
        path.unlink()


def get(client: TestClient, route: str, **params):
    return client.get(f"/events/{route}", params=params)


@pytest.mark.parametrize(
    "route, params",
    [
        ("counts", {}),
        ("count", {"repo_name": HELLO}),
        ("count_per_type/all", {}),
        ("count_per_type", {"repo_name": HELLO}),
        ("pr_average_delta", {"repo_name": HELLO}),
        ("pr_deltas_timeline", {"repo_name": HELLO}),
        ("details", {"repo_name": HELLO}),
        ("dashboard", {}),
    ],
)
def test_without_data_every_route_answers_404(client, events_collection, route, params):
    assert get(client, route, **params).status_code == 404


def test_counts(client, stored_events):
    response = get(client, "counts")

    assert response.status_code == 200
    assert response.json() == {
        "repository_list": [
            {"name": HELLO, "count": 4},
            {"name": OTHER, "count": 1},
        ]
    }


def test_counts_with_a_limit(client, stored_events):
    assert get(client, "counts", limit=1).json() == {
        "repository_list": [{"name": HELLO, "count": 4}]
    }


def test_counts_beyond_one_batch_of_mongo(client, events_collection):
    # Mongo sends 101 results at once: the rest is read with a second request
    events_collection.insert_many(
        [event(n, "PullRequestEvent", f"invented_owner/repo{n}", n) for n in range(150)]
    )

    response = get(client, "counts", limit=150)

    assert len(response.json()["repository_list"]) == 150


def test_count(client, stored_events):
    assert get(client, "count", repo_name=HELLO).json() == {"name": HELLO, "count": 4}


def counts_by_type(response):
    assert response.status_code == 200
    return {
        entry["type"]: entry["count"] for entry in response.json()["count_per_type"]
    }


def test_count_per_type_of_every_repository(client, stored_events):
    assert counts_by_type(get(client, "count_per_type/all")) == {
        "PullRequestEvent": 5,
        "WatchEvent": 1,
        "IssuesEvent": 1,
    }


def test_count_per_type_of_one_repository(client, stored_events):
    assert counts_by_type(get(client, "count_per_type", repo_name=HELLO)) == {
        "PullRequestEvent": 4,
        "WatchEvent": 1,
    }


@pytest.mark.parametrize(
    "route, params",
    [("count_per_type/all", {}), ("count_per_type", {"repo_name": HELLO})],
)
def test_offset_leaves_out_what_is_newer(client, events_collection, route, params):
    # as the code is: an offset of N minutes counts the events at least N minutes old
    recent = event(8, "PullRequestEvent", HELLO, 0)
    recent["created_at"] = datetime.now(timezone.utc)
    events_collection.insert_many([dict(document) for document in HELLO_PRS] + [recent])

    def pull_requests(offset):
        return counts_by_type(get(client, route, offset=offset, **params))[
            "PullRequestEvent"
        ]

    assert pull_requests(0) == 5
    assert pull_requests(60) == 4
    nothing_that_old = 10_000_000  # minutes, about 19 years
    assert get(client, route, offset=nothing_that_old, **params).status_code == 404


def test_pr_average_delta(client, stored_events):
    assert get(client, "pr_average_delta", repo_name=HELLO).json() == {
        "pr_average_time_in_seconds": 140.0
    }


def test_pr_average_delta_needs_two_pull_requests(client, stored_events):
    assert get(client, "pr_average_delta", repo_name=OTHER).status_code == 404


def test_pr_average_delta_ignores_the_storage_order(client, events_collection):
    # newest first, the order of the GitHub feed
    events_collection.insert_many([dict(document) for document in reversed(HELLO_PRS)])

    assert get(client, "pr_average_delta", repo_name=HELLO).json() == {
        "pr_average_time_in_seconds": 140.0
    }


def test_timeline(client, stored_events, diagrams):
    response = get(client, "pr_deltas_timeline", repo_name=HELLO)

    assert response.status_code == 200
    assert "PR deltas timeline" in response.text
    assert HELLO.split("/")[1] in response.text


def test_dashboard(client, stored_events):
    response = get(client, "dashboard")

    assert response.status_code == 200
    assert HELLO in response.text and OTHER in response.text


def test_details(client, stored_events, diagrams):
    response = get(client, "details", repo_name=HELLO)

    assert response.status_code == 200
    assert "4 PRs with an average interval of 140.0 seconds" in response.text
    assert "PR deltas timeline" in response.text
