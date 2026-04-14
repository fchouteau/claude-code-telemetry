from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent / "fixtures" / "sample_data"


@pytest.fixture
def sample_data_dir(tmp_path: Path) -> Path:
    """Return a tmp data/ directory with metrics/ and logs/ subdirs.

    Tests can copy fixture JSONL files into these dirs as needed.
    """
    (tmp_path / "metrics").mkdir()
    (tmp_path / "logs").mkdir()
    return tmp_path


@pytest.fixture
def fixtures_dir() -> Path:
    return FIXTURES
