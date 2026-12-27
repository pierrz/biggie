"""
The task which loads the downloaded events into Mongo, through Spark.
It needs the Spark cluster and Mongo.
"""

import json
from datetime import datetime
from test.event_samples import OWNER, REPO_NAME, raw_event

import pytest
from config import main_config
from src.commons import names as ns
from src.db.mongo.mongo_db import init_pymongo_client
from src.tasks.github_events.github_events_data_acquisition import (
    run_github_events_data_acquisition,
)
from src.tasks.github_events.github_events_load import run_load_events

EVENT_IDS = ["900000000001", "900000000002", "900000000003"]


@pytest.fixture
def events_collection():
    """The events collection, without the events of these tests before and after."""
    client = init_pymongo_client()
    collection = client[main_config.DB_NAME][ns.events]
    ours = {"event_id": {"$in": EVENT_IDS}}
    collection.delete_many(ours)
    yield collection
    collection.delete_many(ours)
    client.close()


def stored_document(event_id, event_type):
    """What Mongo holds for one of the invented events: flat, without payload and org."""
    return {
        "event_id": event_id,
        "type": event_type,
        "public": "true",
        "created_at": datetime(2026, 1, 2, 3, 4, 5),
        "actor_id": 999000000101,
        "actor_login": OWNER,
        "actor_display_login": OWNER,
        "actor_gravatar_id": "",
        "actor_url": f"https://api.github.com/users/{OWNER}",
        "actor_avatar_url": "https://avatars.githubusercontent.com/u/999000000101?",
        "repo_id": 999000000202,
        "repo_name": REPO_NAME,
        "repo_url": f"https://api.github.com/repos/{REPO_NAME}",
    }


def test_from_the_feed_to_mongo(github_feed, event_dirs, events_collection):
    """
    Downloads two pages, loads them, and reads back what was stored
    """

    github_feed.pages = [
        [raw_event("900000000001", with_org=True)],
        [raw_event("900000000002", "WatchEvent")],
    ]
    page_range = run_github_events_data_acquisition()

    assert run_load_events(page_range) == [2, 2]

    stored = {
        document["event_id"]: document
        for document in events_collection.find(
            {"event_id": {"$in": EVENT_IDS}}, {"_id": False}
        )
    }
    assert stored == {
        "900000000001": stored_document("900000000001", "PullRequestEvent"),
        "900000000002": stored_document("900000000002", "WatchEvent"),
    }
    assert list(event_dirs.github_in.iterdir()) == []
    assert len(list(event_dirs.github_out.iterdir())) == 2


@pytest.fixture
def rejected_file(event_dirs):
    """A downloaded page which Spark refuses: a text where the schema wants a number."""
    event_dirs.github_in.mkdir(parents=True)
    path = event_dirs.github_in / "page-0.json"
    event = raw_event("900000000003", actor_id="not-a-number")
    path.write_text(json.dumps([event]), encoding="utf8")
    return path


def test_rejected_data_stays_for_later(rejected_file, events_collection):
    try:
        run_load_events(1)
    except Exception:  # pylint: disable=W0718
        pass  # whether the task may fail is the matter of the next test

    assert rejected_file.exists()
    assert events_collection.count_documents({"event_id": "900000000003"}) == 0


@pytest.mark.xfail(
    strict=True,
    raises=pytest.fail.Exception,  # "did not raise", and nothing else
    reason="defect: the Spark error is only logged, and the task reports success",
)
def test_the_task_fails_when_nothing_is_written(rejected_file, events_collection):
    with pytest.raises(Exception):
        run_load_events(1)
