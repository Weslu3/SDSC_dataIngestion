import os
from pathlib import Path

from dotenv import load_dotenv


DATABASE_SECRET_KEYS = (
    "SUPABASE_DB_HOST",
    "SUPABASE_DB_PORT",
    "SUPABASE_DB_NAME",
    "SUPABASE_DB_USER",
    "SUPABASE_DB_PASSWORD",
)


def load_app_environment(project_root):
    """Load .env by default, or an explicitly selected environment file."""
    selected_file = os.environ.get("SDSC_ENV_FILE")
    if not selected_file:
        load_dotenv(dotenv_path=Path(project_root) / ".env", override=False)
        return

    env_path = Path(selected_file)
    if not env_path.is_absolute():
        env_path = Path(project_root) / env_path
    if not env_path.is_file():
        raise FileNotFoundError(f"SDSC_ENV_FILE does not exist: {env_path}")

    load_dotenv(dotenv_path=env_path, override=True)


def bridge_database_secrets(secrets, environ, environment_snapshot=None):
    """Apply non-empty Streamlit secrets while preserving selected environment values."""
    environment_snapshot = environment_snapshot or {}
    for key in DATABASE_SECRET_KEYS:
        value = secrets.get(key)
        if value is not None and str(value).strip():
            environ[key] = str(value).strip()
        elif environment_snapshot.get(key):
            environ[key] = environment_snapshot[key]
