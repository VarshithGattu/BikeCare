"""Flask page routes and REST API endpoints for BikeCare."""

from datetime import date, datetime
from bson import ObjectId
from bson.errors import InvalidId
from flask import Blueprint, jsonify, render_template, request
from pymongo.errors import DuplicateKeyError, PyMongoError

from app.database import get_db, seed_sample_data

bp = Blueprint("bikecare", __name__)

SERVICE_TYPES = [
    "Engine oil change",
    "Chain cleaning and lubrication",
    "Brake inspection",
    "Tyre replacement",
    "Battery replacement",
    "General servicing",
]


def parse_object_id(value: str):
    """Convert a string ID to BSON ObjectId, returning None if invalid."""
    try:
        return ObjectId(value)
    except (InvalidId, TypeError):
        return None


def parse_iso_date(value: str, field_name: str, required: bool = True):
    """Validate YYYY-MM-DD date strings."""
    if value is None or str(value).strip() == "":
        if required:
            return None, f"'{field_name}' is required."
        return "", None
    cleaned = str(value).strip()
    try:
        datetime.strptime(cleaned, "%Y-%m-%d")
        return cleaned, None
    except ValueError:
        return None, f"'{field_name}' must be a valid date in YYYY-MM-DD format."


def parse_non_negative_number(value, field_name: str, as_int: bool = False):
    """Validate that a numeric field is present and >= 0."""
    if value is None or str(value).strip() == "":
        return None, f"'{field_name}' is required."
    try:
        num = int(float(value)) if as_int else round(float(value), 2)
    except (ValueError, TypeError):
        return None, f"'{field_name}' must be a valid number."
    if num < 0:
        return None, f"'{field_name}' cannot be negative."
    return num, None


def serialize_bike(doc: dict, expense_map: dict | None = None) -> dict:
    """Convert a MongoDB motorcycle document into a JSON-serializable dict."""
    bike_id = str(doc["_id"])
    stats = (expense_map or {}).get(
        bike_id, {"total_expense": 0.0, "service_count": 0, "next_service_date": ""}
    )
    brand = doc.get("brand", "")
    model = doc.get("model", "")
    name = doc.get("name") or f"{brand} {model}".strip()
    return {
        "id": bike_id,
        "_id": bike_id,
        "name": name,
        "brand": brand,
        "model": model,
        "registration_number": doc.get("registration_number", ""),
        "purchase_date": doc.get("purchase_date", ""),
        "current_odometer": doc.get("current_odometer", 0),
        "total_expense": round(float(stats["total_expense"]), 2),
        "service_count": int(stats["service_count"]),
        "next_service_date": stats.get("next_service_date", ""),
    }


def serialize_maintenance(doc: dict, bike_map: dict | None = None) -> dict:
    """Convert a MongoDB maintenance document into a JSON-serializable dict."""
    bike_id = str(doc["motorcycle_id"])
    bike = (bike_map or {}).get(bike_id)
    bike_label = "Unknown Motorcycle"
    reg_no = ""
    if bike:
        bike_name = bike.get("name") or f"{bike.get('brand', '')} {bike.get('model', '')}".strip()
        bike_label = f"{bike_name} ({bike.get('brand', '')} {bike.get('model', '')})".strip()
        if bike.get("name") == f"{bike.get('brand', '')} {bike.get('model', '')}".strip():
            bike_label = bike_name
        reg_no = bike.get("registration_number", "")

    return {
        "id": str(doc["_id"]),
        "_id": str(doc["_id"]),
        "motorcycle_id": bike_id,
        "motorcycle_label": bike_label,
        "registration_number": reg_no,
        "service_type": doc.get("service_type", ""),
        "service_date": doc.get("service_date", ""),
        "odometer_reading": doc.get("odometer_reading", 0),
        "cost": round(float(doc.get("cost", 0.0)), 2),
        "notes": doc.get("notes", ""),
        "next_service_date": doc.get("next_service_date", ""),
    }


def get_bike_expense_map(db) -> dict:
    """Aggregate total maintenance expenses, service counts, and earliest due date per bike."""
    pipeline = [
        {
            "$group": {
                "_id": "$motorcycle_id",
                "total_expense": {"$sum": "$cost"},
                "service_count": {"$sum": 1},
            }
        }
    ]
    result = {}
    for row in db.maintenance.aggregate(pipeline):
        if row["_id"] is not None:
            result[str(row["_id"])] = {
                "total_expense": row.get("total_expense", 0.0),
                "service_count": row.get("service_count", 0),
                "next_service_date": "",
            }

    # Find the earliest non-empty next_service_date for each motorcycle
    for doc in db.maintenance.find(
        {"next_service_date": {"$exists": True, "$ne": ""}},
        {"motorcycle_id": 1, "next_service_date": 1},
    ).sort("next_service_date", 1):
        bid = str(doc["motorcycle_id"])
        if bid in result and not result[bid]["next_service_date"]:
            result[bid]["next_service_date"] = doc.get("next_service_date", "")

    return result


def get_bike_lookup(db) -> dict:
    """Return a dict mapping string motorcycle IDs to motorcycle documents."""
    return {str(doc["_id"]): doc for doc in db.motorcycles.find()}


def validate_bike_payload(data: dict) -> tuple[dict | None, str | None]:
    """Validate incoming JSON for creating or updating a motorcycle."""
    if not isinstance(data, dict):
        return None, "Invalid JSON payload."

    brand = str(data.get("brand", "")).strip()
    model = str(data.get("model", "")).strip()
    name = str(data.get("name", "")).strip() or f"{brand} {model}".strip()
    reg_no = str(data.get("registration_number", "")).strip().upper()

    if not brand:
        return None, "'brand' is required."
    if not model:
        return None, "'model' is required."
    if not reg_no:
        return None, "'registration_number' is required."

    purchase_date, err = parse_iso_date(data.get("purchase_date"), "purchase_date", required=True)
    if err:
        return None, err

    odometer, err = parse_non_negative_number(
        data.get("current_odometer"), "current_odometer", as_int=True
    )
    if err:
        return None, err

    return {
        "name": name,
        "brand": brand,
        "model": model,
        "registration_number": reg_no,
        "purchase_date": purchase_date,
        "current_odometer": odometer,
    }, None


def validate_maintenance_payload(db, data: dict) -> tuple[dict | None, str | None, int]:
    """Validate incoming JSON for creating or updating a maintenance record."""
    if not isinstance(data, dict):
        return None, "Invalid JSON payload.", 400

    bike_obj_id = parse_object_id(str(data.get("motorcycle_id", "")).strip())
    if not bike_obj_id:
        return None, "Valid 'motorcycle_id' is required.", 400

    bike = db.motorcycles.find_one({"_id": bike_obj_id})
    if not bike:
        return None, "Referenced motorcycle was not found.", 404

    service_type = str(data.get("service_type", "")).strip()
    if not service_type:
        return None, "'service_type' is required.", 400

    service_date, err = parse_iso_date(data.get("service_date"), "service_date", required=True)
    if err:
        return None, err, 400

    next_service_date, err = parse_iso_date(
        data.get("next_service_date"), "next_service_date", required=False
    )
    if err:
        return None, err, 400

    odometer_reading, err = parse_non_negative_number(
        data.get("odometer_reading"), "odometer_reading", as_int=True
    )
    if err:
        return None, err, 400

    cost, err = parse_non_negative_number(data.get("cost"), "cost", as_int=False)
    if err:
        return None, err, 400

    notes = str(data.get("notes", "")).strip()

    return {
        "motorcycle_id": bike_obj_id,
        "service_type": service_type,
        "service_date": service_date,
        "odometer_reading": odometer_reading,
        "cost": cost,
        "notes": notes,
        "next_service_date": next_service_date,
    }, None, 200


# ---------------------------------------------------------------------------
# HTML Page Routes
# ---------------------------------------------------------------------------


@bp.route("/")
def dashboard_page():
    return render_template("index.html", active_page="dashboard")


@bp.route("/bikes")
def bikes_page():
    return render_template("bikes.html", active_page="bikes")


@bp.route("/maintenance")
def maintenance_page():
    return render_template(
        "maintenance.html",
        active_page="maintenance",
        service_types=SERVICE_TYPES,
    )


# ---------------------------------------------------------------------------
# Health & Sample Data Endpoints
# ---------------------------------------------------------------------------


@bp.route("/api/health", methods=["GET"])
def health_check():
    try:
        db = get_db()
        db.command("ping")
        return jsonify({"status": "ok", "database": "connected"}), 200
    except PyMongoError as exc:
        return jsonify({"status": "error", "database": "disconnected", "error": str(exc)}), 503


@bp.route("/api/seed", methods=["POST"])
def trigger_seed():
    try:
        result = seed_sample_data()
        status_code = 201 if result["seeded"] else 200
        return jsonify(result), status_code
    except PyMongoError as exc:
        return jsonify({"error": f"Database error: {exc}"}), 500


# ---------------------------------------------------------------------------
# Motorcycle REST API (/api/bikes)
# ---------------------------------------------------------------------------


@bp.route("/api/bikes", methods=["GET"])
def list_bikes():
    try:
        db = get_db()
        expense_map = get_bike_expense_map(db)
        bikes = list(db.motorcycles.find().sort("_id", -1))
        return jsonify([serialize_bike(b, expense_map) for b in bikes]), 200
    except PyMongoError as exc:
        return jsonify({"error": f"Failed to fetch motorcycles: {exc}"}), 500


@bp.route("/api/bikes", methods=["POST"])
def create_bike():
    data = request.get_json(silent=True)
    cleaned, err = validate_bike_payload(data)
    if err:
        return jsonify({"error": err}), 400

    try:
        db = get_db()
        result = db.motorcycles.insert_one(cleaned)
        created = db.motorcycles.find_one({"_id": result.inserted_id})
        return jsonify(serialize_bike(created)), 201
    except DuplicateKeyError:
        return jsonify(
            {"error": f"A motorcycle with registration number '{cleaned['registration_number']}' already exists."}
        ), 409
    except PyMongoError as exc:
        return jsonify({"error": f"Failed to create motorcycle: {exc}"}), 500


@bp.route("/api/bikes/<bike_id>", methods=["GET"])
def get_bike(bike_id):
    obj_id = parse_object_id(bike_id)
    if not obj_id:
        return jsonify({"error": "Invalid motorcycle ID format."}), 400

    try:
        db = get_db()
        bike = db.motorcycles.find_one({"_id": obj_id})
        if not bike:
            return jsonify({"error": "Motorcycle not found."}), 404
        expense_map = get_bike_expense_map(db)
        return jsonify(serialize_bike(bike, expense_map)), 200
    except PyMongoError as exc:
        return jsonify({"error": f"Failed to fetch motorcycle: {exc}"}), 500


@bp.route("/api/bikes/<bike_id>", methods=["PUT"])
def update_bike(bike_id):
    obj_id = parse_object_id(bike_id)
    if not obj_id:
        return jsonify({"error": "Invalid motorcycle ID format."}), 400

    data = request.get_json(silent=True)
    cleaned, err = validate_bike_payload(data)
    if err:
        return jsonify({"error": err}), 400

    try:
        db = get_db()
        result = db.motorcycles.update_one({"_id": obj_id}, {"$set": cleaned})
        if result.matched_count == 0:
            return jsonify({"error": "Motorcycle not found."}), 404
        updated = db.motorcycles.find_one({"_id": obj_id})
        expense_map = get_bike_expense_map(db)
        return jsonify(serialize_bike(updated, expense_map)), 200
    except DuplicateKeyError:
        return jsonify(
            {"error": f"A motorcycle with registration number '{cleaned['registration_number']}' already exists."}
        ), 409
    except PyMongoError as exc:
        return jsonify({"error": f"Failed to update motorcycle: {exc}"}), 500


@bp.route("/api/bikes/<bike_id>", methods=["DELETE"])
def delete_bike(bike_id):
    obj_id = parse_object_id(bike_id)
    if not obj_id:
        return jsonify({"error": "Invalid motorcycle ID format."}), 400

    try:
        db = get_db()
        bike_result = db.motorcycles.delete_one({"_id": obj_id})
        if bike_result.deleted_count == 0:
            return jsonify({"error": "Motorcycle not found."}), 404

        # Cascade delete maintenance records linked to this motorcycle
        maint_result = db.maintenance.delete_many({"motorcycle_id": obj_id})
        return jsonify(
            {
                "message": "Motorcycle and its maintenance records deleted.",
                "deleted_bike_id": bike_id,
                "deleted_maintenance_count": maint_result.deleted_count,
            }
        ), 200
    except PyMongoError as exc:
        return jsonify({"error": f"Failed to delete motorcycle: {exc}"}), 500


# ---------------------------------------------------------------------------
# Maintenance REST API (/api/maintenance)
# ---------------------------------------------------------------------------


@bp.route("/api/maintenance", methods=["GET"])
def list_maintenance():
    query = {}
    bike_id_param = request.args.get("motorcycle_id", "").strip()
    service_type_param = request.args.get("service_type", "").strip()

    if bike_id_param:
        bike_obj_id = parse_object_id(bike_id_param)
        if not bike_obj_id:
            return jsonify({"error": "Invalid 'motorcycle_id' filter."}), 400
        query["motorcycle_id"] = bike_obj_id

    if service_type_param:
        query["service_type"] = service_type_param

    try:
        db = get_db()
        bike_map = get_bike_lookup(db)
        records = list(
            db.maintenance.find(query).sort([("service_date", -1), ("_id", -1)])
        )
        return jsonify([serialize_maintenance(r, bike_map) for r in records]), 200
    except PyMongoError as exc:
        return jsonify({"error": f"Failed to fetch maintenance records: {exc}"}), 500


@bp.route("/api/maintenance", methods=["POST"])
def create_maintenance():
    data = request.get_json(silent=True)
    try:
        db = get_db()
        cleaned, err, status = validate_maintenance_payload(db, data)
        if err:
            return jsonify({"error": err}), status

        result = db.maintenance.insert_one(cleaned)

        # Keep the motorcycle's current odometer up-to-date if service reading is higher
        db.motorcycles.update_one(
            {
                "_id": cleaned["motorcycle_id"],
                "current_odometer": {"$lt": cleaned["odometer_reading"]},
            },
            {"$set": {"current_odometer": cleaned["odometer_reading"]}},
        )

        created = db.maintenance.find_one({"_id": result.inserted_id})
        bike_map = get_bike_lookup(db)
        return jsonify(serialize_maintenance(created, bike_map)), 201
    except PyMongoError as exc:
        return jsonify({"error": f"Failed to create maintenance record: {exc}"}), 500


@bp.route("/api/maintenance/<record_id>", methods=["GET"])
def get_maintenance(record_id):
    obj_id = parse_object_id(record_id)
    if not obj_id:
        return jsonify({"error": "Invalid maintenance record ID format."}), 400

    try:
        db = get_db()
        record = db.maintenance.find_one({"_id": obj_id})
        if not record:
            return jsonify({"error": "Maintenance record not found."}), 404
        bike_map = get_bike_lookup(db)
        return jsonify(serialize_maintenance(record, bike_map)), 200
    except PyMongoError as exc:
        return jsonify({"error": f"Failed to fetch maintenance record: {exc}"}), 500


@bp.route("/api/maintenance/<record_id>", methods=["PUT"])
def update_maintenance(record_id):
    obj_id = parse_object_id(record_id)
    if not obj_id:
        return jsonify({"error": "Invalid maintenance record ID format."}), 400

    data = request.get_json(silent=True)
    try:
        db = get_db()
        cleaned, err, status = validate_maintenance_payload(db, data)
        if err:
            return jsonify({"error": err}), status

        result = db.maintenance.update_one({"_id": obj_id}, {"$set": cleaned})
        if result.matched_count == 0:
            return jsonify({"error": "Maintenance record not found."}), 404

        db.motorcycles.update_one(
            {
                "_id": cleaned["motorcycle_id"],
                "current_odometer": {"$lt": cleaned["odometer_reading"]},
            },
            {"$set": {"current_odometer": cleaned["odometer_reading"]}},
        )

        updated = db.maintenance.find_one({"_id": obj_id})
        bike_map = get_bike_lookup(db)
        return jsonify(serialize_maintenance(updated, bike_map)), 200
    except PyMongoError as exc:
        return jsonify({"error": f"Failed to update maintenance record: {exc}"}), 500


@bp.route("/api/maintenance/<record_id>", methods=["DELETE"])
def delete_maintenance(record_id):
    obj_id = parse_object_id(record_id)
    if not obj_id:
        return jsonify({"error": "Invalid maintenance record ID format."}), 400

    try:
        db = get_db()
        result = db.maintenance.delete_one({"_id": obj_id})
        if result.deleted_count == 0:
            return jsonify({"error": "Maintenance record not found."}), 404
        return jsonify({"message": "Maintenance record deleted.", "deleted_id": record_id}), 200
    except PyMongoError as exc:
        return jsonify({"error": f"Failed to delete maintenance record: {exc}"}), 500


# ---------------------------------------------------------------------------
# Dashboard Statistics Endpoint (/api/dashboard)
# ---------------------------------------------------------------------------


@bp.route("/api/dashboard", methods=["GET"])
def get_dashboard():
    try:
        db = get_db()
        today = date.today()
        bike_map = get_bike_lookup(db)
        expense_map = get_bike_expense_map(db)

        total_bikes = len(bike_map)
        all_maintenance = list(db.maintenance.find().sort([("service_date", -1), ("_id", -1)]))
        total_records = len(all_maintenance)
        total_expenses = round(sum(float(r.get("cost", 0.0)) for r in all_maintenance), 2)

        reminders = []
        overdue_count = 0
        due_soon_count = 0
        upcoming_count = 0

        for record in all_maintenance:
            next_date_str = (record.get("next_service_date") or "").strip()
            if not next_date_str:
                continue
            try:
                due_date = datetime.strptime(next_date_str, "%Y-%m-%d").date()
            except ValueError:
                continue

            days_remaining = (due_date - today).days
            if days_remaining < 0:
                status = "overdue"
                overdue_count += 1
            elif days_remaining <= 14:
                status = "due_soon"
                due_soon_count += 1
            else:
                status = "upcoming"
                upcoming_count += 1

            serialized = serialize_maintenance(record, bike_map)
            serialized["days_remaining"] = days_remaining
            serialized["status"] = status
            reminders.append(serialized)

        reminders.sort(key=lambda r: r["next_service_date"])

        expenses_by_bike = [
            serialize_bike(bike, expense_map) for bike in bike_map.values()
        ]
        expenses_by_bike.sort(key=lambda b: b["total_expense"], reverse=True)

        recent_services = [serialize_maintenance(r, bike_map) for r in all_maintenance[:5]]

        return jsonify(
            {
                "total_motorcycles": total_bikes,
                "total_maintenance_records": total_records,
                "total_expenses": total_expenses,
                "overdue_count": overdue_count,
                "due_soon_count": due_soon_count,
                "upcoming_count": due_soon_count + upcoming_count,
                "total_reminders": len(reminders),
                "reminders": reminders,
                "expenses_by_bike": expenses_by_bike,
                "recent_services": recent_services,
            }
        ), 200
    except PyMongoError as exc:
        return jsonify({"error": f"Failed to load dashboard data: {exc}"}), 500
