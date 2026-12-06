import unittest
import importlib.util
import sys
import types
from unittest.mock import patch

if importlib.util.find_spec("plotly") is None:
    plotly = types.ModuleType("plotly")
    plotly.__path__ = []
    sys.modules["plotly"] = plotly
    sys.modules["plotly.graph_objects"] = types.ModuleType("plotly.graph_objects")
    sys.modules["plotly.express"] = types.ModuleType("plotly.express")

import dashboard_views


class FakeCursor:
    def __init__(self, read_only="on"):
        self.read_only = read_only
        self.statement = None

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def execute(self, statement):
        self.statement = statement

    def fetchone(self):
        return (self.read_only,)


class FakeConnection:
    def __init__(self, read_only="on"):
        self.cursor_instance = FakeCursor(read_only)
        self.session_options = None
        self.closed = False

    def set_session(self, **kwargs):
        self.session_options = kwargs

    def cursor(self):
        return self.cursor_instance

    def close(self):
        self.closed = True


class ProductionDashboardConnectionTests(unittest.TestCase):
    def setUp(self):
        self.settings = {
            "DASHBOARD_DB_PROJECT_REF": dashboard_views.MAIN_DATABASE_REF,
            "DASHBOARD_DB_HOST": f"db.{dashboard_views.MAIN_DATABASE_REF}.supabase.co",
            "DASHBOARD_DB_PORT": "5432",
            "DASHBOARD_DB_NAME": "postgres",
            "DASHBOARD_DB_USER": "sdsc_dashboard_reader",
            "DASHBOARD_DB_PASSWORD": "not-a-real-password",
        }

    def test_uses_separate_credentials_and_read_only_transaction(self):
        connection = FakeConnection()
        with patch.object(dashboard_views, "_setting", side_effect=self.settings.get), patch.object(
            dashboard_views.psycopg2, "connect", return_value=connection
        ) as connect:
            result = dashboard_views.get_db_connection()

        self.assertIs(result, connection)
        self.assertTrue(connection.session_options["readonly"])
        self.assertIn("default_transaction_read_only=on", connect.call_args.kwargs["options"])
        self.assertEqual(connect.call_args.kwargs["user"], "sdsc_dashboard_reader")
        self.assertEqual(connection.cursor_instance.statement, "SHOW transaction_read_only")

    def test_rejects_mismatched_project_before_connecting(self):
        self.settings["DASHBOARD_DB_PROJECT_REF"] = "some-other-project"
        with patch.object(dashboard_views, "_setting", side_effect=self.settings.get), patch.object(
            dashboard_views.psycopg2, "connect"
        ) as connect:
            with self.assertRaisesRegex(RuntimeError, "approved production project"):
                dashboard_views.get_db_connection()

        connect.assert_not_called()

    def test_pipeline_credentials_cannot_connect_to_production(self):
        pipeline_settings = {
            "SUPABASE_DB_HOST": f"db.{dashboard_views.MAIN_DATABASE_REF}.supabase.co",
            "SUPABASE_DB_USER": "pipeline_user",
            "SUPABASE_DB_PASSWORD": "not-a-real-password",
        }
        with patch.object(dashboard_views, "_setting", side_effect=pipeline_settings.get), patch.object(
            dashboard_views.psycopg2, "connect"
        ) as connect:
            self.assertIsNone(dashboard_views.get_db_connection())

        connect.assert_not_called()

    def test_rejects_connection_without_read_only_transaction(self):
        connection = FakeConnection(read_only="off")
        with patch.object(dashboard_views, "_setting", side_effect=self.settings.get), patch.object(
            dashboard_views.psycopg2, "connect", return_value=connection
        ):
            with self.assertRaisesRegex(RuntimeError, "read-only production"):
                dashboard_views.get_db_connection()

        self.assertTrue(connection.closed)


class PredictiveDashboardDataTests(unittest.TestCase):
    def test_empty_fallback_data_is_not_ready_for_rendering(self):
        data = {
            "ols": dashboard_views.pd.DataFrame(),
            "actuals": dashboard_views.pd.DataFrame(),
            "accuracy": dashboard_views.pd.DataFrame(),
        }

        self.assertFalse(dashboard_views._predictive_data_ready(data))


if __name__ == "__main__":
    unittest.main()
