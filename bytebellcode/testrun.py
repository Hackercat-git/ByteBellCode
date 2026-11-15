"""Find the command that runs a project's tests (looks at the files in the project folder)."""
import json
from pathlib import Path

from . import runner


def detect(folder):
    """(command line, name of the test tool) for the project in folder, or None."""
    root = Path(folder)
    if (root / "package.json").is_file():
        try:
            scripts = json.loads((root / "package.json").read_text(encoding="utf-8")).get("scripts", {})
        except (OSError, ValueError):
            scripts = {}
        if "test" in scripts:
            return "npm test", "npm"
    if (root / "Cargo.toml").is_file():
        return "cargo test", "cargo"
    if (root / "go.mod").is_file():
        return "go test ./...", "go"
    if (root / "pom.xml").is_file():
        return "mvn -q test", "maven"
    if (root / "build.gradle").is_file() or (root / "build.gradle.kts").is_file():
        return "gradle test", "gradle"
    has_py_tests = ((root / "tests").is_dir() or (root / "test").is_dir() or (root / "pytest.ini").is_file()
                    or any(root.glob("test_*.py")) or any(root.glob("*_test.py")))
    if has_py_tests:
        python = runner.find_python() or "python"
        return f'"{python}" -m pytest -q', "pytest"
    return None
