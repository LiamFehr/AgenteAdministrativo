from typing import List, Dict, Any
from app.integrations.taskflow_client import taskflow_client

# Define the tools schema as expected by OpenAI/Groq API
TOOLS_SCHEMA = [
    {
        "type": "function",
        "function": {
            "name": "get_stock",
            "description": "Consultar el stock de productos. Útil para saber cuántas unidades quedan o buscar productos por nombre.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Texto a buscar en el nombre o descripción del producto (ej: 'Coca Cola', 'Arroz')."
                    },
                    "marca_id": {
                        "type": "integer",
                        "description": "ID de la marca para filtrar (opcional)."
                    }
                },
                "required": ["query"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_product_by_code",
            "description": "Obtener detalles específicos de un producto usando su código exacto o código de barras.",
            "parameters": {
                "type": "object",
                "properties": {
                    "code": {
                        "type": "string",
                        "description": "El código único o código de barras del producto."
                    }
                },
                "required": ["code"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_sales_stats",
            "description": "Consultar estadísticas generales de ventas y métricas del dashboard.",
            "parameters": {
                "type": "object",
                "properties": {},
                "required": []
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "update_product_data",
            "description": "Actualizar precio o stock. PELIGRO: ESTA ACCIÓN MODIFICA DATOS. REQUIERE CONFIRMACIÓN EXPLÍCITA DEL USUARIO. No la ejecutes si el usuario no ha dicho 'Sí' o 'Confirmar' después de ver la pre-visualización.",
            "parameters": {
                "type": "object",
                "properties": {
                    "code": {
                        "type": "string",
                        "description": "Código o código de barras del producto a modificar."
                    },
                    "new_price": {
                        "type": "number",
                        "description": "Nuevo precio (opcional)."
                    },
                    "stock_change": {
                        "type": "integer",
                        "description": "Cantidad a SUMAR al stock (positivo para ingresos, negativo para salidas). Si se omite, no cambia el stock."
                    }
                },
                "required": ["code"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "import_products_csv",
            "description": "Importar masivamente productos desde un archivo CSV. PELIGRO: ESTA ACCIÓN MODIFICA DATOS MASIVAMENTE. REQUIERE PRE-ANÁLISIS Y CONFIRMACIÓN EXPLÍCITA DEL USUARIO.",
            "parameters": {
                "type": "object",
                "properties": {
                    "file_path": {
                        "type": "string",
                        "description": "Ruta absoluta del archivo CSV en el servidor."
                    }
                },
                "required": ["file_path"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "upload_and_preview_file",
            "description": "Sube un archivo (CSV/Excel) al servidor para que sea analizado. DEBES usar esto cuando el usuario te pase un archivo de productos, precios o stock. Retorna un resumen de lo que el servidor entendió.",
            "parameters": {
                "type": "object",
                "properties": {
                    "file_path": {
                        "type": "string",
                        "description": "Ruta absoluta del archivo."
                    },
                    "intent": {
                        "type": "string",
                        "description": "Intención del archivo: 'STOCK' (para ingresos/stock), 'PRICE' (para precios), 'SALE' (ventas).",
                        "enum": ["STOCK", "PRICE", "SALE"]
                    }
                },
                "required": ["file_path", "intent"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "confirm_file_application",
            "description": "Confirma y aplica los cambios de un archivo previamente subido y previsualizado. Úsalo SOLO después de que el usuario diga 'Sí' a la previsualización.",
            "parameters": {
                "type": "object",
                "properties": {
                    "preview_id": {
                        "type": "string",
                        "description": "El ID del documento (devuelto por upload_and_preview_file)."
                    }
                },
                "required": ["preview_id"]
            }
        }
    }
]

# Cache to store temporary document previews (ID -> {items, ...})
# This allows us to re-send the items payload to the apply endpoint if needed
DOCUMENT_PREVIEW_CACHE = {}

async def execute_tool(tool_name: str, arguments: Dict[str, Any]) -> str:
    """
    Executes the corresponding python function for a tool call.
    Returns the result as a JSON string to be fed back to the LLM.
    """
    try:
        if tool_name == "get_stock":
            result = await taskflow_client.get_stock(
                query=arguments.get("query"),
                marca_id=arguments.get("marca_id")
            )
            return str(result)
        
        elif tool_name == "get_product_by_code":
            result = await taskflow_client.get_product_by_code(
                code=arguments.get("code")
            )
            return str(result)
            
        elif tool_name == "get_sales_stats":
            result = await taskflow_client.get_sales_stats()
            return str(result)

        elif tool_name == "update_product_data":
            # 1. Get current product to get ID and Data
            code = arguments.get("code")
            current = await taskflow_client.get_product_by_code(code)
            if "error" in current or "id" not in current:
                return f"Error: Product with code {code} not found."
            
            product_id = current["id"]
            
            # 2. Modify data
            if arguments.get("new_price") is not None:
                current["precio"] = arguments.get("new_price") # Start with common field 'precio'
                # Also try 'price' if DTO is different
                if "price" in current: current["price"] = arguments.get("new_price")
            
            if arguments.get("stock_change") is not None:
                change = arguments.get("stock_change")
                # Common field names
                if "stockActual" in current:
                    current["stockActual"] += change
                elif "stock" in current:
                    current["stock"] += change
                elif "quantity" in current:
                    current["quantity"] += change
                
            # 3. Apply update
            result = await taskflow_client.update_product(product_id, current)
            return f"Updated {code}: {result}"

        elif tool_name == "upload_and_preview_file":
            path = arguments.get("file_path")
            intent = arguments.get("intent")
            
            # Map intent to backend types
            doc_type = "INGRESO"
            if intent == "PRICE": doc_type = "PRECIO"
            elif intent == "SALE": doc_type = "VENTA"
            
            # 1. Upload
            result = await taskflow_client.upload_document(path, doc_type)
            
            if "id" in result and "items" in result:
                doc_id = str(result["id"])
                items = result["items"]
                count = len(items)
                
                # Cache payload for the apply step
                DOCUMENT_PREVIEW_CACHE[doc_id] = items
                
                # Construct summary
                # Assuming items have 'productoNombre', 'cantidad', 'precio'
                summary = f"Document uploaded (ID: {doc_id}). Found {count} items. "
                if count > 0:
                    first = items[0]
                    summary += f"Example: {first.get('productoNombre', 'Unknown')} (Qty: {first.get('cantidad', 0)})."
                
                return f"{summary}\n\nASK USER FOR CONFIRMATION to apply Document ID {doc_id}."
            
            return f"Upload Error or unexpected response: {result}"

        elif tool_name == "confirm_file_application":
            doc_id = str(arguments.get("preview_id"))
            
            if doc_id not in DOCUMENT_PREVIEW_CACHE:
                return "Error: Document ID not found in cache. Please upload again."
            
            items = DOCUMENT_PREVIEW_CACHE[doc_id]
            
            # 2. Apply
            result = await taskflow_client.apply_document(doc_id, items)
            
            # Clear cache
            del DOCUMENT_PREVIEW_CACHE[doc_id]
            
            return f"Application Result: {result}"
            
        return f"Error: Tool '{tool_name}' not found."

    except Exception as e:
        return f"Error executing tool '{tool_name}': {str(e)}"
