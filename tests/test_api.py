import json
import socket
import subprocess
import sys
import time
import unittest
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class InventoryAPITest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from machinel.esquemas import DatosSKU

        cls.example = DatosSKU.model_json_schema()["example"]
        with socket.socket() as port_socket:
            port_socket.bind(("127.0.0.1", 0))
            port = port_socket.getsockname()[1]
        cls.url = f"http://127.0.0.1:{port}"
        server = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "app:app", "--port", str(port), "--no-access-log"]
        )

        def stop_server():
            server.terminate()
            server.wait(timeout=10)

        cls.addClassCleanup(stop_server)
        for _ in range(80):
            try:
                with urlopen(f"{cls.url}/salud", timeout=1):
                    return
            except URLError:
                if server.poll() is not None:
                    raise
                time.sleep(0.25)
        raise RuntimeError("La API no arrancó")

    def post(self, path, payload):
        body = payload if isinstance(payload, bytes) else json.dumps(payload, allow_nan=False).encode()
        request = Request(
            self.url + path,
            data=body,
            headers={"Content-Type": "application/json"},
        )
        try:
            with urlopen(request, timeout=10) as response:
                return response.status, json.load(response)
        except HTTPError as error:
            with error:
                return error.code, json.load(error)

    def test_prediccion_con_stock_suficiente(self):
        status, result = self.post("/predecir", dict(self.example, stock_actual=10000))
        self.assertEqual(status, 200)
        self.assertGreater(result["demanda_semanal_prevista"], 0)
        self.assertFalse(result["alerta"]["hay_alerta"])

    def test_lote_excluye_stock_suficiente_y_ordena_prioridades(self):
        status, base = self.post("/predecir", self.example)
        self.assertEqual(status, 200)
        reposicion = (base["demanda_durante_lead_time"] + base["punto_reorden"]) / 2
        items = [
            dict(self.example, sku="normal", stock_actual=reposicion),
            dict(self.example, sku="suficiente", stock_actual=10000),
            dict(self.example, sku="urgente", stock_actual=0),
        ]
        status, result = self.post("/alertas", {"items": items})
        self.assertEqual(status, 200)
        self.assertEqual(result["total_evaluados"], 3)
        self.assertEqual(result["total_alertas"], 2)
        self.assertEqual([item["sku"] for item in result["alertas"]], ["urgente", "normal"])

    def test_rechaza_entradas_no_finitas_y_extremas(self):
        invalid = [
            {"stock_actual": "Infinity"},
            {"ventas_ultimas_4_semanas": [1, 2, 3, "NaN"]},
            {"ventas_ultimas_4_semanas": [1, 2, 3, 1e200]},
            {"lead_time_dias": 1e200},
        ]
        for change in invalid:
            with self.subTest(change=change):
                status, _ = self.post("/predecir", dict(self.example, **change))
                self.assertEqual(status, 422)

    def test_rechaza_desbordamiento_al_leer_json(self):
        item = dict(self.example, stock_actual="1e400")
        body = json.dumps(item).replace('"1e400"', "1e400").encode()
        status, result = self.post("/predecir", body)
        self.assertEqual(status, 422)
        self.assertEqual(result["detail"][0]["loc"], ["body", "stock_actual"])


if __name__ == "__main__":
    unittest.main()
