"""
conftest file for the Harvester package
"""

import threading
from pathlib import Path
from test.local_server import LocalServer
from typing import Dict

import pytest
from config import data_directories
from src.harvester.commons import asyncio_operations
from src.harvester.github_events import github_events_urls


@pytest.fixture
def local_server():
    """A web server on localhost, served from a thread so that async and sync tests can both call it."""
    server = LocalServer()
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield server
    server.shutdown()
    server.server_close()
    thread.join()


@pytest.fixture
def github_feed(local_server, monkeypatch):
    """The local server, in the place of api.github.com for the harvester."""
    real_get_url = asyncio_operations.get_url

    async def get_local_url(auth=None, **kwargs):
        kwargs["url"] = kwargs["url"].replace(
            "https://api.github.com", local_server.url
        )
        return await real_get_url(auth=auth, **kwargs)

    monkeypatch.setattr(asyncio_operations, "get_url", get_local_url)
    monkeypatch.setattr(github_events_urls, "get_url", get_local_url)
    return local_server


@pytest.fixture
def event_dirs(tmp_path, monkeypatch):
    """The data directories of the Github events tasks, in a temporary folder."""
    for name in ("github_in", "github_out", "github_diagrams"):
        monkeypatch.setattr(data_directories, name, tmp_path / name)
    return data_directories


@pytest.fixture(scope="module")
def id_sample():
    return 11


@pytest.fixture(scope="module")
def ids_array():
    return [11, 12, 13]


class JsonSample:
    """
    Data fixture
    """

    test_data = {
        "id": None,
        "name": "test-",
        "data": ["some", "sample", "values"],
    }

    def __init__(self, row_id: int):
        self.test_data["id"] = row_id
        self.test_data["name"] += f"{row_id}"

    def dict(self) -> Dict:
        """
        Exports the class data as a dictionary
        :return: a dictionary
        """
        return self.test_data


@pytest.fixture(scope="module")
def json_sample_dict(id_sample):
    data = JsonSample(id_sample)
    return data.dict()


@pytest.fixture(scope="module")
def test_dir():
    return Path(data_directories.data_dir_root, "test")


@pytest.fixture(scope="module")
def json_array_dict(ids_array):
    return [JsonSample(sample_id).dict() for sample_id in ids_array]
