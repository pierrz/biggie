"""
Cleaning task aka deleting all files in the local 'data/processed' directory and related Mongo collection
TODO: ensure all messages actually do not go through the celery built-in logger
"""

import shutil
from typing import List

from config import data_directories
from src import logger
from worker import celery


@celery.task(name="github-events-cleaning")
def clean_local_files(args: List[int], wait_minutes: int):
    """
    Task deleting all the files whose data was already loaded in Mongo
    :return: does its thing
    """

    file_count, page_range = args
    rest_minutes = wait_minutes - int(file_count / page_range)

    if rest_minutes <= 0:

        logger.info("Cleaning task initialised ...")
        shutil.rmtree(data_directories.github_out)
        logger.success(f"- {file_count} data files were deleted.")

    else:
        logger.warning(
            f"=> {rest_minutes} minutes remaining before next cleaning operation."
        )
