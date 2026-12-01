from typing import List, Tuple
from .ir_generator import IRInstruction


class IROptimizer:
    def optimize(
        self, instructions: List[IRInstruction]
    ) -> Tuple[List[IRInstruction], List[str]]:
        """
        Aplica optimizaciones sobre el IR.
        Devuelve: (instrucciones_optimizadas, lista_de_optimizaciones_aplicadas)
        """
        optimized: List[IRInstruction] = []
        notes: List[str] = []

        for instr in instructions:
            if (
                optimized
                and instr.op == "SET_STATE"
                and optimized[-1].op == "SET_STATE"
                and optimized[-1].args[0] == instr.args[0]
            ):
                prev = optimized[-1]
                device = instr.args[0]

                # Optimización 1: Eliminación de instrucciones redundantes
                if prev.args[1] == instr.args[1]:
                    notes.append(
                        f"[Redundancia eliminada] Se omitió '{instr}' porque ya era idéntica a la anterior."
                    )
                    continue

                # Optimización 2: Eliminación de asignaciones sobrescritas
                else:
                    notes.append(
                        f"[Sobrescritura eliminada] '{prev}' fue reemplazada directamente por '{instr}'."
                    )
                    optimized[-1] = instr
                    continue

            optimized.append(instr)

        return optimized, notes