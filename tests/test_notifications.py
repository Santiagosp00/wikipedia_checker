import logging
import unittest
from unittest.mock import patch

import pandas as pd
from bs4 import BeautifulSoup

from utils.GoogleEvents import EmailSender
from wikipedia_checker import BooksNotifications


class BooksNotificationsTests(unittest.TestCase):
    def setUp(self):
        self.notifier = BooksNotifications(
            logging.getLogger("test_notifications"),
            registry_filename="missing-test-registry.json"
        )

    def test_invalid_date_like_value_fails_normalization(self):
        df = pd.DataFrame({
            "VOLUME NO.": ["1"],
            "ENGLISH RELEASE DATE": ["January 32, 2027"],
            "ISBN": ["9780306406157"]
        })

        with self.assertRaises(ValueError):
            self.notifier.normalize_df(df)

    def test_table_processing_error_propagates_from_updates(self):
        self.notifier.registry = {
            "Example": {
                "wikipedia_title": "Example",
                "heading_type": "volumes",
                "volumes_purchased": []
            }
        }

        with (
            patch.object(self.notifier, "request_wikipedia_info", return_value="<html></html>"),
            patch.object(self.notifier, "soup_html", return_value=object()),
            patch.object(
                self.notifier,
                "find_relevant_table",
                side_effect=ValueError("invalid release date")
            ),
            self.assertRaisesRegex(ValueError, "invalid release date")
        ):
            self.notifier.get_updates()


class EmailSenderTests(unittest.TestCase):
    def setUp(self):
        self.sender = EmailSender.__new__(EmailSender)
        self.sender.logger = logging.getLogger("test_notifications")

    def test_email_includes_upcoming_count_and_compact_entries(self):
        upcoming = pd.DataFrame([{
            "TITLE": "<Example & Series>",
            "VOLUME NO.": "4",
            "HUMAN DATE": "22 de Diciembre, 2026",
            "ENGLISH RELEASE DATE": pd.Timestamp("2026-12-22")
        }])

        body = self.sender.build_missing_email(pd.DataFrame(), upcoming)

        self.assertIn("1 próximos en calendario", body)
        self.assertIn("&lt;Example &amp; Series&gt;", body)
        self.assertIn("Vol. 4", body)
        self.assertIn("22 de Diciembre, 2026", body)
        self.assertNotIn(
            "volúmenes publicados que aún no están en tu colección",
            body
        )
        soup = BeautifulSoup(body, "html.parser")
        title_element = soup.find(
            string=lambda text: text and "Example & Series" in text
        )
        entry = title_element.find_parent("div").find_parent("div")
        entry_lines = [
            child.get_text(" ", strip=True)
            for child in entry.find_all("div", recursive=False)
        ]
        self.assertEqual(
            entry_lines,
            [
                "<Example & Series>",
                "Vol. 4",
                "22 de Diciembre, 2026"
            ]
        )

    def test_each_missing_title_gets_a_distinct_pastel_color(self):
        missing = pd.DataFrame([
            {
                "TITLE": "Series Alpha",
                "VOLUME NO.": "1",
                "HUMAN DATE": "1 de Enero, 2026"
            },
            {
                "TITLE": "Series Beta",
                "VOLUME NO.": "2",
                "HUMAN DATE": "2 de Enero, 2026"
            }
        ])

        body = self.sender.build_missing_email(missing)

        self.assertIn(
            "2 volúmenes publicados que aún no están en tu colección",
            body
        )
        self.assertIn("#E0F2FE", body)
        self.assertIn("#DCFCE7", body)
        self.assertLess(body.index("Series Alpha"), body.index("Series Beta"))


if __name__ == "__main__":
    unittest.main()
