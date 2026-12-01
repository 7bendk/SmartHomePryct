import re
from typing import Dict, Any, List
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


class SemanticError(Exception):
    pass


EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def get_default_symbol_table() -> Dict[str, Dict[str, Any]]:
    """Tabla de símbolos inicial con los dispositivos y sensores de SmartHome."""
    return {
        "luz_sala": {
            "tipo": "LUZ",
            "estado": "APAGADO",
            "operaciones": ["ENCENDER", "APAGAR", "CONSULTAR"],
            "estados_validos": ["ENCENDIDO", "APAGADO"],
        },
        "ventilador1": {
            "tipo": "VENTILADOR",
            "estado": "APAGADO",
            "operaciones": ["ENCENDER", "APAGAR", "CONSULTAR"],
            "estados_validos": ["ENCENDIDO", "APAGADO"],
        },
        "puerta_principal": {
            "tipo": "PUERTA",
            "estado": "CERRADA",
            "operaciones": ["ABRIR", "CERRAR", "CONSULTAR"],
            "estados_validos": ["ABIERTA", "CERRADA"],
        },
        "alarma1": {
            "tipo": "ALARMA",
            "estado": "ACTIVADA",
            "operaciones": ["ACTIVAR", "DESACTIVAR", "CONSULTAR"],
            "estados_validos": ["ACTIVADA", "DESACTIVADA"],
        },
        "temperatura": {
            "tipo": "SENSOR",
            "estado": 32,  # Valor numérico simulado (°C)
            "operaciones": ["CONSULTAR"],
            "estados_validos": [],
        },
    }


class SemanticAnalyzer:
    def __init__(self, symbol_table: Dict[str, Dict[str, Any]]):
        self.symbol_table = symbol_table

    def analyze(self, program: Program) -> List[Dict[str, Any]]:
        """Valida todas las instrucciones y devuelve acciones semánticas estructuradas."""
        semantic_actions = []
        for stmt in program.statements:
            action = self.check_node(stmt)
            semantic_actions.append(action)
        return semantic_actions

    def check_node(self, node: ASTNode) -> Dict[str, Any]:
        if isinstance(node, DeviceCommand):
            return self._check_device_command(node)
        elif isinstance(node, ListDevicesCommand):
            return {"tipo": "LISTAR_DISPOSITIVOS"}
        elif isinstance(node, NotifyCommand):
            return {"tipo": "NOTIFICAR", "mensaje": node.message}
        elif isinstance(node, SendEmailCommand):
            return self._check_email_command(node)
        elif isinstance(node, IfCommand):
            return self._check_if_command(node)
        else:
            raise SemanticError(f"Error semántico: nodo no soportado '{type(node).__name__}'.")

    def _check_device_command(self, node: DeviceCommand) -> Dict[str, Any]:
        if node.device not in self.symbol_table:
            raise SemanticError(
                f"Error semántico: el dispositivo o sensor '{node.device}' no existe."
            )

        info = self.symbol_table[node.device]
        if node.operation not in info["operaciones"]:
            raise SemanticError(
                f"Error semántico: '{node.device}' ({info['tipo']}) no admite la operación "
                f"'{node.operation}'. Permitidas: {', '.join(info['operaciones'])}."
            )

        return {
            "tipo": "CONTROL_DISPOSITIVO",
            "operacion": node.operation,
            "dispositivo": node.device,
        }

    def _check_email_command(self, node: SendEmailCommand) -> Dict[str, Any]:
        if not EMAIL_REGEX.match(node.recipient):
            raise SemanticError(
                f"Error semántico: estructura de correo inválida '{node.recipient}'."
            )
        return {
            "tipo": "ENVIAR_CORREO",
            "destinatario": node.recipient,
            "mensaje": node.message,
        }

    def _check_if_command(self, node: IfCommand) -> Dict[str, Any]:
        cond: Condition = node.condition

        if cond.target not in self.symbol_table:
            raise SemanticError(
                f"Error semántico: el objetivo '{cond.target}' en la condición no existe."
            )

        info = self.symbol_table[cond.target]

        # Validación de tipos en la condición
        if info["tipo"] == "SENSOR":
            if cond.value_type != "NUMERO":
                raise SemanticError(
                    f"Error semántico: el sensor '{cond.target}' solo puede compararse con números."
                )
        else:
            if cond.value_type != "ESTADO":
                raise SemanticError(
                    f"Error semántico: el dispositivo '{cond.target}' solo puede compararse con estados."
                )
            if cond.operator not in ("==", "!="):
                raise SemanticError(
                    f"Error semántico: el operador '{cond.operator}' no es válido para comparar estados."
                )
            if cond.expected_value not in info["estados_validos"]:
                raise SemanticError(
                    f"Error semántico: '{cond.expected_value}' no es un estado válido para "
                    f"'{cond.target}' ({info['tipo']})."
                )

        # Validar la acción interna del ENTONCES
        action_info = self.check_node(node.action)
        return {
            "tipo": "CONDICIONAL",
            "condicion": cond.to_dict(),
            "accion": action_info,
        }