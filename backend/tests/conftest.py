"""Test bootstrap — isolate storage/DB into a temp dir before app import."""
import os
import tempfile

os.environ.setdefault("SENTINEL_STORAGE_DIR", tempfile.mkdtemp(prefix="sentinel_test_"))
os.environ.setdefault("SENTINEL_ENVIRONMENT", "test")
