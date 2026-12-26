"""
Harvester tests for the Github events section
"""

import pytest
from config import harvester_config
from src.harvester.commons import asyncio_operations
from src.harvester.commons.asyncio_operations import download_github_events
from src.harvester.github_events.auth_parameters import github_params
from src.harvester.github_events.github_events_urls import get_events_urls


@pytest.mark.asyncio
async def test_asyncio_download_github_events_unfiltered_records():
    """
    Tests the asyncio loop download function
    :return: does its thing
    :return:
    """

    event_urls = await get_events_urls()
    unfiltered_json_data = await download_github_events(
        event_urls, filtered=False, auth=github_params, mode="json"
    )
    array = unfiltered_json_data.pop(0)  # keep only 1st page ?
    for idx, part in enumerate(unfiltered_json_data):
        array += part
    count = len(array)

    try:
        assert len(array) == len(event_urls) * harvester_config.PER_PAGE
    except AssertionError:
        # sometimes the last page is not full ...
        assert (
            (len(event_urls) - 1) * (harvester_config.PER_PAGE)
            < count
            < len(event_urls) * harvester_config.PER_PAGE
        )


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
