"""Pytest fixtures and test environment setup."""
import sys
import shutil
import tempfile
from pathlib import Path
import pytest

# Ensure backend root is in sys.path
backend_dir = Path(__file__).resolve().parent.parent
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

from app.config import settings
from app.database.sqlite_db import DatabaseManager
from app.services.vector_store import VectorStore


@pytest.fixture(scope="session")
def sample_pdf_dir():
    """Path to generated sample policies directory."""
    return backend_dir / "data" / "sample_policies"


@pytest.fixture
def temp_env(tmp_path):
    """Creates an isolated temporary database and storage directory for tests."""
    test_db_path = tmp_path / "test_assistant.db"
    test_index_dir = tmp_path / "test_faiss"
    test_index_dir.mkdir(parents=True, exist_ok=True)
    test_doc_dir = tmp_path / "test_docs"
    test_doc_dir.mkdir(parents=True, exist_ok=True)

    test_db = DatabaseManager(db_path=test_db_path)
    test_vector_store = VectorStore(index_dir=test_index_dir, database=test_db)

    yield {
        "db": test_db,
        "vector_store": test_vector_store,
        "doc_dir": test_doc_dir,
        "index_dir": test_index_dir,
        "db_path": test_db_path
    }
