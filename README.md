# MachineL

API FastAPI que predice demanda semanal y genera alertas de reabastecimiento.

## Arranque con Docker

```sh
docker build -t machinel .
docker run --rm -p 127.0.0.1:8000:8000 machinel
```

Comprueba el arranque en `http://127.0.0.1:8000/salud` y prueba una predicción en `http://127.0.0.1:8000/docs`. El contenedor escucha en el puerto `8000` por defecto y admite la variable `PORT` del entorno de despliegue.

La imagen incluye los archivos `knn_model.joblib` y `scaler.joblib`. Ambos se cargan al arrancar. Si se reemplazan, valida `/predecir` y `/alertas` con datos representativos antes de publicar la imagen. El endpoint `/alertas` admite lotes de hasta 1000 SKU.
