"""Each Python example should run on its own, outside a Git checkout."""

import re
import subprocess
import sys
from pathlib import Path

import pytest

README = Path(__file__).resolve().parents[1] / "README.md"
EXAMPLES = re.findall(
    r"^```python\n(.*?)^```$",
    README.read_text(encoding="utf-8"),
    re.MULTILINE | re.DOTALL,
)


@pytest.mark.parametrize("number", range(1, len(EXAMPLES) + 1))
def test_readme_example(number: int, tmp_path: Path) -> None:
    # A fresh interpreter catches imports or state borrowed from another block.
    subprocess.run(
        [sys.executable, "-c", EXAMPLES[number - 1]],
        cwd=tmp_path,
        check=True,
        timeout=30,
    )
