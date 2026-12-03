import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import sessionmaker

from app import database, main
from app.models import Device, ExecutionHistory


@pytest.fixture
def api(tmp_path, monkeypatch):
    engine = create_engine(
        f"sqlite:///{(tmp_path / 'test.db').as_posix()}",
        connect_args={"check_same_thread": False},
    )
    sessions = sessionmaker(bind=engine, autoflush=False)
    monkeypatch.setattr(main, "engine", engine)
    monkeypatch.setattr(main, "SessionLocal", sessions)
    monkeypatch.setattr(database, "SessionLocal", sessions)
    with TestClient(main.app, raise_server_exceptions=False) as client:
        yield client, sessions
    engine.dispose()


def device_states(client):
    return {device["name"]: device["state"] for device in client.get("/api/devices").json()}


def test_existing_execution_flow(api):
    client, _ = api
    response = client.post("/api/execute", json={"code": (
        'ENCENDER luz_sala\nABRIR puerta_principal\nDESACTIVAR alarma1\n'
        'SI temperatura > 30 ENTONCES ENCENDER ventilador1\n'
        'CONSULTAR luz_sala\nLISTAR DISPOSITIVOS\nNOTIFICAR "Prueba"'
    )})
    data = response.json()
    assert response.status_code == 200 and data["success"]
    assert device_states(client) == {
        "luz_sala": "ENCENDIDO", "puerta_principal": "ABIERTA",
        "alarma1": "DESACTIVADA", "ventilador1": "ENCENDIDO", "temperatura": 32,
    }
    assert all(data[key] for key in ["tokens", "ast", "semantic_actions", "ir_initial", "ir_optimized"])
    notification = client.get("/api/notifications").json()[0]
    assert notification["message"] == "Prueba"
    assert notification["created_at"].endswith("+00:00")
    assert client.get("/api/history").json()[0]["success"]


@pytest.mark.parametrize("code,error_type", [
    ("ENCENDER luz_sala@", "LexicalError"),
    ("ENCENDER", "ParserError"),
    ("ENCENDER luz_sala\nENCENDER alarma1", "SemanticError"),
])
def test_validation_errors_do_not_apply_changes(api, code, error_type):
    client, _ = api
    before = device_states(client)
    data = client.post("/api/execute", json={"code": code}).json()
    assert data["success"] is False and data["error_type"] == error_type
    assert device_states(client) == before
    assert client.get("/api/history").json()[0]["success"] is False


def test_sensor_and_one_shot_condition_keep_their_behavior(api):
    client, _ = api
    assert client.post("/api/devices/temperatura/sensor", json={"value": 20}).status_code == 200
    client.post("/api/execute", json={"code": "SI temperatura > 30 ENTONCES ENCENDER ventilador1"})
    client.post("/api/devices/temperatura/sensor", json={"value": 35})
    assert device_states(client)["ventilador1"] == "APAGADO"
    assert client.post("/api/devices/no_existe/sensor", json={"value": 20}).status_code == 404


@pytest.mark.parametrize("change_light", [False, True])
def test_saving_snapshot_does_not_revert_another_sensor_update(api, change_light):
    client, sessions = api
    with sessions() as db:
        table = main.load_symbol_table_from_db(db)
        original = {name: info["estado"] for name, info in table.items()}
        client.post("/api/devices/temperatura/sensor", json={"value": 38})
        if change_light:
            table["luz_sala"]["estado"] = "ENCENDIDO"
        main.save_symbol_table_to_db(db, table, original, ["luz_sala"] if change_light else [])
        db.commit()
    states = device_states(client)
    assert states["temperatura"] == 38
    assert states["luz_sala"] == ("ENCENDIDO" if change_light else "APAGADO")


def test_conflicting_write_rolls_back_other_changes(api, monkeypatch):
    client, sessions = api
    save = main.save_symbol_table_to_db
    def save_after_other_request(db, table, original, written_devices):
        with sessions() as other:
            other.query(Device).filter_by(name="puerta_principal").update({"state": "ABIERTA"})
            other.commit()
        save(db, table, original, written_devices)
    monkeypatch.setattr(main, "save_symbol_table_to_db", save_after_other_request)
    response = client.post("/api/execute", json={"code": 'ENCENDER luz_sala\nABRIR puerta_principal\nNOTIFICAR "Prueba"'})
    assert response.status_code == 409
    assert device_states(client)["luz_sala"] == "APAGADO"
    assert device_states(client)["puerta_principal"] == "ABIERTA"
    assert client.get("/api/history").json() == []
    assert client.get("/api/notifications").json() == []


def test_idempotent_command_detects_a_concurrent_change(api, monkeypatch):
    client, sessions = api
    save = main.save_symbol_table_to_db
    def save_after_other_request(db, table, original, written_devices):
        with sessions() as other:
            other.query(Device).filter_by(name="luz_sala").update({"state": "ENCENDIDO"})
            other.commit()
        save(db, table, original, written_devices)
    monkeypatch.setattr(main, "save_symbol_table_to_db", save_after_other_request)
    response = client.post("/api/execute", json={"code": "APAGAR luz_sala"})
    assert response.status_code == 409
    assert device_states(client)["luz_sala"] == "ENCENDIDO"


def test_failed_commit_rolls_back_all_changes_and_does_not_send_email(api, monkeypatch):
    client, sessions = api
    sent = []
    monkeypatch.setattr(main, "send_email_smtp", lambda *args: sent.append(args))
    def fail_commit(self):
        raise SQLAlchemyError("Simulated commit failure")
    with monkeypatch.context() as patch:
        patch.setattr(sessions.class_, "commit", fail_commit)
        response = client.post("/api/execute", json={"code": (
            'ENCENDER luz_sala\nNOTIFICAR "Prueba"\n'
            'ENVIAR CORREO A "casa@ejemplo.com" MENSAJE "Hola"'
        )})
    assert response.status_code == 503
    assert device_states(client)["luz_sala"] == "APAGADO"
    assert client.get("/api/notifications").json() == []
    assert client.get("/api/history").json() == []
    assert sent == []


@pytest.mark.parametrize("delivered", [True, False])
def test_email_result_matches_response_and_persisted_history(api, monkeypatch, delivered):
    client, sessions = api
    def send_email(recipient, message):
        with sessions() as db:
            assert db.query(ExecutionHistory).count() == 1
            assert db.query(Device).filter_by(name="luz_sala").one().state == "ENCENDIDO"
        return {"enviado": delivered, "detalle": "Entregado" if delivered else "SMTP no disponible"}
    monkeypatch.setattr(main, "send_email_smtp", send_email)
    data = client.post("/api/execute", json={"code": (
        'ENCENDER luz_sala\nENVIAR CORREO A "casa@ejemplo.com" MENSAJE "Hola"'
    )}).json()
    assert data["success"] is delivered
    assert data["emails"][0]["enviado"] is delivered
    assert data["error_type"] == (None if delivered else "EmailDeliveryError")
    assert data["results"] and data["semantic_actions"]
    assert client.get("/api/history").json()[0]["success"] is delivered


def test_email_history_failure_keeps_execution_and_reports_delivery_uncertainty(api, monkeypatch):
    client, sessions = api
    real_commit = sessions.class_.commit
    commits = 0
    def fail_second_commit(self):
        nonlocal commits
        commits += 1
        if commits == 2:
            raise SQLAlchemyError("Simulated mail history failure")
        return real_commit(self)
    monkeypatch.setattr(main, "send_email_smtp", lambda *args: {"enviado": True, "detalle": "Entregado"})
    with monkeypatch.context() as patch:
        patch.setattr(sessions.class_, "commit", fail_second_commit)
        response = client.post("/api/execute", json={"code": (
            'ENCENDER luz_sala\nNOTIFICAR "Prueba"\n'
            'ENVIAR CORREO A "casa@ejemplo.com" MENSAJE "Hola"'
        )})
    assert response.status_code == 503 and "Consulta Mailpit" in response.json()["detail"]
    assert device_states(client)["luz_sala"] == "ENCENDIDO"
    assert client.get("/api/notifications").json()[0]["message"] == "Prueba"
    assert client.get("/api/history").json()[0]["success"] is False


def test_history_pagination_reaches_old_entries_without_duplicates(api):
    client, sessions = api
    with sessions() as db:
        db.add_all([ExecutionHistory(command_text=f"CONSULTAR luz_sala {i}", success=True, output="ok") for i in range(35)])
        db.commit()
    assert len(client.get("/api/history").json()) == 30
    ids = []
    params = {"limit": 8}
    while True:
        page = client.get("/api/history", params=params).json()
        if not page:
            break
        assert all(row["created_at"].endswith("+00:00") for row in page)
        ids.extend(row["id"] for row in page)
        params["before_id"] = page[-1]["id"]
    assert len(ids) == len(set(ids)) == 35
    assert ids == sorted(ids, reverse=True)
    assert client.get("/api/history?limit=0").status_code == 422


def test_sensor_database_failure_is_reported_and_rolled_back(api, monkeypatch):
    client, sessions = api
    def fail_commit(self):
        raise SQLAlchemyError("Simulated failure")
    with monkeypatch.context() as patch:
        patch.setattr(sessions.class_, "commit", fail_commit)
        response = client.post("/api/devices/temperatura/sensor", json={"value": 40})
    assert response.status_code == 503
    assert device_states(client)["temperatura"] == 32
