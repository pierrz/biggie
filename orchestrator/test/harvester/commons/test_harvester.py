"""
Harvester tests
"""

import os
import shutil
from pathlib import Path

import pytest
from config import data_directories
from src.commons.utils import load_json  # pylint: disable=E0611
from src.harvester.commons.asyncio_operations import (
    download_passthrough,
    get_url,
    write_aio,
    write_with_id,
)


@pytest.mark.asyncio
async def test_download_sample(local_server):
    """
    With mode="response" the body stays readable after the download, even when it arrives after the headers
    :return: does its thing
    """

    local_server.document = {"status": "success"}
    local_server.body_delay = 0.2

    response = await get_url(url=f"{local_server.url}/item", mode="response")
    async with response:
        assert response.status == 200
        assert await response.json() == {"status": "success"}


@pytest.mark.asyncio
async def test_write_data_to_file(json_sample_dict):
    """
    Tests the write function
    :return: does its thing
    """

    filename = "write-test.json"
    await write_with_id(
        id=json_sample_dict["id"],
        data=json_sample_dict,
        timestamp="1984-12-31T07:59",
        filepath=filename,
    )

    test_filepath = Path(data_directories.batch, filename)
    assert test_filepath.exists()
    assert json_sample_dict == load_json(test_filepath)
    os.remove(test_filepath)


@pytest.mark.asyncio
async def test_asyncio_write_loop(json_array_dict, test_dir):
    """
    Tests the asyncio loop write function
    :return: does its thing
    """

    test_dir.mkdir(parents=True, exist_ok=True)
    await write_aio(json_array_dict, output_dir=test_dir)

    assert len(list(os.scandir(test_dir))) == len(json_array_dict)
    shutil.rmtree(test_dir)


@pytest.mark.asyncio
async def test_asyncio_download_loop(local_server):
    """
    Tests the asyncio loop download function
    :return: does its thing
    """

    local_server.document = {"status": "success"}
    urls = [f"{local_server.url}/item/{index}" for index in range(3)]

    results = await download_passthrough(urls, mode="json")

    assert results == [{"status": "success"}] * 3
    assert sorted(path for path, _ in local_server.requests) == [
        "/item/0",
        "/item/1",
        "/item/2",
    ]
