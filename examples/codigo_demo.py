"""Ejemplo de código para probar la interfaz del prototipo."""


def calcular(valores):
    total = 0
    for valor in valores:
        if valor > 0:
            total += valor
        else:
            total -= valor
    return total


def ejecutar_expresion(texto):
    return eval(texto)


print(calcular([1, 2, 3]))
