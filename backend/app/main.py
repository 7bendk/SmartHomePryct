import json
from contextlib import asynccontextmanager
from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy.orm import Session

from .database import Base, engine, get_db, SessionLocal
from .models import Device, ExecutionHistory, Notification
from .services.mailer import send_email_smtp
from .compiler.lexer import tokenize, LexicalError
from .compiler.parser import Parser, ParserError
from .compiler.semantic import SemanticAnalyzer, SemanticError, get_default_symbol_table
from .compiler.ir_generator import IRGenerator
from .compiler.optimizer import IROptimizer
from .compiler.executor import VirtualMachine


def seed_devices():
    """Inserta los dispositivos iniciales si la tabla está vacía."""
    db = SessionLocal()
    try:
        if db.query(Device).count() == 0:
            defaults = get_default_symbol_table()
            for name, info in defaults.items():
                db.add(
                    Device(
                        name=name,
                        device_type=info["tipo"],
                        state=str(info["estado"]),
                        allowed_ops=json.dumps(info["operaciones"]),
                        valid_states=json.dumps(info["estados_validos"]),
                    )
                )
            db.commit()
    finally:
        db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    _ = app
    Base.metadata.create_all(bind=engine)
    seed_devices()
    yield


app = FastAPI(title="SmartHome - CommandFlow API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class CommandRequest(BaseModel):
    code: str


class SensorUpdateRequest(BaseModel):
    value: int


def load_symbol_table_from_db(db: Session) -> dict:
    devices = db.query(Device).all()
    table = {}
    for d in devices:
        state_val = int(d.state) if d.device_type == "SENSOR" else d.state
        table[d.name] = {
            "tipo": d.device_type,
            "estado": state_val,
            "operaciones": json.loads(d.allowed_ops),
            "estados_validos": json.loads(d.valid_states),
        }
    return table


def save_symbol_table_to_db(db: Session, table: dict):
    for name, info in table.items():
        device = db.query(Device).filter(Device.name == name).first()
        if device:
            device.state = str(info["estado"])
    db.commit()


@app.get("/api/health")
def healthcheck():
    return {"status": "ok"}


@app.get("/api/devices")
def list_devices(db: Session = Depends(get_db)):
    devices = db.query(Device).order_by(Device.id).all()
    return [
        {
            "name": d.name,
            "type": d.device_type,
            "state": int(d.state) if d.device_type == "SENSOR" else d.state,
            "allowed_ops": json.loads(d.allowed_ops),
        }
        for d in devices
    ]


@app.post("/api/devices/{name}/sensor")
def update_sensor(name: str, payload: SensorUpdateRequest, db: Session = Depends(get_db)):
    device = db.query(Device).filter(Device.name == name, Device.device_type == "SENSOR").first()
    if not device:
        raise HTTPException(status_code=404, detail=f"Sensor '{name}' no encontrado.")
    device.state = str(payload.value)
    db.commit()
    return {"name": device.name, "state": payload.value}


@app.get("/api/history")
def get_history(db: Session = Depends(get_db)):
    rows = db.query(ExecutionHistory).order_by(ExecutionHistory.id.desc()).limit(30).all()
    return [
        {
            "id": r.id,
            "command": r.command_text,
            "success": r.success,
            "output": r.output,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@app.get("/api/notifications")
def get_notifications(db: Session = Depends(get_db)):
    rows = db.query(Notification).order_by(Notification.id.desc()).limit(20).all()
    return [
        {"id": r.id, "message": r.message, "created_at": r.created_at.isoformat()}
        for r in rows
    ]


@app.post("/api/execute")
def execute_code(payload: CommandRequest, db: Session = Depends(get_db)):
    code = payload.code.strip()
    if not code:
        raise HTTPException(status_code=400, detail="La consola está vacía.")

    symbol_table = load_symbol_table_from_db(db)

    try:
        # 1. Análisis Léxico
        tokens = tokenize(code)
        tokens_str = [repr(t) for t in tokens if t.type not in ("SALTO_LINEA", "EOF")]

        # 2. Análisis Sintáctico y AST
        ast = Parser(tokens).parse()

        # 3. Análisis Semántico
        semantic_actions = SemanticAnalyzer(symbol_table).analyze(ast)

        # 4. Generación de Código Intermedio (IR)
        ir_initial = IRGenerator().generate(ast)

        # 5. Optimización
        ir_optimized, opt_notes = IROptimizer().optimize(ir_initial)

        # 6. Ejecución (Máquina Virtual)
        vm_result = VirtualMachine(symbol_table).execute(ir_optimized)

        # 7. Persistir cambios de estado y notificaciones
        save_symbol_table_to_db(db, symbol_table)
        for msg in vm_result["notificaciones"]:
            db.add(Notification(message=msg))

        # 8. Enviar correos vía Mailpit
        email_logs = []
        for mail in vm_result["correos"]:
            res = send_email_smtp(mail["destinatario"], mail["mensaje"])
            email_logs.append(res)
            vm_result["resultados"].append(res["detalle"])

        # 9. Guardar en historial
        db.add(
            ExecutionHistory(
                command_text=code,
                success=True,
                output="\n".join(vm_result["resultados"]),
            )
        )
        db.commit()

        return {
            "success": True,
            "error_type": None,
            "error_message": None,
            "tokens": tokens_str,
            "ast": ast.to_dict(),
            "semantic_actions": semantic_actions,
            "ir_initial": [i.to_dict() for i in ir_initial],
            "ir_optimized": [i.to_dict() for i in ir_optimized],
            "optimizations": opt_notes,
            "results": vm_result["resultados"],
            "emails": email_logs,
            "devices": list_devices(db),
        }

    except (LexicalError, ParserError, SemanticError) as exc:
        error_type = type(exc).__name__
        db.add(ExecutionHistory(command_text=code, success=False, output=str(exc)))
        db.commit()
        return {
            "success": False,
            "error_type": error_type,
            "error_message": str(exc),
            "devices": list_devices(db),
        }