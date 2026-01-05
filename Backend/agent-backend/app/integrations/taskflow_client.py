import httpx
import logging
import os
from typing import Optional, Dict, Any, List

logger = logging.getLogger(__name__)

# TaskFlow Main API URL (Default to local backend port)
TASKFLOW_API_URL = os.getenv("TASKFLOW_API_URL", "http://localhost:8080/api")

class TaskFlowClient:
    def __init__(self, base_url: str = TASKFLOW_API_URL):
        self.base_url = base_url
        self.timeout = 30.0
        
        # Authentication
        self.admin_email = os.getenv("TASKFLOW_ADMIN_EMAIL", "")
        self.admin_pass = os.getenv("TASKFLOW_ADMIN_PASS", "")
        self.token = None

    async def _login(self):
        """Authenticates and retrieves a JWT token."""
        if not self.admin_email or not self.admin_pass:
            logger.warning("No TaskFlow credentials provided.")
            return

        try:
            # trust_env=False prevents reading proxy settings from env which might cause issues
            async with httpx.AsyncClient(timeout=self.timeout, trust_env=False) as client:
                response = await client.post(
                    f"{self.base_url}/auth/login",
                    json={"email": self.admin_email, "password": self.admin_pass}
                )
                if response.status_code == 200:
                    data = response.json()
                    self.token = data.get("token")
                else:
                    logger.error(f"Login failed: {response.text}")
        except Exception as e:
            logger.error(f"Login error: {e}")

    async def _handle_request(self, method, url, **kwargs) -> Dict[str, Any]:
        """
        Centralized request handler with robust error catching and auto-reauth.
        """
        if not self.token:
            await self._login()

        headers = kwargs.pop("headers", {})
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        kwargs["headers"] = headers

        async with httpx.AsyncClient(timeout=self.timeout, trust_env=False) as client:
            try:
                # First attempt
                if method == "GET": response = await client.get(url, **kwargs)
                elif method == "POST": response = await client.post(url, **kwargs)
                elif method == "PUT": response = await client.put(url, **kwargs)
                else: return {"error": f"Method {method} not supported"}

                # Handle 401 (Expired Token) -> Retry once
                if response.status_code == 401:
                    await self._login()
                    if self.token:
                        headers["Authorization"] = f"Bearer {self.token}"
                        kwargs["headers"] = headers
                        if method == "GET": response = await client.get(url, **kwargs)
                        elif method == "POST": response = await client.post(url, **kwargs)
                        elif method == "PUT": response = await client.put(url, **kwargs)

                if response.status_code == 200:
                    try:
                        return response.json()
                    except ValueError:
                        return {"status": "success", "text": response.text}
                elif response.status_code == 404:
                    return {"error": "Recurso no encontrado (404). Verifica que los datos sean correctos."}
                elif response.status_code == 401:
                    return {"error": "No autorizado (401). Credenciales inválidas."}
                elif response.status_code >= 500:
                    return {"error": f"Error del Servidor TaskFlow ({response.status_code}): {response.text}"}
                else:
                    return {"error": f"Error inesperado ({response.status_code}): {response.text}"}

            except httpx.ConnectError:
                return {"error": "CRÍTICO: No se puede conectar con el backend 'TaskFlow'. ¿Está encendido el servidor?"}
            except httpx.ReadTimeout:
                return {"error": "Timeout: El servidor 'TaskFlow' tardó demasiado en responder."}
            except Exception as e:
                logger.error(f"TaskFlow Client Error: {e}")
                return {"error": f"Error de conexión interno: {str(e)}"}

    async def get_stock(self, query: Optional[str] = None, marca_id: Optional[int] = None, page: int = 0) -> Dict[str, Any]:
        """
        Get filtered stock from TaskFlow.
        URL: /admin/stock
        """
        params = {"page": page, "size": 10}
        if query:
            params["search"] = query
        if marca_id:
            params["marcaId"] = marca_id
            
        return await self._handle_request("GET", f"{self.base_url}/admin/stock", params=params)

    async def get_product_by_code(self, code: str) -> Dict[str, Any]:
        return await self._handle_request("GET", f"{self.base_url}/products/code/{code}")

    async def update_product(self, product_id: int, product_data: Dict[str, Any]) -> Dict[str, Any]:
        return await self._handle_request("PUT", f"{self.base_url}/admin/productos/{product_id}", json=product_data)

    async def import_csv(self, file_path: str) -> Dict[str, Any]:
        if not os.path.exists(file_path):
            return {"error": "File not found"}
            
        if not self.token:
            await self._login()

        files = {'file': open(file_path, 'rb')}
        headers = {}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"

        # Custom handling for multipart since handle_request is generic
        # We'll use the logic here but wrap errors
        async with httpx.AsyncClient(timeout=self.timeout, trust_env=False) as client:
            try:
                response = await client.post(f"{self.base_url}/admin/productos/importar", files=files, headers=headers)
                if response.status_code == 200:
                    return {"status": "success", "data": response.json()}
                return {"error": f"Import failed: {response.text}"}
            except httpx.ConnectError:
                return {"error": "CRÍTICO: No se puede conectar con TaskFlow para importar."}
            except Exception as e:
                return {"error": str(e)}

    async def upload_document(self, file_path: str, doc_type: str = "INGRESO") -> Dict[str, Any]:
        if not os.path.exists(file_path):
            return {"error": "File not found"}
            
        if not self.token:
            await self._login()

        files = {'file': open(file_path, 'rb')}
        data = {'tipo': doc_type}
        headers = {}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
            
        async with httpx.AsyncClient(timeout=self.timeout, trust_env=False) as client:
            try:
                response = await client.post(
                    f"{self.base_url}/admin/documents/upload", 
                    files=files, data=data, headers=headers
                )
                if response.status_code == 200:
                    return response.json()
                return {"error": f"Upload failed: {response.text}"}
            except httpx.ConnectError:
                return {"error": "CRÍTICO: TaskFlow Offline. No se puede subir el archivo."}
            except Exception as e:
                return {"error": str(e)}

    async def apply_document(self, doc_id: int, items: List[Dict[str, Any]]) -> Dict[str, Any]:
        return await self._handle_request("POST", f"{self.base_url}/admin/documents/{doc_id}/apply", json=items)

    async def get_sales_stats(self) -> Dict[str, Any]:
        return await self._handle_request("GET", f"{self.base_url}/admin/dashboard/stats")

# Singleton
taskflow_client = TaskFlowClient()
