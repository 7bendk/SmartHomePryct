import json
from app.compiler.lexer import tokenize, LexicalError
from app.compiler.parser import Parser, ParserError

pruebas = [
    "ENCENDER luz_sala\nAPAGAR ventilador1\nCERRAR puerta_principal",
    "SI temperatura > 30 ENTONCES ENCENDER ventilador1",
    'SI puerta_principal == ABIERTA ENTONCES NOTIFICAR "Puerta abierta"',
    'ENVIAR CORREO A "casa@ejemplo.com" MENSAJE "Alarma activada"',
    "CERRAR",             # Error sintáctico
    "ENCENDER luz_sala@", # Error léxico
]

for i, codigo in enumerate(pruebas, 1):
    print(f"=== Prueba {i} ===")
    print(f"Entrada:\n{codigo}\n")
    try:
        tokens = tokenize(codigo)
        print("Tokens:", tokens)
        ast = Parser(tokens).parse()
        print("AST:", json.dumps(ast.to_dict(), indent=2, ensure_ascii=False))
    except (LexicalError, ParserError) as e:
        print("Error detectado:", e)
    print("\n")