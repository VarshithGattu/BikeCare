# BikeCare – Motorcycle Maintenance & Service Tracker

BikeCare is a simple, beginner-friendly full-stack web application that helps motorcycle owners track their bikes, service history, maintenance expenses, upcoming service dates, and overdue maintenance.

This project is designed to teach you how **two separate Docker containers** communicate over a Docker network:
1. The **MongoDB container** (`bikecare-mongo`, Compose service `mongo`) running `mongo:latest`.
2. The **BikeCare Flask container** (`bikecare-web`, Compose service `web`) running the Python backend and web UI.

---

## What BikeCare Does

- **Dashboard:** Shows total registered motorcycles, total maintenance records, total maintenance expenses, upcoming services, overdue services, per-bike expense summaries, and recent service activity.
- **My Bikes:** Add, view, edit, and delete motorcycles (brand, model, registration number, purchase date, current odometer, and next due service).
- **Maintenance History & Add Service:** Log engine oil changes, chain cleaning & lubrication, brake inspections, tyre replacements, battery replacements, and general servicing with cost, odometer, notes, and next service due dates.
- **Service Reminders:** Automatically calculates whether upcoming maintenance is **Overdue**, **Due Soon** (within 14 days), or **Upcoming**.

---

## Technologies Used

- **Frontend:** HTML5, CSS3, Vanilla JavaScript
- **Backend:** Python 3.12, Flask, Flask REST APIs
- **Database:** MongoDB (`mongo:latest`) with PyMongo
- **Containerization:** Docker & Docker Compose

---

## How the Application Works

1. Your browser loads the dark-themed HTML/CSS/JS pages served by Flask on `http://localhost:5000`.
2. JavaScript (`app/static/js/script.js`) calls Flask's REST API endpoints (`/api/dashboard`, `/api/bikes`, `/api/maintenance`) using `fetch()`.
3. Flask (`app/routes.py`) validates the input and uses PyMongo (`app/database.py`) to read and write documents in the `bikecare` database (`motorcycles` and `maintenance` collections).
4. Maintenance records reference their motorcycle using MongoDB `ObjectId` (`motorcycle_id`).

---

## Docker Concepts Explained Simply

### What Are Docker Images and Containers?
- **Docker Image:** A read-only blueprint/template used to create containers (for example, `mongo:latest` or `bikecare-web:latest`).
- **Docker Container:** A running (or stopped) instance created from an image (for example, `bikecare-mongo` and `bikecare-web`).

### What Are Docker Networks?
- Docker Compose automatically creates a bridge network for your project so services defined in `docker-compose.yml` can discover each other by **service name**.
- Because the database service is named `mongo` (running as container `bikecare-mongo`), Docker's internal DNS resolves `mongo` from inside `bikecare-web`.

### How Flask Communicates with MongoDB
- Both `web` (`bikecare-web`) and `mongo` (`bikecare-mongo`) share the Docker Compose network.
- Inside the Flask container, the `MONGO_URI` environment variable is set to:
  ```text
  mongodb://mongo:27017/bikecare
  ```
- Notice that:
  - We do **not** use `localhost` or `127.0.0.1` (inside `bikecare-web`, `localhost` refers to the Flask container itself, not MongoDB).
  - Port **`27017`** is mapped to your host (`27017:27017`) so you can also inspect the database locally with `mongosh` or MongoDB Compass if desired.

---

## Project Structure

```text
bikecare/
├── app/
│   ├── __init__.py          # Flask application factory
│   ├── database.py          # PyMongo setup, indexes, and sample seed data
│   ├── routes.py            # Page routes and REST API endpoints
│   ├── templates/
│   │   ├── index.html       # Dashboard page
│   │   ├── bikes.html       # My Bikes & Add/Edit Motorcycle page
│   │   └── maintenance.html # Maintenance History & Add/Edit Service page
│   └── static/
│       ├── css/
│       │   └── style.css    # Dark-themed responsive stylesheet
│       └── js/
│           └── script.js    # Frontend REST API calls & UI interactions
├── Dockerfile               # Builds the BikeCare Flask image
├── docker-compose.yml       # Runs 'web' (bikecare-web) and 'mongo' (bikecare-mongo)
├── requirements.txt         # Python dependencies (Flask, pymongo, python-dotenv)
├── .env.example             # Template environment configuration
├── .dockerignore            # Excludes local files from Docker build context
├── run.py                   # Flask entry point (0.0.0.0:5000)
└── README.md                # Project documentation
```

---

## Windows PowerShell Operations Guide

Open **Windows PowerShell** and move into the project directory:

```powershell
cd d:\ZENV\bikecare
```

### 1. Inspect Docker Images and Containers

View your Docker images and containers:

```powershell
docker images
docker ps -a
```

Inspect the MongoDB container (`bikecare-mongo`):

```powershell
docker inspect bikecare-mongo
```

### 2. Configure Environment Variables

Copy `.env.example` to `.env` (if not already present):

```powershell
Copy-Item .env.example .env
```

Default `.env` values:

```env
MONGO_URI=mongodb://mongo:27017/bikecare
MONGO_DB_NAME=bikecare
FLASK_PORT=5000
FLASK_DEBUG=false
AUTO_SEED=true
```

### 3. Build and Start the Application

Build the Flask image and start both `bikecare-web` and `bikecare-mongo`:

```powershell
docker-compose up -d --build
```

*(Note: Depending on your Docker Desktop setup, `docker-compose` or `docker compose` may be used; on this machine `docker-compose` is installed.)*

Open your browser to:
- **Dashboard:** `http://localhost:5000`
- **My Bikes:** `http://localhost:5000/bikes`
- **Maintenance History:** `http://localhost:5000/maintenance`
- **Add Motorcycle:** `http://localhost:5000/bikes?action=add`
- **Add Service:** `http://localhost:5000/maintenance?action=add`

### 4. Check Container Status

Check both the Flask container and the MongoDB container:

```powershell
docker ps
```

Check Flask health endpoint:

```powershell
Invoke-RestMethod http://localhost:5000/api/health
```

### 5. View Application Logs

View Flask logs (`bikecare-web`):

```powershell
docker-compose logs -f web
```

Press `Ctrl + C` to exit log streaming.

To check MongoDB logs (`bikecare-mongo`):

```powershell
docker logs --tail 50 bikecare-mongo
```

### 6. Inspect MongoDB Collections

Run `mongosh` inside `bikecare-mongo` to view the `bikecare` database and collections:

```powershell
docker exec -it bikecare-mongo mongosh bikecare --eval "show collections; db.motorcycles.find().pretty(); db.maintenance.find().pretty();"
```

Or open an interactive `mongosh` prompt:

```powershell
docker exec -it bikecare-mongo mongosh bikecare
```

### 7. Stop Containers

Stop both containers without removing them:

```powershell
docker-compose stop
```

Or stop only the Flask container (leaving `bikecare-mongo` running):

```powershell
docker-compose stop web
```

### 8. Restart the Application

Restart only the Flask container without affecting MongoDB:

```powershell
docker-compose restart web
```

Or start everything back up after stopping:

```powershell
docker-compose up -d
```

### 9. Remove Containers While Preserving Database Data

Stop and remove containers while keeping the `mongo_data` Docker volume intact:

```powershell
docker-compose down
```

If you want to remove containers **and** delete all saved database records in `mongo_data`:

```powershell
docker-compose down -v
```

---

## REST API Reference

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Checks Flask and MongoDB connectivity |
| `POST` | `/api/seed` | Seeds sample data if collections are empty |
| `GET` | `/api/bikes` | List all motorcycles with expense totals & next service date |
| `POST` | `/api/bikes` | Add a new motorcycle |
| `GET` | `/api/bikes/<id>` | Get a single motorcycle by ID |
| `PUT` | `/api/bikes/<id>` | Update a motorcycle |
| `DELETE` | `/api/bikes/<id>` | Delete a motorcycle and its linked maintenance records |
| `GET` | `/api/maintenance` | List maintenance records (`?motorcycle_id=`, `?service_type=`) |
| `POST` | `/api/maintenance` | Create a maintenance record |
| `GET` | `/api/maintenance/<id>` | Get a single maintenance record |
| `PUT` | `/api/maintenance/<id>` | Update a maintenance record |
| `DELETE` | `/api/maintenance/<id>` | Delete a maintenance record |
| `GET` | `/api/dashboard` | Get dashboard totals, reminders, and per-bike expenses |
