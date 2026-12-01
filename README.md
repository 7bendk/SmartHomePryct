# SmartHome (CommandFlow)

Aplicación web para la interpretación, validación, optimización y ejecución de instrucciones sobre dispositivos inteligentes simulados (luces, ventiladores, puertas, alarmas y sensores).

## Requisitos previos
- Docker Desktop instalado y en ejecución.
- Node.js 20.19 o superior para ejecutar el frontend fuera de Docker.
- Python 3.12 para el backend local o Docker.

## Ejecución rápida con Docker Compose
```bash
docker compose up --build
```

Servicios disponibles:
- Frontend: http://localhost:3000
- API: http://localhost:8000
- Documentación interactiva: http://localhost:8000/docs
- Mailpit: http://localhost:8025

## Backend local en Windows
```powershell
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
.venv\Scripts\python.exe -m pytest -q backend
.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --reload --port 8000
```

En VS Code, selecciona `.venv\Scripts\python.exe` como intérprete de Python.

## Frontend local
```powershell
cd frontend
npm install
npm run dev
```