from typing import List
from .lexer import Token
from .ast_nodes import (
    ASTNode,
    Program,
    DeviceCommand,
    ListDevicesCommand,
    NotifyCommand,
    SendEmailCommand,
    Condition,
    IfCommand,
)


class ParserError(Exception):
    pass


DEVICE_CMDS = {
    "CMD_ENCENDER": "ENCENDER",
    "CMD_APAGAR": "APAGAR",
    "CMD_ABRIR": "ABRIR",
    "CMD_CERRAR": "CERRAR",
    "CMD_ACTIVAR": "ACTIVAR",
    "CMD_DESACTIVAR": "DESACTIVAR",
    "CMD_CONSULTAR": "CONSULTAR",
}


class Parser:
    def __init__(self, tokens: List[Token]):
        self.tokens = tokens
        self.pos = 0

    def current(self) -> Token:
        return self.tokens[self.pos]

    def advance(self) -> Token:
        token = self.tokens[self.pos]
        if self.pos < len(self.tokens) - 1:
            self.pos += 1
        return token

    def expect(self, token_type: str, error_msg: str) -> Token:
        tok = self.current()
        if tok.type == token_type:
            return self.advance()
        raise ParserError(
            f"Error sintáctico en línea {tok.line}: {error_msg} "
            f"(se encontró '{tok.value}')."
        )

    def skip_newlines(self):
        while self.current().type == "SALTO_LINEA":
            self.advance()

    def parse(self) -> Program:
        statements: List[ASTNode] = []
        self.skip_newlines()

        while self.current().type != "EOF":
            stmt = self.parse_instruction()
            statements.append(stmt)

            if self.current().type == "SALTO_LINEA":
                self.skip_newlines()
            elif self.current().type != "EOF":
                tok = self.current()
                raise ParserError(
                    f"Error sintáctico en línea {tok.line}: "
                    f"Token inesperado '{tok.value}' al final de la instrucción."
                )

        return Program(statements=statements)

    def parse_instruction(self) -> ASTNode:
        tok = self.current()

        if tok.type == "KW_SI":
            return self.parse_if()
        elif tok.type == "CMD_LISTAR":
            return self.parse_list()
        else:
            return self.parse_simple_instruction()

    def parse_simple_instruction(self) -> ASTNode:
        tok = self.current()

        if tok.type in DEVICE_CMDS:
            return self.parse_device_command(DEVICE_CMDS[tok.type])
        elif tok.type == "CMD_NOTIFICAR":
            return self.parse_notify()
        elif tok.type == "CMD_ENVIAR":
            return self.parse_send_email()
        else:
            raise ParserError(
                f"Error sintáctico en línea {tok.line}: "
                f"Instrucción no válida o desconocida '{tok.value}'."
            )

    def parse_device_command(self, operation: str) -> DeviceCommand:
        self.advance()
        device_tok = self.expect(
            "IDENTIFICADOR", "Se esperaba un identificador de dispositivo"
        )
        return DeviceCommand(operation=operation, device=device_tok.value)

    def parse_list(self) -> ListDevicesCommand:
        self.advance()
        self.expect("KW_DISPOSITIVOS", "Se esperaba la palabra 'DISPOSITIVOS'")
        return ListDevicesCommand()

    def parse_notify(self) -> NotifyCommand:
        self.advance()
        msg_tok = self.expect(
            "CADENA", "Se esperaba un mensaje entre comillas dobles"
        )
        return NotifyCommand(message=msg_tok.value)

    def parse_send_email(self) -> SendEmailCommand:
        self.advance()
        self.expect("KW_CORREO", "Se esperaba la palabra 'CORREO'")
        self.expect("KW_A", "Se esperaba la palabra 'A'")
        recipient_tok = self.expect(
            "CADENA", "Se esperaba el correo destinatario entre comillas"
        )
        self.expect("KW_MENSAJE", "Se esperaba la palabra 'MENSAJE'")
        msg_tok = self.expect(
            "CADENA", "Se esperaba el cuerpo del mensaje entre comillas"
        )
        return SendEmailCommand(
            recipient=recipient_tok.value, message=msg_tok.value
        )

    def parse_if(self) -> IfCommand:
        self.advance()  # Consume SI
        target_tok = self.expect(
            "IDENTIFICADOR", "Se esperaba un dispositivo o sensor en la condición"
        )
        op_tok = self.expect(
            "OP_RELACIONAL", "Se esperaba un operador relacional (==, !=, >, <, >=, <=)"
        )

        val_tok = self.current()
        if val_tok.type == "NUMERO":
            self.advance()
            expected_val = int(val_tok.value)
            val_type = "NUMERO"
        elif val_tok.type == "ESTADO":
            self.advance()
            expected_val = val_tok.value
            val_type = "ESTADO"
        else:
            raise ParserError(
                f"Error sintáctico en línea {val_tok.line}: "
                f"Se esperaba un estado o un número (se encontró '{val_tok.value}')."
            )

        self.expect("KW_ENTONCES", "Se esperaba la palabra 'ENTONCES'")
        action = self.parse_simple_instruction()

        condition = Condition(
            target=target_tok.value,
            operator=op_tok.value,
            expected_value=expected_val,
            value_type=val_type,
        )
        return IfCommand(condition=condition, action=action)