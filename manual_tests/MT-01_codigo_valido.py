"""Módulo de ejemplo sin defectos estáticos intencionados."""


def sumar(primero: int, segundo: int) -> int:
    """Devuelve la suma de dos enteros."""
    return primero + segundo


class Calculadora:
    """Agrupa operaciones aritméticas simples."""

    def restar(self, primero: int, segundo: int) -> int:
        """Devuelve la diferencia entre dos enteros."""
        return primero - segundo
