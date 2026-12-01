import pytest
from app.compiler.lexer import tokenize, LexicalError
from app.compiler.parser import Parser, ParserError
from app.compiler.semantic import (
    SemanticAnalyzer,
    SemanticError,
    get_default_symbol_table,
)
from app.compiler.ir_generator import IRGenerator
from app.compiler.optimizer import IROptimizer
from app.compiler.executor import VirtualMachine


def run_pipeline(code: str, table=None):
    tabla = table if table is not None else get_default_symbol_table()
    tokens = tokenize(code)
    ast = Parser(tokens).parse()
    SemanticAnalyzer(tabla).analyze(ast)
    ir_init = IRGenerator().generate(ast)
    ir_opt, notes = IROptimizer().optimize(ir_init)
    result = VirtualMachine(tabla).execute(ir_opt)
    return ir_init, ir_opt, notes, result


def test_encender_y_apagar_luz():
    _, _, _, res = run_pipeline("ENCENDER luz_sala")
    assert res["estado_dispositivos"]["luz_sala"] == "ENCENDIDO"

    _, _, _, res2 = run_pipeline("APAGAR luz_sala")
    assert res2["estado_dispositivos"]["luz_sala"] == "APAGADO"


def test_activar_y_desactivar_alarma():
    _, _, _, res = run_pipeline("DESACTIVAR alarma1")
    assert res["estado_dispositivos"]["alarma1"] == "DESACTIVADA"

    _, _, _, res2 = run_pipeline("ACTIVAR alarma1")
    assert res2["estado_dispositivos"]["alarma1"] == "ACTIVADA"


def test_abrir_y_cerrar_puerta():
    _, _, _, res = run_pipeline("ABRIR puerta_principal")
    assert res["estado_dispositivos"]["puerta_principal"] == "ABIERTA"

    _, _, _, res2 = run_pipeline("CERRAR puerta_principal")
    assert res2["estado_dispositivos"]["puerta_principal"] == "CERRADA"


def test_consultar_y_listar():
    _, _, _, res = run_pipeline("CONSULTAR luz_sala\nLISTAR DISPOSITIVOS")
    assert "Estado de luz_sala: APAGADO." in res["resultados"]
    assert any("Dispositivos:" in r for r in res["resultados"])


def test_error_lexico():
    with pytest.raises(LexicalError):
        run_pipeline("ENCENDER luz_sala@")


def test_error_sintactico():
    with pytest.raises(ParserError):
        run_pipeline("ENCENDER")


def test_error_semantico_dispositivo_inexistente():
    with pytest.raises(SemanticError):
        run_pipeline("ENCENDER dispositivo99")


def test_error_semantico_operacion_incompatible():
    with pytest.raises(SemanticError):
        run_pipeline("ENCENDER alarma1")


def test_notificar_y_correo():
    code = 'NOTIFICAR "Prueba"\nENVIAR CORREO A "casa@ejemplo.com" MENSAJE "Hola"'
    _, _, _, res = run_pipeline(code)
    assert res["notificaciones"] == ["Prueba"]
    assert res["correos"] == [{"destinatario": "casa@ejemplo.com", "mensaje": "Hola"}]


def test_condicional_sensor_temperatura():
    # Por defecto temperatura == 32 (> 30 es verdadero)
    _, _, _, res = run_pipeline("SI temperatura > 30 ENTONCES ENCENDER ventilador1")
    assert res["estado_dispositivos"]["ventilador1"] == "ENCENDIDO"


def test_optimizaciones_conservan_comportamiento():
    code = (
        "ENCENDER luz_sala\n"
        "ENCENDER luz_sala\n"
        "ENCENDER ventilador1\n"
        "APAGAR ventilador1"
    )
    # Ejecución SIN optimizar
    tabla_sin_opt = get_default_symbol_table()
    ast = Parser(tokenize(code)).parse()
    SemanticAnalyzer(tabla_sin_opt).analyze(ast)
    ir_init = IRGenerator().generate(ast)
    res_sin_opt = VirtualMachine(tabla_sin_opt).execute(ir_init)

    # Ejecución CON optimizaciones
    ir_init2, ir_opt, notes, res_con_opt = run_pipeline(code)

    assert len(ir_opt) < len(ir_init2)
    assert len(notes) == 2
    assert res_sin_opt["estado_dispositivos"] == res_con_opt["estado_dispositivos"]