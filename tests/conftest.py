import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.data_loader import find_dataset  # noqa: E402


@pytest.fixture(scope="session")
def loaded():
    if find_dataset() is None:
        pytest.skip("Dataset officiel absent (voir README)")
    from src.data_loader import get_catalog
    return get_catalog()


@pytest.fixture(scope="session")
def catalog(loaded):
    return loaded[0]


@pytest.fixture(scope="session")
def full_df(loaded):
    return loaded[2]
