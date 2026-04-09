# Run Instructions (Backend + Frontend)

This project root is:

`C:\Users\Shamil SJ\Downloads\agentic-market-simulation-engine-clean (2)\agentic-market-simulation-engine-clean`

## 1) Open terminal in project root

```powershell
Set-Location "C:\Users\Shamil SJ\Downloads\agentic-market-simulation-engine-clean (2)\agentic-market-simulation-engine-clean"
```

## 2) Run backend (PowerShell)

### Recommended (works even when script signing is enforced)

```powershell
Set-Location "C:\Users\Shamil SJ\Downloads\agentic-market-simulation-engine-clean (2)\agentic-market-simulation-engine-clean"
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass -Force
.\start-backend.ps1
```

Backend URL:

- `http://localhost:8000`
- `http://localhost:8000/docs` (Swagger UI)

### Alternative (manual backend commands)

```powershell
Set-Location "C:\Users\Shamil SJ\Downloads\agentic-market-simulation-engine-clean (2)\agentic-market-simulation-engine-clean\backend"

if (-not (Test-Path ".venv\Scripts\python.exe")) {
  python -m venv .venv
}

.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

## 3) Run frontend (PowerShell)

### Recommended (works even when script signing is enforced)

```powershell
Set-Location "C:\Users\Shamil SJ\Downloads\agentic-market-simulation-engine-clean (2)\agentic-market-simulation-engine-clean"
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass -Force
.\start-frontend.ps1
```

Frontend URL:

- `http://localhost:3000`

### Alternative (manual frontend commands)

```powershell
Set-Location "C:\Users\Shamil SJ\Downloads\agentic-market-simulation-engine-clean (2)\agentic-market-simulation-engine-clean\frontend"
npm install
npm run dev
```

## 4) Run both in two terminals

Terminal 1 (backend):

```powershell
Set-Location "C:\Users\Shamil SJ\Downloads\agentic-market-simulation-engine-clean (2)\agentic-market-simulation-engine-clean"
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass -Force
.\start-backend.ps1
```

Terminal 2 (frontend):

```powershell
Set-Location "C:\Users\Shamil SJ\Downloads\agentic-market-simulation-engine-clean (2)\agentic-market-simulation-engine-clean"
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass -Force
.\start-frontend.ps1
```

## 5) Stop servers

In each terminal where the server is running:

```powershell
Ctrl + C
```
