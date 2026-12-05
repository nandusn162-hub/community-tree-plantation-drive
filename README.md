# GreenWatch — Community Tree Plantation & Digital Survival-Rate Monitoring System

A full-stack community tree plantation and ecological survival monitoring platform built with **Python Flask, SQLite (Flask-SQLAlchemy), HTML5, CSS3, JavaScript, Chart.js, Leaflet + OpenStreetMap, Python `qrcode`, and `html5-qrcode`**.

Designed to run completely locally on Windows (`http://127.0.0.1:5000`) in both **Visual Studio Code** and **Google Antigravity** with zero cloud-only dependencies.

---

## Official Project Methodology

```text
PLANT  →  REGISTER  →  INSPECT  →  ANALYSE  →  ACT
```

### Mandatory Survival Rate Formula
$$\text{Survival Rate (\%)} = \left(\frac{\text{Alive Saplings}}{\text{Total Saplings Planted}}\right) \times 100$$

- **Every registered sapling** is counted in `Total Saplings Planted`.
- Current condition is determined strictly from each sapling's **latest dated inspection record**.
- Saplings with zero inspections are classified as **Uninspected (Pending Verification)** — never assumed alive and strictly separated from **Dead**.
- Inspection records are **append-only** so earlier inspection history is never overwritten or lost.

---

## Implemented Modules (All 10 Modules)

1. **Sapling Registry**: Unique Sapling ID, species, zone, location, plantation date, planter/volunteer, drive, photo upload, GPS coordinates, search, multi-filters, pagination, edit, and details view.
2. **Inspection Log**: Dated append-only inspection timeline, condition (`Alive`, `Needs Attention`, `Dead`), height, watering/maintenance details, photo upload, 7/30/60/90-day milestone progress, and overdue tracking.
3. **Survival Analytics**: Overall, species-wise, zone-wise, monthly plantation, inspection coverage, and historical survival trends calculated strictly from SQLite records.
4. **Attention Alerts**: Auto-flags `Needs Attention`, `Dead`, overdue inspections, missing Day-7 follow-ups, and watering needs with priority levels, care action history, resolution tracking, and dead sapling replacement.
5. **Dashboard & Reports**: 9 live KPIs, 6 Chart.js graphs, 7 downloadable CSV reports, and a printable project summary.
6. **Volunteer Management**: Registration, login, profiles, contribution dashboard, leaderboard, participation history, and printable digital participation certificates.
7. **Interactive Plantation Map**: Leaflet + OpenStreetMap with color-coded markers (Green=Alive, Yellow=Needs Attention, Red=Dead, Grey=Uninspected), filters, zone overlays, and click-on-map coordinate picker.
8. **Reminders & Notifications**: DB-persisted reminders for 7/30/60/90-day checks, watering schedules, overdue inspections, and attention alerts + upcoming schedule view.
9. **QR-Based Sapling Tracking**: Unique PNG QR code per sapling linking to its details page, PNG download, printable QR label sheets, browser camera QR scanner, image-upload scan fallback, and manual Sapling ID lookup.
10. **Environmental Impact & Community Engagement**: Drives with volunteer enrollment, tree adoption, public statistics, and clearly labeled educational ecological impact estimates.

---

## Folder Structure

```text
Tree_Plantation/
├── app.py                  # Flask application factory & local server entry point
├── config.py               # Configuration & directory paths
├── extensions.py           # Shared SQLAlchemy instance
├── models.py               # All 10 SQLAlchemy database tables & relationships
├── requirements.txt        # Python dependencies
├── .env.example            # Sample environment configuration
├── .vscode/launch.json     # VS Code F5 run/debug configuration
├── services/               # Analytics, alerts, reminders, QR, CSV reports & sample seeder
├── routes/                 # Modular Flask blueprints
├── static/                 # CSS, JS (charts, Leaflet map, QR scanner), SVGs, uploads & QR PNGs
├── templates/              # Responsive Jinja2 HTML templates (18 pages + print views)
└── tests/                  # Pytest automated verification suite
```

---

## Windows PowerShell & VS Code Setup Guide

Open the `Tree_Plantation` folder in **Visual Studio Code** and open a **PowerShell terminal** (`Ctrl + ~`):

### 1. Create Python Virtual Environment
```powershell
python -m venv .venv
```

### 2. Activate the Virtual Environment
```powershell
.\.venv\Scripts\Activate.ps1
```
*(If PowerShell blocks script execution, run once: `Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned`)*

### 3. Install Dependencies
```powershell
pip install -r requirements.txt
```

### 4. (Optional) Configure `.env`
```powershell
Copy-Item .env.example .env
```

### 5. Initialize SQLite Database & Load Sample Data
*(The app also auto-creates the database and seeds sample data automatically on first launch.)*
```powershell
flask --app app init-db
```

### 6. Run the Application Locally
```powershell
python app.py
```
*(Or in VS Code, press **F5** using the included `.vscode/launch.json` configuration.)*

Open your browser at:
**http://127.0.0.1:5000**

---

## Demo Login Credentials

| Role | Email / Username | Password |
| :--- | :--- | :--- |
| **Administrator** | `admin@greenwatch.edu` (`admin`) | `Admin@123` |
| **Volunteer** | `aarav@greenwatch.edu` (`aarav`) | `Volunteer@123` |

---

## Running Automated Tests

```powershell
pytest -v
```

---

## Troubleshooting (Windows / VS Code)

- **Port 5000 already in use**: Close any other Flask process or run `flask --app app run --port 5001`.
- **Camera QR scanner blocked in browser**: Browsers allow camera access on `http://127.0.0.1` / `localhost`. If your device lacks a webcam or permission is denied, use the **Upload QR Image** or **Manual Sapling ID Lookup** fallback on the QR Management page.
- **Resetting Sample Data**: Sign in as Admin, open **Admin Panel**, and click **Reset & Reload Sample Data** (or run `flask --app app reset-sample-data`).
