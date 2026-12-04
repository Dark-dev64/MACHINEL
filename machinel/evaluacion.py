"""Compara el KNN con el promedio móvil de cuatro semanas."""

import argparse
import json
from datetime import date
from math import sqrt
from pathlib import Path
from statistics import mean

from pydantic import BaseModel, ConfigDict

from .esquemas import Cantidad, DatosSKU
from .prediccion import evaluar


class Observacion(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    datos: DatosSKU
    demanda_observada: Cantidad


def metricas(errores: list[float]) -> dict[str, float]:
    return {
        "mae": round(mean(abs(error) for error in errores), 4),
        "rmse": round(sqrt(mean(error**2 for error in errores)), 4),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archivo", type=Path, help="Observaciones de prueba en formato JSONL")
    parser.add_argument(
        "--corte-entrenamiento", type=date.fromisoformat, required=True,
        help="Última semana objetivo usada para ajustar o seleccionar el modelo",
    )
    args = parser.parse_args()

    observaciones = []
    with args.archivo.open(encoding="utf-8") as archivo:
        for numero, linea in enumerate(archivo, start=1):
            if not linea.strip():
                continue
            try:
                observacion = Observacion.model_validate_json(linea)
            except ValueError as error:
                parser.error(f"Línea {numero}: {error}")
            if observacion.datos.semana_inicio <= args.corte_entrenamiento:
                parser.error(f"Línea {numero}: semana de entrada dentro del periodo de ajuste")
            observaciones.append(observacion)

    if not observaciones:
        parser.error("El archivo no contiene observaciones")

    predicciones = evaluar([observacion.datos for observacion in observaciones])
    errores_knn = []
    errores_promedio = []
    for observacion, prediccion in zip(observaciones, predicciones, strict=True):
        real = observacion.demanda_observada
        errores_knn.append(prediccion.demanda_semanal_prevista - real)
        errores_promedio.append(mean(observacion.datos.ventas_ultimas_4_semanas) - real)

    print(json.dumps({
        "corte_entrenamiento": args.corte_entrenamiento.isoformat(),
        "primera_semana_entrada": min(o.datos.semana_inicio for o in observaciones).isoformat(),
        "ultima_semana_entrada": max(o.datos.semana_inicio for o in observaciones).isoformat(),
        "observaciones": len(observaciones),
        "knn": metricas(errores_knn),
        "promedio_4_semanas": metricas(errores_promedio),
    }, indent=2))


if __name__ == "__main__":
    main()
