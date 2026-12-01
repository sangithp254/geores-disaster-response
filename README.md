# GeoRes — Geospatial Intelligence & Disaster Response

**Regional Focus:** India &rarr; Tamil Nadu &rarr; Chennai (expandable to other Indian states and cities)  
**Coordinate System:** WGS84 (`13.0827° N, 80.2707° E` default centre for Chennai)  
**Measurement Units:** Kilometres (`km`), Metres (`m`), Celsius (`°C`)

## Project Structure

```text
c:\PROMPT WRAS- GEORES\
├── backend/
│   ├── app/
│   │   ├── __init__.py
│   │   └── main.py          # FastAPI API server
│   ├── .venv/               # Python virtual environment (ignored by Git)
│   ├── uploads/             # Uploaded disaster imagery queue (ignored by Git)
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/      # Modular dashboard components
│   │   ├── App.jsx          # Main GeoRes dashboard layout
│   │   └── index.css        # Tailwind CSS + dark command-centre theme
│   ├── package.json
│   └── vite.config.js       # Vite + Tailwind plugin + /api proxy
├── .gitignore
└── README.md
```

## How to Run GeoRes Locally

Open **two** terminal windows in `c:\PROMPT WRAS- GEORES`:

### 1. Start the Backend (FastAPI)

```powershell
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

- API Health Check: http://127.0.0.1:8000/api/health
- Interactive API Docs: http://127.0.0.1:8000/docs

### 2. Start the Frontend (React + Vite)

```powershell
cd frontend
npm run dev
```

- Dashboard URL: http://localhost:5173

## Data Transparency Notice

- **Demonstration Data:** All sample disaster statistics and Chennai hazard scenarios in this initial build are clearly labelled as `DEMONSTRATION`.
- **Live & Historical Data:** Official feeds from **IMD**, **TNSDMA**, **NDMA**, **INCOIS**, and **ISRO / NRSC** are listed as planned integrations and are not connected yet.
- **AI Analysis:** Uploaded images are safely stored in `backend/uploads/` with status `QUEUED_AWAITING_MODEL` — no fake AI results are generated.
