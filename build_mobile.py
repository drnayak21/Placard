"""Build a single-file Python executable for Android/Termux or a desktop."""
import shutil
import tempfile
import zipapp
from pathlib import Path

root = Path(__file__).resolve().parent
with tempfile.TemporaryDirectory() as work:
    stage = Path(work)
    shutil.copytree(root / "app", stage / "app", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copyfile(root / "run.py", stage / "__main__.py")
    zipapp.create_archive(stage, root / "placecard.pyz", interpreter="/usr/bin/env python3", compressed=True)
