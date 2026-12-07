import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app_config import bridge_database_secrets, load_app_environment


class AppEnvironmentTests(unittest.TestCase):
    def test_selected_environment_file_overrides_process_values(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            (root / ".env.test").write_text(
                "SUPABASE_DB_HOST=test.example\n", encoding="utf-8"
            )
            with patch.dict(
                os.environ,
                {
                    "SDSC_ENV_FILE": ".env.test",
                    "SUPABASE_DB_HOST": "stale.example",
                },
                clear=True,
            ):
                load_app_environment(root)
                self.assertEqual(os.environ["SUPABASE_DB_HOST"], "test.example")

    def test_missing_selected_environment_file_fails_clearly(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            with patch.dict(
                os.environ, {"SDSC_ENV_FILE": ".missing.env"}, clear=True
            ):
                with self.assertRaisesRegex(FileNotFoundError, "SDSC_ENV_FILE"):
                    load_app_environment(temp_dir)

    def test_blank_streamlit_secrets_do_not_erase_environment_values(self):
        environ = {"SUPABASE_DB_HOST": "test.example"}
        environment_snapshot = environ.copy()
        environ["SUPABASE_DB_HOST"] = ""
        bridge_database_secrets(
            {"SUPABASE_DB_HOST": "", "SUPABASE_DB_PORT": "6543"},
            environ,
            environment_snapshot,
        )

        self.assertEqual(environ["SUPABASE_DB_HOST"], "test.example")
        self.assertEqual(environ["SUPABASE_DB_PORT"], "6543")


if __name__ == "__main__":
    unittest.main()
