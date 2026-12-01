import re
from dataclasses import dataclass
from typing import List


class LexicalError(Exception):
    pass


@dataclass
class Token:
    type: str
    value: str
    line: int
    column: int

    def __repr__(self) -> str:
        return f"<{self.type}, {self.value}>"


KEYWORDS = {
    "ENCENDER": "CMD_ENCENDER",
    "APAGAR": "CMD_APAGAR",
    "ABRIR": "CMD_ABRIR",
    "CERRAR": "CMD_CERRAR",
    "ACTIVAR": "CMD_ACTIVAR",
    "DESACTIVAR": "CMD_DESACTIVAR",
    "CONSULTAR": "CMD_CONSULTAR",
    "LISTAR": "CMD_LISTAR",
    "DISPOSITIVOS": "KW_DISPOSITIVOS",
    "NOTIFICAR": "CMD_NOTIFICAR",
    "ENVIAR": "CMD_ENVIAR",
    "CORREO": "KW_CORREO",
    "A": "KW_A",
    "MENSAJE": "KW_MENSAJE",
    "SI": "KW_SI",
    "ENTONCES": "KW_ENTONCES",
    "ENCENDIDO": "ESTADO",
    "APAGADO": "ESTADO",
    "ABIERTA": "ESTADO",
    "CERRADA": "ESTADO",
    "ACTIVADA": "ESTADO",
    "DESACTIVADA": "ESTADO",
}

TOKEN_SPEC = [
    ("CADENA", r'"[^"\n]*"'),
    ("OP_RELACIONAL", r"==|!=|>=|<=|>|<"),
    ("NUMERO", r"\d+"),
    ("IDENTIFICADOR", r"[a-zA-Z][a-zA-Z0-9_]*"),
    ("SALTO_LINEA", r"\n"),
    ("ESPACIO", r"[ \t\r]+"),
    ("DESCONOCIDO", r"."),
]

MASTER_REGEX = re.compile(
    "|".join(f"(?P<{name}>{pattern})" for name, pattern in TOKEN_SPEC)
)


def tokenize(code: str) -> List[Token]:
    tokens: List[Token] = []
    line = 1
    line_start = 0

    for match in MASTER_REGEX.finditer(code):
        kind = match.lastgroup
        value = match.group(kind)
        column = match.start() - line_start + 1

        if kind == "ESPACIO":
            continue
        elif kind == "SALTO_LINEA":
            tokens.append(Token("SALTO_LINEA", "\\n", line, column))
            line += 1
            line_start = match.end()
        elif kind == "IDENTIFICADOR":
            token_type = KEYWORDS.get(value, "IDENTIFICADOR")
            tokens.append(Token(token_type, value, line, column))
        elif kind == "CADENA":
            tokens.append(Token("CADENA", value[1:-1], line, column))
        elif kind in ("OP_RELACIONAL", "NUMERO"):
            tokens.append(Token(kind, value, line, column))
        elif kind == "DESCONOCIDO":
            raise LexicalError(
                f"Error léxico en línea {line}, columna {column}: "
                f"Carácter '{value}' no reconocido."
            )

    tokens.append(Token("EOF", "EOF", line, 1))
    return tokens