"""Database connection, helpers, and sample seed data for BikeCare."""

import os
from datetime import date, timedelta
from pymongo import MongoClient
from pymongo.errors import PyMongoError

# Module-level client and database references reused across requests
_client = None
_db = None


def get_mongo_uri() -> str:
    """Return the MongoDB connection URI from environment variables.

    Inside Docker Compose, the hostname is 'mongo' (the MongoDB service name
    defined in docker-compose.yml, running as container 'bikecare-mongo'),
    not 'localhost'.
    """
    uri = os.environ.get("MONGO_URI", "mongodb://mongo:27017/bikecare")
    username = os.getenv("MONGO_USERNAME", "").strip()
    password = os.getenv("MONGO_PASSWORD", "").strip()
    if username and password and "@" not in uri:
        scheme, rest = uri.split("://", 1)
        return f"{scheme}://{username}:{password}@{rest}"
    return uri


def get_db_name() -> str:
    """Return the target MongoDB database name."""
    return os.getenv("MONGO_DB_NAME", "bikecare")


def get_db():
    """Return a connected PyMongo Database instance, initializing if needed."""
    global _client, _db
    if _db is None:
        uri = get_mongo_uri()
        db_name = get_db_name()
        # serverSelectionTimeoutMS keeps failures fast if MongoDB is unreachable
        _client = MongoClient(uri, serverSelectionTimeoutMS=5000)
        _db = _client[db_name]
    return _db


def ensure_indexes():
    """Create helpful indexes on the motorcycles and maintenance collections."""
    db = get_db()
    db.motorcycles.create_index("registration_number", unique=True)
    db.maintenance.create_index("motorcycle_id")
    db.maintenance.create_index("service_date")
    db.maintenance.create_index("next_service_date")


def seed_sample_data() -> dict:
    """Insert sample motorcycles and maintenance records if the database is empty.

    Returns a summary dict describing whether seeding occurred.
    """
    db = get_db()
    bikes_count = db.motorcycles.count_documents({})
    maint_count = db.maintenance.count_documents({})

    if bikes_count > 0 or maint_count > 0:
        return {
            "seeded": False,
            "message": "Database already contains records; skipping sample seed.",
            "motorcycles_inserted": 0,
            "maintenance_inserted": 0,
        }

    today = date.today()

    sample_bikes = [
        {
            "name": "Desert Sled",
            "brand": "Royal Enfield",
            "model": "Classic 350",
            "registration_number": "KA-01-AB-3500",
            "purchase_date": (today - timedelta(days=540)).isoformat(),
            "current_odometer": 12450,
        },
        {
            "name": "Street Agile",
            "brand": "Yamaha",
            "model": "MT-15 V2",
            "registration_number": "KA-05-XY-1550",
            "purchase_date": (today - timedelta(days=320)).isoformat(),
            "current_odometer": 7820,
        },
        {
            "name": "Highway Cruiser",
            "brand": "Honda",
            "model": "H'ness CB350",
            "registration_number": "MH-12-CD-3501",
            "purchase_date": (today - timedelta(days=200)).isoformat(),
            "current_odometer": 4300,
        },
    ]

    bike_result = db.motorcycles.insert_many(sample_bikes)
    bike_ids = bike_result.inserted_ids

    # Build maintenance records linked via MongoDB ObjectId references (motorcycle_id)
    sample_maintenance = [
        {
            "motorcycle_id": bike_ids[0],
            "service_type": "Engine oil change",
            "service_date": (today - timedelta(days=95)).isoformat(),
            "odometer_reading": 11200,
            "cost": 1850.0,
            "notes": "Replaced 15W50 semi-synthetic oil and oil filter.",
            # Overdue date to demonstrate overdue reminder highlighting
            "next_service_date": (today - timedelta(days=5)).isoformat(),
        },
        {
            "motorcycle_id": bike_ids[0],
            "service_type": "Brake inspection",
            "service_date": (today - timedelta(days=40)).isoformat(),
            "odometer_reading": 12100,
            "cost": 950.0,
            "notes": "Cleaned front caliper and replaced rear brake pads.",
            "next_service_date": (today + timedelta(days=50)).isoformat(),
        },
        {
            "motorcycle_id": bike_ids[1],
            "service_type": "Chain cleaning and lubrication",
            "service_date": (today - timedelta(days=22)).isoformat(),
            "odometer_reading": 7600,
            "cost": 450.0,
            "notes": "Adjusted chain slack and applied ceramic chain lube.",
            # Due soon (within 14 days)
            "next_service_date": (today + timedelta(days=8)).isoformat(),
        },
        {
            "motorcycle_id": bike_ids[1],
            "service_type": "Tyre replacement",
            "service_date": (today - timedelta(days=60)).isoformat(),
            "odometer_reading": 7100,
            "cost": 4200.0,
            "notes": "Installed new rear radial tyre.",
            "next_service_date": "",
        },
        {
            "motorcycle_id": bike_ids[2],
            "service_type": "General servicing",
            "service_date": (today - timedelta(days=15)).isoformat(),
            "odometer_reading": 4200,
            "cost": 2600.0,
            "notes": "Full periodic inspection, air filter cleaning, and oil top-up.",
            "next_service_date": (today + timedelta(days=75)).isoformat(),
        },
    ]

    maint_result = db.maintenance.insert_many(sample_maintenance)

    return {
        "seeded": True,
        "message": "Sample motorcycles and maintenance records added.",
        "motorcycles_inserted": len(bike_ids),
        "maintenance_inserted": len(maint_result.inserted_ids),
    }


def init_db(app=None):
    """Initialize MongoDB connection, indexes, and optional sample seed."""
    try:
        db = get_db()
        db.command("ping")
        ensure_indexes()
        if os.getenv("AUTO_SEED", "false").lower() == "true":
            seed_sample_data()
    except PyMongoError as exc:
        if app is not None:
            app.logger.warning("MongoDB initialization deferred or failed: %s", exc)
