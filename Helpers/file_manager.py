import shutil
from pathlib import Path

class FileManager:
    """
    Handles directory creation, temporary file management, and cleanup.
    """
    @staticmethod
    def ensure_dir(path: str) -> Path:
        """Ensures a directory exists and returns its Path object."""
        p = Path(path)
        p.mkdir(parents=True, exist_ok=True)
        return p

    @staticmethod
    def create_temp_dir(base_dir: str) -> Path:
        """Creates a unique temporary directory for processing."""
        import uuid
        unique_id = uuid.uuid4().hex[:8]
        path = Path(base_dir) / f"temp_{unique_id}"
        path.mkdir(parents=True, exist_ok=True)
        return path

    @staticmethod
    def cleanup_dir(path: str):
        """Removes a directory and all its contents."""
        p = Path(path)
        if p.exists() and p.is_dir():
            shutil.rmtree(p)
            print(f"Deleted directory: {path}")
