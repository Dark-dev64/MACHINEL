import numpy as np
import pandas as pd

from .esquemas import Alerta, DatosSKU, Prediccion, Rotacion
from .modelo import (
    COLS_CICL,
    COLS_CONT,
    COLS_LOG,
    COLS_OHE,
    COLS_ORD,
    ESCALADOR,
    FEATURE_NAMES,
    LIM_INF,
    LIM_SUP,
    MEDIANA,
    modelo,
)


# Factor z del stock de seguridad según rotación (nivel de servicio 95 %, 90 % y 80 %):
# a mayor rotación, mayor protección contra quiebres de stock.
Z_SERVICIO = {"alta": 1.65, "media": 1.28, "baja": 0.84}
ROTACION_ORD = {"baja": 0, "media": 1, "alta": 2}
ORDEN_PRIORIDAD = {"urgente": 0, "alta": 1, "media": 2, "baja": 3, "ninguna": 4}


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


def construir_alerta(rotacion: Rotacion, stock: float, punto_reorden: float, demanda_lt: float) -> Alerta:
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
