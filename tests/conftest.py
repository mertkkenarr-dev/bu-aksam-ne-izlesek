"""The MovieLens files are too large for the repository, so tests that read them are skipped when they are missing."""

from contextlib import contextmanager

import pytest

import evaluate as ev

collect_ignore = [] if (ev.SPLIT / "films.parquet").exists() else ["test_evaluation.py"]


@contextmanager
def skip_without_data():
    try:
        yield
    except FileNotFoundError as error:
        if "/data/" in str(error.filename or error):
            pytest.skip("needs the data, see README")
        raise


@pytest.hookimpl(wrapper=True)
def pytest_pyfunc_call(pyfuncitem):
    with skip_without_data():
        return (yield)


@pytest.hookimpl(wrapper=True)
def pytest_runtest_setup(item):
    with skip_without_data():
        return (yield)
