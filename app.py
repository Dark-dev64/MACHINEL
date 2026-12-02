"""
API de predicción de demanda y alertas de reabastecimiento (KNN) - FastAPI.

Ejecutar (desde la carpeta knn-api, con el entorno virtual activo):
    uvicorn app:app --reload

Documentación interactiva: http://127.0.0.1:8000/docs

Endpoints:
    GET  /salud      Estado del servicio y del modelo cargado.
    POST /predecir   Un SKU: demanda de la semana siguiente, punto de reorden y alerta.
    POST /alertas    Varios SKU: devuelve solo los que requieren reabastecer, priorizados.
"""

from datetime import date
from pathlib import Path
from typing import Literal, Optional

import joblib
import numpy as np
import pandas as pd
from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field, field_validator

# --------------------------------------------------------------------------------------
# 1. Carga del modelo y del preprocesador (archivos exportados desde el notebook)
# --------------------------------------------------------------------------------------
BASE = Path(__file__).resolve().parent
try:
    modelo = joblib.load(BASE / "knn_model.joblib")      # KNeighborsRegressor ya entrenado
    esc = joblib.load(BASE / "scaler.joblib")            # parámetros aprendidos del preprocesamiento
except FileNotFoundError as e:
    raise RuntimeError(
        f"No se encontró {e.filename}. Coloca knn_model.joblib y scaler.joblib junto a app.py."
    ) from e

COLS_CONT = esc["cols_cont"]
COLS_CICL = esc["cols_cicl"]
COLS_ORD = esc["cols_ord"]
COLS_OHE = esc["cols_ohe"]
COLS_LOG = esc["cols_log"]
FEATURE_NAMES = esc["feature_names"]
MEDIANA = pd.Series(esc["imputer_mediana"])
LIM_INF = pd.Series(esc["lim_inf"])
LIM_SUP = pd.Series(esc["lim_sup"])
ESCALADOR = esc["scaler"]
CATEGORIAS = [c.removeprefix("cat_") for c in COLS_OHE]

# --------------------------------------------------------------------------------------
# 2. Reglas de negocio (ajustables)
# --------------------------------------------------------------------------------------
# Factor z del stock de seguridad según rotación (nivel de servicio 95 %, 90 % y 80 %):
# a mayor rotación, mayor protección contra quiebres de stock.
Z_SERVICIO = {"alta": 1.65, "media": 1.28, "baja": 0.84}
ROTACION_ORD = {"baja": 0, "media": 1, "alta": 2}
ORDEN_PRIORIDAD = {"urgente": 0, "alta": 1, "media": 2, "baja": 3, "ninguna": 4}

Rotacion = Literal["alta", "media", "baja"]
Prioridad = Literal["urgente", "alta", "media", "baja", "ninguna"]


# --------------------------------------------------------------------------------------
# 3. Esquemas de entrada y salida (pydantic)
# --------------------------------------------------------------------------------------
class DatosSKU(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "sku": "SKU-0001",
                "categoria": "Tornillería",
                "categoria_rotacion": "alta",
                "semana_inicio": "2025-11-10",
                "ventas_ultimas_4_semanas": [65, 80, 58, 42],
                "promedio_semanal": 71.8,
                "cv_demanda": 0.235,
                "frecuencia_venta": 100.0,
                "estacionalidad": 0.111,
                "dias_desde_ultima_venta": 0,
                "precio_unitario": 5.65,
                "margen": 0.375,
                "lead_time_dias": 4,
                "stock_actual": 160,
            }
        }
    )

    sku: str = Field(..., min_length=1, description="Código del producto")
    categoria: str = Field(..., description="Categoría del producto (una de las 13 del catálogo)")
    categoria_rotacion: Rotacion = Field(..., description="Nivel de rotación del producto")
    semana_inicio: date = Field(..., description="Fecha de inicio de la semana actual (AAAA-MM-DD)")
    ventas_ultimas_4_semanas: list[float] = Field(
        ..., min_length=4, max_length=4,
        description="Unidades vendidas en las últimas 4 semanas, en orden cronológico "
                    "(la última es la semana actual)",
    )
    promedio_semanal: float = Field(..., ge=0, description="Unidades vendidas en promedio por semana")
    cv_demanda: float = Field(..., ge=0, description="Coeficiente de variación de la demanda semanal")
    frecuencia_venta: float = Field(..., ge=0, le=100, description="% de semanas con al menos una venta")
    estacionalidad: float = Field(..., ge=0, description="Dispersión de las ventas mensuales")
    dias_desde_ultima_venta: int = Field(..., ge=0, description="Días desde la última venta")
    precio_unitario: float = Field(..., gt=0, description="Precio de venta unitario")
    margen: float = Field(..., ge=0, le=1, description="Margen del producto (entre 0 y 1)")
    lead_time_dias: float = Field(..., gt=0, description="Días que tarda el proveedor en reabastecer")
    stock_actual: float = Field(..., ge=0, description="Unidades disponibles en inventario")

    @field_validator("categoria")
    @classmethod
    def categoria_valida(cls, v: str) -> str:
        buscada = v.strip().lower()
        for c in CATEGORIAS:
            if c.lower() == buscada:
                return c
        raise ValueError(f"Categoría no reconocida. Opciones: {', '.join(CATEGORIAS)}")

    @field_validator("ventas_ultimas_4_semanas")
    @classmethod
    def ventas_no_negativas(cls, v: list[float]) -> list[float]:
        if any(x < 0 for x in v):
            raise ValueError("Las ventas semanales no pueden ser negativas")
        return v


class LoteSKU(BaseModel):
    items: list[DatosSKU] = Field(..., min_length=1, max_length=1000)


class Alerta(BaseModel):
    hay_alerta: bool
    prioridad: Prioridad
    mensaje: str


class Prediccion(BaseModel):
    sku: str
    categoria: str
    categoria_rotacion: Rotacion
    demanda_semanal_prevista: float = Field(..., description="Unidades previstas para la semana siguiente")
    demanda_durante_lead_time: float = Field(..., description="Unidades esperadas mientras llega el pedido")
    stock_seguridad: float
    punto_reorden: float = Field(..., description="Stock por debajo del cual se debe reabastecer")
    stock_actual: float
    cobertura_dias: Optional[float] = Field(None, description="Días que alcanza el stock actual")
    unidades_bajo_punto_reorden: float = Field(..., description="Faltante respecto al punto de reorden")
    alerta: Alerta


class RespuestaAlertas(BaseModel):
    total_evaluados: int
    total_alertas: int
    alertas: list[Prediccion]


# --------------------------------------------------------------------------------------
# 4. Variables derivadas y preprocesamiento (misma lógica que el notebook)
# --------------------------------------------------------------------------------------
def construir_features(items: list[DatosSKU]) -> pd.DataFrame:
    ventas = np.array([i.ventas_ultimas_4_semanas for i in items], dtype=float)
    mes = np.array([i.semana_inicio.month for i in items], dtype=float)
    semana = np.array([i.semana_inicio.isocalendar()[1] for i in items], dtype=float)

    f = pd.DataFrame({
        "unidades_semana": ventas[:, 3],
        "lag_1": ventas[:, 2],
        "lag_2": ventas[:, 1],
        "lag_3": ventas[:, 0],
        "media_movil_4": ventas.mean(axis=1),
        "desv_movil_4": ventas.std(axis=1, ddof=1),
        "promedio_semanal": [i.promedio_semanal for i in items],
        "cv_demanda": [i.cv_demanda for i in items],
        "frecuencia_venta": [i.frecuencia_venta for i in items],
        "estacionalidad": [i.estacionalidad for i in items],
        "dias_desde_ultima_venta": [i.dias_desde_ultima_venta for i in items],
        "precio_unitario": [i.precio_unitario for i in items],
        "margen": [i.margen for i in items],
        "lead_time_dias": [i.lead_time_dias for i in items],
        "stock_actual": [i.stock_actual for i in items],
    })
    f["delta_1"] = f["unidades_semana"] - f["lag_1"]
    f["tendencia"] = f["unidades_semana"] / (f["promedio_semanal"] + 1)
    f["cobertura_semanas"] = f["stock_actual"] / (f["promedio_semanal"] + 1)
    f["demanda_lead_time"] = f["promedio_semanal"] * f["lead_time_dias"] / 7
    f["brecha_reposicion"] = f["stock_actual"] - f["demanda_lead_time"]
    f["margen_unitario"] = f["precio_unitario"] * f["margen"]

    f["mes_sin"] = np.sin(2 * np.pi * mes / 12)
    f["mes_cos"] = np.cos(2 * np.pi * mes / 12)
    f["semana_sin"] = np.sin(2 * np.pi * semana / 52)
    f["semana_cos"] = np.cos(2 * np.pi * semana / 52)

    f["rotacion_ord"] = [ROTACION_ORD[i.categoria_rotacion] for i in items]
    for col in COLS_OHE:
        f[col] = [int(i.categoria == col.removeprefix("cat_")) for i in items]
    return f


def transformar(f: pd.DataFrame) -> pd.DataFrame:
    """Imputación, recorte de atípicos, log con signo y escalado (aprendidos con Train + Val)."""
    X = f[COLS_CONT].astype(float).fillna(MEDIANA)
    X = X.clip(lower=LIM_INF, upper=LIM_SUP, axis=1)
    X[COLS_LOG] = np.sign(X[COLS_LOG]) * np.log1p(X[COLS_LOG].abs())
    Xs = pd.DataFrame(ESCALADOR.transform(X), columns=COLS_CONT, index=f.index)
    resto = f[COLS_CICL + COLS_ORD + COLS_OHE].astype(float).copy()
    resto[COLS_ORD] = resto[COLS_ORD] / 2.0
    return pd.concat([Xs, resto], axis=1)[FEATURE_NAMES]


# --------------------------------------------------------------------------------------
# 5. Punto de reorden y alertas
# --------------------------------------------------------------------------------------
def construir_alerta(rotacion: str, stock: float, punto_reorden: float, demanda_lt: float) -> Alerta:
    if stock > punto_reorden:
        return Alerta(hay_alerta=False, prioridad="ninguna",
                      mensaje=f"Stock suficiente: {stock:.0f} unidades, por encima del punto de reorden "
                              f"({punto_reorden:.1f}).")
    if stock < demanda_lt:
        return Alerta(hay_alerta=True, prioridad="urgente",
                      mensaje=f"Reabastecer de inmediato: el stock ({stock:.0f}) no cubre la demanda esperada "
                              f"durante el lead time ({demanda_lt:.1f}); hay riesgo de quiebre antes de que "
                              f"llegue el pedido.")
    return Alerta(hay_alerta=True, prioridad=rotacion,
                  mensaje=f"Reabastecer: el stock ({stock:.0f}) está por debajo del punto de reorden "
                          f"({punto_reorden:.1f}). Prioridad {rotacion} según la rotación del producto.")


def evaluar(items: list[DatosSKU]) -> list[Prediccion]:
    f = construir_features(items)
    pred = np.clip(modelo.predict(transformar(f)), 0, None)

    salida = []
    for item, demanda, desv in zip(items, pred, f["desv_movil_4"]):
        demanda_dia = demanda / 7
        demanda_lt = demanda_dia * item.lead_time_dias
        seguridad = Z_SERVICIO[item.categoria_rotacion] * desv * np.sqrt(item.lead_time_dias / 7)
        punto_reorden = demanda_lt + seguridad
        salida.append(Prediccion(
            sku=item.sku,
            categoria=item.categoria,
            categoria_rotacion=item.categoria_rotacion,
            demanda_semanal_prevista=round(float(demanda), 1),
            demanda_durante_lead_time=round(float(demanda_lt), 1),
            stock_seguridad=round(float(seguridad), 1),
            punto_reorden=round(float(punto_reorden), 1),
            stock_actual=item.stock_actual,
            cobertura_dias=round(item.stock_actual / demanda_dia, 1) if demanda_dia > 0 else None,
            unidades_bajo_punto_reorden=round(max(0.0, float(punto_reorden) - item.stock_actual), 1),
            alerta=construir_alerta(item.categoria_rotacion, item.stock_actual,
                                    float(punto_reorden), float(demanda_lt)),
        ))
    return salida


# --------------------------------------------------------------------------------------
# 6. Aplicación FastAPI
# --------------------------------------------------------------------------------------
app = FastAPI(
    title="API de Reabastecimiento por Categoría - Ferretería",
    description="Predice la demanda semanal de cada SKU con un modelo KNN, calcula el punto de reorden "
                "y genera alertas de reabastecimiento priorizadas según la rotación y el lead time.",
    version="1.0.0",
)


@app.get("/", include_in_schema=False)
def interfaz():
    return FileResponse(BASE / "inventario.html", media_type="text/html")


@app.get("/salud", tags=["Estado"])
def salud():
    return {
        "estado": "ok",
        "modelo": type(modelo).__name__,
        "k": modelo.n_neighbors,
        "ponderacion": modelo.weights,
        "n_variables": len(FEATURE_NAMES),
        "categorias": CATEGORIAS,
    }


@app.post("/predecir", response_model=Prediccion, tags=["Predicción"])
def predecir(datos: DatosSKU):
    return evaluar([datos])[0]


@app.post("/alertas", response_model=RespuestaAlertas, tags=["Predicción"])
def alertas(lote: LoteSKU):
    todas = evaluar(lote.items)
    con_alerta = [p for p in todas if p.alerta.hay_alerta]
    con_alerta.sort(key=lambda p: (ORDEN_PRIORIDAD[p.alerta.prioridad],
                                   p.cobertura_dias if p.cobertura_dias is not None else float("inf")))
    return RespuestaAlertas(total_evaluados=len(todas), total_alertas=len(con_alerta), alertas=con_alerta)
