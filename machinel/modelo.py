from pathlib import Path

import joblib
import pandas as pd

BASE = Path(__file__).resolve().parents[1] / "models"
try:
    modelo = joblib.load(BASE / "knn_model.joblib")      # KNeighborsRegressor ya entrenado
    esc = joblib.load(BASE / "scaler.joblib")            # parámetros aprendidos del preprocesamiento
except FileNotFoundError as e:
    raise RuntimeError(
        f"No se encontró {e.filename}. Coloca knn_model.joblib y scaler.joblib en la carpeta models."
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
