from datetime import date
from typing import Annotated, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .modelo import CATEGORIAS


Rotacion = Literal["alta", "media", "baja"]
Prioridad = Literal["urgente", "alta", "media", "baja", "ninguna"]
MAX_MAGNITUD = 10**12
Cantidad = Annotated[float, Field(ge=0, le=MAX_MAGNITUD)]
CantidadPositiva = Annotated[float, Field(gt=0, le=MAX_MAGNITUD)]


class DatosSKU(BaseModel):
    model_config = ConfigDict(
        allow_inf_nan=False,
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
    ventas_ultimas_4_semanas: list[Cantidad] = Field(
        ..., min_length=4, max_length=4,
        description="Unidades vendidas en las últimas 4 semanas, en orden cronológico "
                    "(la última es la semana actual)",
    )
    promedio_semanal: Cantidad = Field(..., description="Unidades vendidas en promedio por semana")
    cv_demanda: Cantidad = Field(..., description="Coeficiente de variación de la demanda semanal")
    frecuencia_venta: float = Field(..., ge=0, le=100, description="% de semanas con al menos una venta")
    estacionalidad: Cantidad = Field(..., description="Dispersión de las ventas mensuales")
    dias_desde_ultima_venta: int = Field(..., ge=0, le=MAX_MAGNITUD, description="Días desde la última venta")
    precio_unitario: CantidadPositiva = Field(..., description="Precio de venta unitario")
    margen: float = Field(..., ge=0, le=1, description="Margen del producto (entre 0 y 1)")
    lead_time_dias: CantidadPositiva = Field(..., description="Días que tarda el proveedor en reabastecer")
    stock_actual: Cantidad = Field(..., description="Unidades disponibles en inventario")

    @field_validator("categoria")
    @classmethod
    def categoria_valida(cls, v: str) -> str:
        buscada = v.strip().lower()
        for c in CATEGORIAS:
            if c.lower() == buscada:
                return c
        raise ValueError(f"Categoría no reconocida. Opciones: {', '.join(CATEGORIAS)}")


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
