"""Exercise synthetic local configuration without reading developer settings."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from config.settings.local_env import read_local_env


class LocalEnvironmentTests(TestCase):
    def test_missing_file(self) -> None:
        with TemporaryDirectory() as directory:
            self.assertEqual(read_local_env(Path(directory) / "missing"), {})

    def test_literal_values(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory) / "sample"
            path.write_bytes(b'\xef\xbb\xbf# ignored\r\nexport A = "a=b # c"\r\nB=$A#1\n')
            self.assertEqual(read_local_env(path), {"A": "a=b # c", "B": "$A#1"})

    def test_invalid_entry_does_not_disclose_value(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory) / "sample"
            path.write_text("A='unterminated", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "line 1$") as error:
                read_local_env(path)
            self.assertNotIn("unterminated", str(error.exception))
