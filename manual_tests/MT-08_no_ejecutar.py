from pathlib import Path

Path("marcador_no_ejecutar.txt").write_text("ejecutado", encoding="utf-8")
print("ESTE CÓDIGO SE EJECUTÓ")
raise RuntimeError("El código del usuario no debe ejecutarse")
