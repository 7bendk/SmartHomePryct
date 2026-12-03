from typing import List, Dict, Any
from .ir_generator import IRInstruction


class VirtualMachine:
    def __init__(self, symbol_table: Dict[str, Dict[str, Any]]):
        self.symbol_table = symbol_table

    def execute(self, instructions: List[IRInstruction]) -> Dict[str, Any]:
        outputs: List[str] = []
        notifications: List[str] = []
        emails: List[Dict[str, str]] = []
        written_devices: set[str] = set()

        # Mapear etiquetas para los saltos condicionales
        labels = {
            instr.args[0]: idx
            for idx, instr in enumerate(instructions)
            if instr.op == "LABEL"
        }

        pc = 0
        last_comparison = False

        while pc < len(instructions):
            instr = instructions[pc]

            if instr.op == "SET_STATE":
                device, new_state = instr.args
                self.symbol_table[device]["estado"] = new_state
                written_devices.add(device)
                outputs.append(f"{device} actualizado a {new_state}.")

            elif instr.op == "GET_STATE":
                device = instr.args[0]
                state = self.symbol_table[device]["estado"]
                outputs.append(f"Estado de {device}: {state}.")

            elif instr.op == "LIST_DEVICES":
                resumen = ", ".join(
                    f"{k} ({v['tipo']}: {v['estado']})"
                    for k, v in self.symbol_table.items()
                )
                outputs.append(f"Dispositivos: {resumen}")

            elif instr.op == "NOTIFY":
                msg = instr.args[0]
                notifications.append(msg)
                outputs.append(f"Notificación registrada: '{msg}'")

            elif instr.op == "SEND_EMAIL":
                recipient, msg = instr.args
                emails.append({"destinatario": recipient, "mensaje": msg})
                outputs.append(f"Correo encolado para {recipient}: '{msg}'")

            elif instr.op == "COMPARE":
                target, op, expected = instr.args
                current_val = self.symbol_table[target]["estado"]
                last_comparison = self._eval_comparison(current_val, op, expected)

            elif instr.op == "JUMP_IF_FALSE":
                if not last_comparison:
                    pc = labels[instr.args[0]]
                    continue

            elif instr.op == "LABEL":
                pass

            elif instr.op == "HALT":
                break

            pc += 1

        return {
            "resultados": outputs,
            "notificaciones": notifications,
            "correos": emails,
            "dispositivos_escritos": sorted(written_devices),
            "estado_dispositivos": {
                k: v["estado"] for k, v in self.symbol_table.items()
            },
        }

    def _eval_comparison(self, current: Any, op: str, expected: Any) -> bool:
        if op == "==":
            return current == expected
        elif op == "!=":
            return current != expected
        elif op == ">":
            return current > expected
        elif op == "<":
            return current < expected
        elif op == ">=":
            return current >= expected
        elif op == "<=":
            return current <= expected
        return False
