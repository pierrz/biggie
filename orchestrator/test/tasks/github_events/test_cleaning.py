"""
The task which deletes the processed files, once in a while
"""

import pytest
from src.tasks.github_events.github_events_cleaning import clean_local_files


@pytest.fixture
def processed_file(event_dirs):
    """One processed data file."""
    path = event_dirs.github_out / "page-0.json"
    path.parent.mkdir(parents=True)
    path.write_text("[]", encoding="utf8")
    return path


def test_files_are_deleted_once_the_wait_is_over(processed_file):
    # 60 files of 2 pages each are 30 runs, one a minute
    clean_local_files([60, 2], wait_minutes=30)

    assert not processed_file.exists()


def test_files_stay_until_then(processed_file):
    clean_local_files([58, 2], wait_minutes=30)

    assert processed_file.exists()
