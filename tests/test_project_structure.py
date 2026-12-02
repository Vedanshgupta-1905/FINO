"""Repository structure checks for the current FINO application."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class ProjectStructureTests(unittest.TestCase):
    def test_required_runtime_files(self):
        for relative in (
            "app.py", "README.md", "requirements.txt", ".gitignore",
            ".env.example", ".streamlit/config.toml",
            "assets/styles.css",
            "fino/__init__.py", "fino/analytics.py", "fino/ml.py",
            "fino/statement.py", "fino/database.py", "fino/cards.py",
            "fino/card_catalog_v2.py", "fino/card_catalog_ui_v2.py",
            "models/best_classifier.pkl", "models/tfidf_vectorizer.pkl",
            "models/classifier_meta.json",
            "sql/schema.sql", "data/bank_debit_credit_example.csv",
            "data/bank_signed_amount_example.csv",
        ):
            with self.subTest(path=relative):
                self.assertTrue((ROOT / relative).is_file(), relative)

    def test_app_has_valid_python_syntax(self):
        compile((ROOT / "app.py").read_text(encoding="utf-8"), "app.py", "exec")

    def test_sensitive_files_ignored(self):
        content = (ROOT / ".gitignore").read_text(encoding="utf-8")
        for pattern in (".env", ".streamlit/secrets.toml", "*.db", "data/private/"):
            self.assertIn(pattern, content)


if __name__ == "__main__":
    unittest.main()
