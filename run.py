"""Application entry point for running BikeCare locally or inside Docker."""

import os
from app import create_app

app = create_app()

if __name__ == "__main__":
    port = int(os.getenv("FLASK_PORT", "5000"))
    debug = os.getenv("FLASK_DEBUG", "false").lower() == "true"
    # Bind to 0.0.0.0 so the app is reachable outside the Docker container
    app.run(host="0.0.0.0", port=port, debug=debug)
