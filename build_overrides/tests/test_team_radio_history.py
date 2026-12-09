import tempfile
import unittest
from pathlib import Path

from database.team_radio_history import TeamRadioHistory


class TeamRadioHistoryTests(unittest.TestCase):
    def test_store_read_and_clear(self):
        with tempfile.TemporaryDirectory() as folder:
            db_path = Path(folder) / "radio.db"
            history = TeamRadioHistory(db_path)
            history.add("radio check", "loud and clear", "English")
            rows = history.recent()
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0][2], "radio check")
            self.assertEqual(rows[0][3], "loud and clear")
            history.clear()
            self.assertEqual(history.recent(), [])

            # On Windows, the database can only be renamed after all SQLite
            # handles have been closed. This reproduces the CI cleanup failure.
            renamed_path = Path(folder) / "radio.closed.db"
            db_path.rename(renamed_path)
            self.assertTrue(renamed_path.is_file())


if __name__ == "__main__":
    unittest.main()
