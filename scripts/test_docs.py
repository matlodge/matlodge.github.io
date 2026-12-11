"""Documentation consistency checks.

AGENTS.md carries the repository map used by coding agents. Every TypeScript
source file under src/ must be listed there, and every TypeScript link in the
map must still exist, so the map cannot silently drift from the code.
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
AGENTS_FILE = REPO_ROOT / "AGENTS.md"
SRC_DIR = REPO_ROOT / "src"

SOURCE_LINK_RE = re.compile(r"\]\((src/[^)\s#]+)\)")
MAP_SECTION_RE = re.compile(
    r"^## Repository map\s*$(.*?)(?=^## )", re.MULTILINE | re.DOTALL
)


class AgentsRepositoryMapTest(unittest.TestCase):
    def setUp(self) -> None:
        agents_text = AGENTS_FILE.read_text(encoding="utf-8")
        map_match = MAP_SECTION_RE.search(agents_text)
        self.assertIsNotNone(map_match, "AGENTS.md has no '## Repository map' section")
        self.repository_map = map_match.group(1)
        self.linked_sources = {
            match.group(1)
            for match in SOURCE_LINK_RE.finditer(self.repository_map)
            if match.group(1).endswith((".ts", ".tsx"))
        }
        self.source_files = {
            path.relative_to(REPO_ROOT).as_posix()
            for path in SRC_DIR.rglob("*")
            if path.is_file() and path.suffix in {".ts", ".tsx"}
        }

    def test_every_typescript_source_is_in_the_repository_map(self) -> None:
        missing = sorted(self.source_files - self.linked_sources)
        self.assertEqual(
            missing,
            [],
            "Add these files to the AGENTS.md repository map: " + ", ".join(missing),
        )

    def test_repository_map_has_no_stale_typescript_links(self) -> None:
        stale = sorted(self.linked_sources - self.source_files)
        self.assertEqual(
            stale,
            [],
            "Remove these stale TypeScript links from AGENTS.md: " + ", ".join(stale),
        )


if __name__ == "__main__":
    unittest.main()
