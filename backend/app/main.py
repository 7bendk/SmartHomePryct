import json
from contextlib import asynccontextmanager
from datetime import timezone
from fastapi import FastAPI, Depends, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy import update
from sqlalchemy.exc import SQLAlchemyError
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


def save_symbol_table_to_db(db: Session, table: dict, original_states: dict, written_devices: list[str]):
    """Prepara los cambios sin sobrescribir estados ajenos ni confirmar la transacción."""
    for name in sorted(written_devices):
        previous_state = original_states[name]
        result = db.execute(
            update(Device)
            .where(Device.name == name, Device.state == str(previous_state))
            .values(state=str(table[name]["estado"]))
            .execution_options(synchronize_session=False)
        )
        if result.rowcount != 1:
            raise HTTPException(
                status_code=409,
                detail=f"'{name}' cambió durante la ejecución. Actualiza los dispositivos y vuelve a intentarlo.",
            )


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
def get_history(
    db: Session = Depends(get_db),
    limit: int = Query(default=30, ge=1, le=100),
    before_id: int | None = Query(default=None, ge=1),
):
    query = db.query(ExecutionHistory)
    if before_id is not None:
        query = query.filter(ExecutionHistory.id < before_id)
    rows = query.order_by(ExecutionHistory.id.desc()).limit(limit).all()
    return [
        {
            "id": r.id,
            "command": r.command_text,
            "success": r.success,
            "output": r.output,
            "created_at": r.created_at.replace(tzinfo=timezone.utc).isoformat(),
        }
        for r in rows
    ]


@app.get("/api/notifications")
def get_notifications(db: Session = Depends(get_db)):
    rows = db.query(Notification).order_by(Notification.id.desc()).limit(20).all()
    return [
        {"id": r.id, "message": r.message, "created_at": r.created_at.replace(tzinfo=timezone.utc).isoformat()}
        for r in rows
    ]


@app.post("/api/execute")
def execute_code(payload: CommandRequest, db: Session = Depends(get_db)):
    code = payload.code.strip()
    if not code:
        raise HTTPException(status_code=400, detail="La consola está vacía.")

    symbol_table = load_symbol_table_from_db(db)
    original_states = {name: info["estado"] for name, info in symbol_table.items()}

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

        # 7. Guardar estados, notificaciones e historial en una sola transacción.
        save_symbol_table_to_db(db, symbol_table, original_states, vm_result["dispositivos_escritos"])
        for msg in vm_result["notificaciones"]:
            db.add(Notification(message=msg))

        pending_emails = vm_result["correos"]
        history = ExecutionHistory(
            command_text=code,
            success=not pending_emails,
            output="\n".join(vm_result["resultados"]),
        )
        db.add(history)
        db.commit()

        # 8. Enviar solo después de guardar la ejecución; SMTP no admite rollback.
        email_logs = []
        for mail in pending_emails:
            res = send_email_smtp(mail["destinatario"], mail["mensaje"])
            email_logs.append(res)
            vm_result["resultados"].append(res["detalle"])

        success = all(mail["enviado"] for mail in email_logs)
        if pending_emails:
            history.success = success
            history.output = "\n".join(vm_result["resultados"])
            try:
                db.commit()
            except SQLAlchemyError as exc:
                db.rollback()
                raise HTTPException(
                    status_code=503,
                    detail="Las instrucciones se guardaron y se intentó enviar el correo, pero no se pudo actualizar su historial. Consulta Mailpit antes de repetir el envío.",
                ) from exc

        return {
            "success": success,
            "error_type": None if success else "EmailDeliveryError",
            "error_message": None if success else "Las instrucciones se guardaron, pero uno o más correos no pudieron enviarse.",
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
