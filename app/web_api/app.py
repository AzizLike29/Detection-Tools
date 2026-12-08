import sys
from pathlib import Path

WEB_API_DIR = Path(__file__).resolve().parent
APP_DIR = WEB_API_DIR.parent

if str(WEB_API_DIR) not in sys.path:
    sys.path.insert(0, str(WEB_API_DIR))
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

from flask import Flask, send_from_directory

from routes.person_routes import person_blueprint
from routes.summary_routes import summary_blueprint
from routes.tool_routes import tool_blueprint
from shared_state import RUNTIME_DIR

CAPTURES_DIR = RUNTIME_DIR / "captures"


def create_app():
    # Buat aplikasi Flask untuk API dashboard admin
    application = Flask(__name__)
    application.register_blueprint(summary_blueprint)
    application.register_blueprint(person_blueprint)
    application.register_blueprint(tool_blueprint)

    @application.get("/captures/<path:relative_path>")
    def serve_capture(relative_path):
        # Serve foto wajah/alat dari folder runtime captures
        return send_from_directory(CAPTURES_DIR, relative_path)

    return application


app = create_app()


if __name__ == "__main__":
    # Jalankan server API lokal untuk pengembangan
    app.run(host="127.0.0.1", port=5000, debug=True)
