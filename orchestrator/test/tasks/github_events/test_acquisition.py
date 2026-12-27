"""
The task which downloads the Github events into files
"""

from test.event_samples import raw_event

from src.commons.utils import load_json  # pylint: disable=E0611
from src.tasks.github_events.github_events_data_acquisition import (
    run_github_events_data_acquisition,
)


def test_one_file_per_page_with_the_kept_types_only(github_feed, event_dirs):
    """
    The task returns the number of pages, which the next tasks of the chain receive
    """

    github_feed.pages = [
        [raw_event("1", "PushEvent"), raw_event("2", "PullRequestEvent")],
        [raw_event("3", "WatchEvent", with_org=True)],
    ]

    assert run_github_events_data_acquisition() == 2

    files = sorted(event_dirs.github_in.iterdir())
    assert [[event["id"] for event in load_json(file)] for file in files] == [
        ["2"],
        ["3"],
    ]


def test_nothing_is_written_when_rate_limited(github_feed, event_dirs):
    """
    No page is known, so the task gives up
    """

    github_feed.rate_limited = True

    assert run_github_events_data_acquisition() is None
    assert list(event_dirs.github_in.iterdir()) == []
