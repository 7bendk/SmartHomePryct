from dataclasses import dataclass
from typing import List, Any
from .ast_nodes import (
    ASTNode,
    Program,
    DeviceCommand,
    ListDevicesCommand,
    NotifyCommand,
    SendEmailCommand,
    IfCommand,
)

OP_TO_STATE = {
    "ENCENDER": "ENCENDIDO",
    "APAGAR": "APAGADO",
    "ABRIR": "ABIERTA",
    "CERRAR": "CERRADA",
    "ACTIVAR": "ACTIVADA",
    "DESACTIVAR": "DESACTIVADA",
}


@dataclass
class IRInstruction:
    op: str
    args: List[Any]

    def __repr__(self) -> str:
        args_str = " ".join(str(a) for a in self.args)
        return f"{self.op} {args_str}".strip()

    def to_dict(self):
        return {"op": self.op, "args": self.args, "texto": repr(self)}


class IRGenerator:
    def __init__(self):
        self.instructions: List[IRInstruction] = []
        self.label_counter = 0

    def _new_label(self) -> str:
        self.label_counter += 1
        return f"L{self.label_counter}"

    def generate(self, program: Program) -> List[IRInstruction]:
        self.instructions = []
        for stmt in program.statements:
            self._gen_node(stmt)
        self.instructions.append(IRInstruction("HALT", []))
        return self.instructions

    def _gen_node(self, node: ASTNode):
        if isinstance(node, DeviceCommand):
            if node.operation == "CONSULTAR":
                self.instructions.append(IRInstruction("GET_STATE", [node.device]))
            else:
                new_state = OP_TO_STATE[node.operation]
                self.instructions.append(
                    IRInstruction("SET_STATE", [node.device, new_state])
                )
        elif isinstance(node, ListDevicesCommand):
            self.instructions.append(IRInstruction("LIST_DEVICES", []))
        elif isinstance(node, NotifyCommand):
            self.instructions.append(IRInstruction("NOTIFY", [node.message]))
        elif isinstance(node, SendEmailCommand):
            self.instructions.append(
                IRInstruction("SEND_EMAIL", [node.recipient, node.message])
            )
        elif isinstance(node, IfCommand):
            end_label = self._new_label()
            cond = node.condition
            self.instructions.append(
                IRInstruction(
                    "COMPARE", [cond.target, cond.operator, cond.expected_value]
                )
            )
            self.instructions.append(IRInstruction("JUMP_IF_FALSE", [end_label]))
            self._gen_node(node.action)
            self.instructions.append(IRInstruction("LABEL", [end_label]))