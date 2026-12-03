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

## Comportamiento de las instrucciones
- Cada pulsación de **Ejecutar instrucciones** evalúa el programa una vez, usando los estados disponibles en ese momento. Las condiciones `SI` no crean reglas permanentes; al cambiar un sensor puedes volver a ejecutar el programa.
- Los estados modificados, las notificaciones y el historial de una ejecución se guardan juntos. Si otro pedido modifica un dispositivo antes de guardar un cambio sobre él, la API responde con un conflicto; actualiza el panel y vuelve a ejecutar.
- Los correos se intentan enviar después de guardar la ejecución. Un fallo de SMTP se muestra como error, conservando los cambios de dispositivos y el detalle del compilador. Si no se puede registrar el resultado del envío, consulta Mailpit antes de repetirlo: un envío SMTP no puede deshacerse.
- El panel muestra el análisis semántico y las fechas locales. El historial permite navegar a ejecuciones anteriores; **Actualizar panel** consulta los últimos estados y vuelve al historial reciente.

## Comprobaciones
Desde la raíz, con el entorno de Python activado:
```powershell
python -m pytest -q backend
```
En `frontend`:
```powershell
npm run typecheck
npm test
npm run build
```
Las pruebas de la API usan una base SQLite temporal y simulan el correo; no modifican los datos de la aplicación ni envían mensajes reales.
