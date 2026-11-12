from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]

class SprintZeroTests(unittest.TestCase):
    def test_required_structure(self):
        for relative in (
            'app.py', 'requirements.txt', 'README.md',
            'src/ml', 'src/services', 'notebooks', 'data', 'sql', 'docs'
        ):
            self.assertTrue((ROOT / relative).exists(), relative)

    def test_app_has_valid_python_syntax(self):
        compile((ROOT / 'app.py').read_text(encoding='utf-8'), 'app.py', 'exec')

    def test_sensitive_files_ignored(self):
        content = (ROOT / '.gitignore').read_text(encoding='utf-8')
        for pattern in ('.env', '.streamlit/secrets.toml', '*.db', 'data/private/'):
            self.assertIn(pattern, content)

if __name__ == '__main__':
    unittest.main()
