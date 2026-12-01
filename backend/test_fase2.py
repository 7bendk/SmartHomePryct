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

pruebas = [
    # 1. Prueba de optimizaciones (redundancia y sobrescritura) + condicional
    (
        "ENCENDER luz_sala\n"
        "ENCENDER luz_sala\n"
        "ENCENDER ventilador1\n"
        "APAGAR ventilador1\n"
        "SI temperatura > 30 ENTONCES ENCENDER ventilador1\n"
        "CONSULTAR ventilador1"
    ),
    # 2. Error semántico: dispositivo inexistente
    "ENCENDER dispositivo99",
    # 3. Error semántico: operación incompatible
    "ENCENDER alarma1",
    # 4. Correo válido y notificación
    'NOTIFICAR "Prueba exitosa"\nENVIAR CORREO A "casa@ejemplo.com" MENSAJE "Hola"',
]

for i, codigo in enumerate(pruebas, 1):
    print(f"================ PRUEBA {i} ================")
    print(f"Entrada:\n{codigo}\n")
    tabla = get_default_symbol_table()
    try:
        tokens = tokenize(codigo)
        ast = Parser(tokens).parse()
        SemanticAnalyzer(tabla).analyze(ast)

        ir_inicial = IRGenerator().generate(ast)
        print("IR Inicial:", ir_inicial)

        ir_opt, notas = IROptimizer().optimize(ir_inicial)
        print("IR Optimizado:", ir_opt)
        if notas:
            print("Optimizaciones:", notas)

        resultado = VirtualMachine(tabla).execute(ir_opt)
        print("Ejecución:", resultado["resultados"])
    except (LexicalError, ParserError, SemanticError) as e:
        print("Error detectado:", e)
    print()