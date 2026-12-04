# MachineL

API FastAPI que predice demanda semanal y genera alertas de reabastecimiento.

## Estructura

```text
app.py        Rutas y punto de entrada de FastAPI
machinel/    Validación, carga del modelo y lógica de predicción
models/      Modelo KNN y preprocesador entrenados
web/         Portada y área de trabajo de inventario
web/static/  Estilos compartidos, estilos de página, JavaScript y logo
```

## Arranque local

Desde la raíz del proyecto, con Python 3.12 disponible:

```sh
python -m pip install -r requirements.txt
python -m uvicorn app:app --reload
```

Abre la portada en http://127.0.0.1:8000/ y el área de trabajo en http://127.0.0.1:8000/inventario. Al evaluar un lote, puedes filtrar por prioridad y descargar las alertas visibles como CSV. La documentación de la API está en http://127.0.0.1:8000/docs.

## Arranque con Docker

```sh
docker build -t machinel .
docker run --rm -p 127.0.0.1:8000:8000 machinel
```

Comprueba el arranque en `http://127.0.0.1:8000/salud` y prueba una predicción en `http://127.0.0.1:8000/docs`. El contenedor escucha en el puerto `8000` por defecto y admite la variable `PORT` del entorno de despliegue.

La imagen incluye los archivos `knn_model.joblib` y `scaler.joblib`. Ambos se cargan al arrancar. Si se reemplazan, valida `/predecir` y `/alertas` con datos representativos antes de publicar la imagen. El endpoint `/alertas` admite lotes de hasta 1000 SKU.

## Pruebas de regresión

```sh
python -m unittest discover -s tests -v
```

Las pruebas arrancan la API localmente y verifican una predicción, la selección y el orden de alertas y el rechazo de entradas numéricas inválidas.

## Evaluación del modelo

La evaluación requiere ventas históricas observadas y la última semana objetivo utilizada para entrenar, validar o seleccionar el modelo. El repositorio contiene los artefactos entrenados. El conjunto de prueba y el corte original todavía deben obtenerse de la fuente de entrenamiento.

Prepara un archivo JSONL con un objeto por SKU y semana de entrada. Cada objeto debe contener `datos` (los mismos campos de `POST /predecir`) y `demanda_observada` (unidades reales de la semana siguiente). Utiliza una sola fila por SKU y semana. Construye los predictores con información disponible hasta la semana de entrada, incluidas las cuatro ventas semanales en orden cronológico.

```sh
python -m machinel.evaluacion prueba.jsonl --corte-entrenamiento AAAA-MM-DD
```

El comando exige que la semana de entrada sea posterior al corte. Reporta MAE y RMSE en unidades para el pronóstico de la API y para el promedio de las cuatro semanas, sobre las mismas observaciones. Los valores más bajos indican menor error.
