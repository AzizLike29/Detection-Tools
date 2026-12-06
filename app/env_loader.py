import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ENV_FILE_PATH = PROJECT_ROOT / ".env"


def load_project_env(env_file_path=ENV_FILE_PATH):
    # Muat variabel dari file .env ke environment proses
    if not env_file_path.exists():
        return False

    for raw_line in env_file_path.read_text(encoding="utf-8").splitlines():
        line_text = raw_line.strip()
        if not line_text or line_text.startswith("#"):
            continue
        if "=" not in line_text:
            continue

        key_name, value_text = line_text.split("=", 1)
        key_name = key_name.strip()
        value_text = value_text.strip().strip('"').strip("'")
        if not key_name:
            continue

        # Jangan timpa nilai yang sudah di set di environment sistem
        if key_name not in os.environ:
            os.environ[key_name] = value_text

    return True


def get_env_value(key_name, default_value=""):
    # Ambil nilai environment setelah file .env dimuat
    load_project_env()
    return os.environ.get(key_name, default_value).strip()
