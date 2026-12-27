"""
The task which deletes the processed files, once in a while
"""

import pytest
from src.tasks.github_events.github_events_cleaning import clean_local_files


@pytest.fixture
def processed_files(event_dirs):
    """One processed data file and one diagram."""
    paths = [
        event_dirs.github_out / "page-0.json",
        event_dirs.github_diagrams / "diagram.html",
    ]
    for path in paths:
        path.parent.mkdir(parents=True)
        path.write_text("[]", encoding="utf8")
    return paths


def test_files_are_deleted_once_the_wait_is_over(processed_files):
    # 60 files of 2 pages each are 30 runs, one a minute
    clean_local_files([60, 2], wait_minutes=30)

    assert [path.exists() for path in processed_files] == [False, False]


def test_files_stay_until_then(processed_files):
    clean_local_files([58, 2], wait_minutes=30)

    assert [path.exists() for path in processed_files] == [True, True]
