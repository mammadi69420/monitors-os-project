"""Package the code deliverable: docs/Topic05_Code.zip.

    python docs/builders/make_code_zip.py

Run it again after any change to the code or to README.md.  The archive holds
one folder, Topic05_Code/, with the C sources, the Makefile, the tests, the
README and the Streamlit visualizer.  Build output, test output, caches and the
documents in docs/ are left out.  Files get Unix permissions so that the test
script stays executable when the archive is unpacked on Ubuntu.
"""
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs" / "Topic05_Code.zip"
TOP = "Topic05_Code"

FILES = ["README.md", "Makefile", "requirements.txt", "app.py", ".streamlit/config.toml"]
FOLDERS = {                       # folder: file patterns taken from it (recursively)
    "src": ["*.c", "*.h"],
    "tests": ["run_tests.sh", "sample_output/*.txt"],
    "monitorviz": ["**/*.py"],
    "tools": ["*.py"],
}


def members():
    for name in FILES:
        yield ROOT / name
    for folder, patterns in FOLDERS.items():
        for pattern in patterns:
            yield from sorted((ROOT / folder).glob(pattern))


count = 0
with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
    for path in members():
        if not path.is_file() or "__pycache__" in path.parts:
            continue
        rel = path.relative_to(ROOT).as_posix()
        data = path.read_bytes()
        if b"\r\n" in data and path.suffix in {".sh", ".c", ".h", ""}:
            raise SystemExit(f"{rel} has Windows line endings; it would not run on Ubuntu")
        info = zipfile.ZipInfo.from_file(path, f"{TOP}/{rel}")
        info.compress_type = zipfile.ZIP_DEFLATED
        info.create_system = 3                                   # Unix
        mode = 0o755 if path.suffix == ".sh" else 0o644
        info.external_attr = (0o100000 | mode) << 16
        z.writestr(info, data)
        count += 1
print(f"wrote {OUT.name}: {count} files, {OUT.stat().st_size // 1024} KB")
