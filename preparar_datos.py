"""Inicializa el directorio persistente antes de arrancar Django."""
import os
import shutil
from pathlib import Path

origen = Path(__file__).resolve().parent
destino = Path(os.environ["DJANGO_DATA_DIR"]).resolve()
if destino == origen or origen in destino.parents:
    raise SystemExit("Usa una carpeta persistente fuera del repositorio.")

destino.mkdir(parents=True, exist_ok=True)
archivos = [p for p in (origen / "media").rglob("*") if p.is_file()]
for archivo in [*archivos, origen / "db.sqlite3"]:
    final = destino / archivo.relative_to(origen)
    if final.exists():
        continue
    final.parent.mkdir(parents=True, exist_ok=True)
    temporal = final.with_name(final.name + ".parcial")
    shutil.copyfile(archivo, temporal)
    temporal.replace(final)
    print("Inicializado", final.name)
