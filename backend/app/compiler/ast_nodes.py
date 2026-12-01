from dataclasses import dataclass, field
from typing import List, Union, Dict, Any


@dataclass
class ASTNode:
    def to_dict(self) -> Dict[str, Any]:
        raise NotImplementedError


@dataclass
class DeviceCommand(ASTNode):
    operation: str  # ENCENDER, APAGAR, ABRIR, CERRAR, ACTIVAR, DESACTIVAR, CONSULTAR
    device: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "nodo": "DeviceCommand",
            "operacion": self.operation,
            "dispositivo": self.device,
        }


@dataclass
class ListDevicesCommand(ASTNode):
    def to_dict(self) -> Dict[str, Any]:
        return {"nodo": "ListDevicesCommand"}


@dataclass
class NotifyCommand(ASTNode):
    message: str

    def to_dict(self) -> Dict[str, Any]:
        return {"nodo": "NotifyCommand", "mensaje": self.message}


@dataclass
class SendEmailCommand(ASTNode):
    recipient: str
    message: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "nodo": "SendEmailCommand",
            "destinatario": self.recipient,
            "mensaje": self.message,
        }


@dataclass
class Condition(ASTNode):
    target: str             # Ej. "temperatura" o "luz_sala"
    operator: str           # Ej. ">", "=="
    expected_value: Union[str, int]  # Ej. 30 o "ENCENDIDO"
    value_type: str         # "NUMERO" o "ESTADO"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "nodo": "Condition",
            "objetivo": self.target,
            "operador": self.operator,
            "valor_esperado": self.expected_value,
            "tipo_valor": self.value_type,
        }


@dataclass
class IfCommand(ASTNode):
    condition: Condition
    action: ASTNode

    def to_dict(self) -> Dict[str, Any]:
        return {
            "nodo": "IfCommand",
            "condicion": self.condition.to_dict(),
            "accion": self.action.to_dict(),
        }


@dataclass
class Program(ASTNode):
    statements: List[ASTNode] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "nodo": "Program",
            "instrucciones": [stmt.to_dict() for stmt in self.statements],
        }