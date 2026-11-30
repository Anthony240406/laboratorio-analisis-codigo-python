import hashlib
import pickle
import subprocess


def evaluar(texto):
    return eval(texto)


def ejecutar(comando):
    return subprocess.run(comando, shell=True)


def deserializar(datos):
    return pickle.loads(datos)


def resumen(texto):
    return hashlib.md5(texto.encode()).hexdigest()
