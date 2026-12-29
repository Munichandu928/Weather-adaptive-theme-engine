"""Entry point for running the Weather-Adaptive Theme Engine Flask server."""

from backend.app import create_app
from backend.config import Config

app = create_app(Config)

if __name__ == "__main__":
    app.run(
        host=Config.HOST,
        port=Config.PORT,
        debug=Config.DEBUG,
    )
