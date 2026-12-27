"""
Harvester tests for the Github events section
"""

from test.event_samples import raw_event

import pytest
from config import harvester_config
from src.harvester.commons import asyncio_operations
from src.harvester.commons.asyncio_operations import download_github_events
from src.harvester.github_events.auth_parameters import github_params
from src.harvester.github_events.github_events_urls import get_events_urls


def feed_pages(sizes):
    """One page of invented events per size."""
    return [
        [raw_event(f"9000{page:02}{index:04}") for index in range(size)]
        for page, size in enumerate(sizes)
    ]


@pytest.mark.asyncio
async def test_events_urls_follow_the_last_page(github_feed):
    """
    One url per page the feed announces, asked for with the token
    :return: does its thing
    """

    github_feed.pages = feed_pages([1, 1, 1])

    urls = await get_events_urls()

    base = f"https://api.github.com/events?per_page={harvester_config.PER_PAGE}"
    assert urls == [f"{base}&page={page}" for page in (1, 2, 3)]
    _, headers = github_feed.requests[0]
    assert headers["Authorization"] == f"token {harvester_config.TOKEN_GITHUB_API}"


@pytest.mark.asyncio
@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="defect: only the last character of the last page number is read, so 15 pages count as 5",
)
async def test_events_urls_cover_every_page(github_feed):
    """
    The live feed announces 15 pages of 20 events
    :return: does its thing
    """

    github_feed.pages = feed_pages([1] * 15)

    assert len(await get_events_urls()) == 15


@pytest.mark.asyncio
async def test_events_urls_when_rate_limited(github_feed):
    """
    A refused request gives no url at all
    :return: does its thing
    """

    github_feed.rate_limited = True

    assert await get_events_urls() is None


@pytest.mark.asyncio
async def test_asyncio_download_github_events_unfiltered_records(github_feed):
    """
    Every record of every page is downloaded, the last page not being full
    :return: does its thing
    """

    per_page = harvester_config.PER_PAGE
    github_feed.pages = feed_pages([per_page, per_page, 7])

    event_urls = await get_events_urls()
    downloaded = await download_github_events(
        event_urls, filtered=False, auth=github_params, mode="json"
    )

    assert [len(page) for page in downloaded] == [per_page, per_page, 7]


@pytest.mark.asyncio
async def test_asyncio_download_github_events_filtered_df(monkeypatch):
    """
    Tests that only the configured event types are kept.
    It runs on a fixed page: which types a live page holds changes from one minute to the next.
    :return: does its thing
    """

    types = [
        "PushEvent",
        "IssuesEvent",
        "CreateEvent",
        "PullRequestEvent",
        "WatchEvent",
    ]
    page = [{"id": str(index), "type": value} for index, value in enumerate(types)]

    async def get_fixed_page(**kwargs):  # pylint: disable=W0613
        return page

    monkeypatch.setattr(asyncio_operations, "get_url", get_fixed_page)

    df_list = await download_github_events(
        ["page-1", "page-2"], output="df", mode="json"
    )

    kept = [df["type"].to_list() for df in df_list]
    assert kept == [["IssuesEvent", "PullRequestEvent", "WatchEvent"]] * 2
