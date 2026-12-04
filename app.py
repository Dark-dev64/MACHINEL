from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from machinel.esquemas import DatosSKU, LoteSKU, Prediccion, RespuestaAlertas
from machinel.modelo import CATEGORIAS, FEATURE_NAMES, modelo
from machinel.prediccion import ORDEN_PRIORIDAD, evaluar

WEB = Path(__file__).resolve().parent / "web"

app = FastAPI(
    title="API de Reabastecimiento por Categoría - Ferretería",
    description="Predice la demanda semanal de cada SKU con un modelo KNN, calcula el punto de reorden "
                "y genera alertas de reabastecimiento priorizadas según la rotación y el lead time.",
    version="1.0.0",
)
app.mount("/static", StaticFiles(directory=WEB / "static"), name="static")


@app.exception_handler(RequestValidationError)
async def error_validacion(_request: Request, exc: RequestValidationError) -> JSONResponse:
    # El valor rechazado puede contener números que JSON no puede representar.
    detalle = [
        {"type": error["type"], "loc": error["loc"], "msg": error["msg"]}
        for error in exc.errors()
    ]
    return JSONResponse(status_code=422, content={"detail": detalle})


@app.get("/", include_in_schema=False)
def inicio():
    return FileResponse(WEB / "inicio.html", media_type="text/html")


@app.get("/inventario", include_in_schema=False)
def interfaz():
    return FileResponse(WEB / "inventario.html", media_type="text/html")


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
