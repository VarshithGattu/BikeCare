"""Flask application factory for BikeCare."""

from flask import Flask
from dotenv import load_dotenv

from app.database import init_db
from app.routes import bp


def create_app() -> Flask:
    """Create and configure the BikeCare Flask application."""
    load_dotenv()

    app = Flask(__name__)
    app.register_blueprint(bp)

    with app.app_context():
        init_db(app)

    return app
