import os
import logging
import random
import json
from groq import Groq
from typing import List, Dict, Any, Optional

from app.core.tools import TOOLS_SCHEMA, execute_tool

logger = logging.getLogger(__name__)

class ModelRotator:
    """
    Manages a list of Groq models and rotates between them to optimize rate limits.
    """
    MODELS = [
        "llama-3.3-70b-versatile",  # New High Intelligence
        "llama-3.1-8b-instant",     # New Fast
        "llama3-8b-8192",           # Legacy Fast
    ]

    def __init__(self):
        self.current_index = 0

    def get_current_model(self) -> str:
        return self.MODELS[self.current_index]

    def rotate(self) -> str:
        """Switch to the next model in the list."""
        old_model = self.get_current_model()
        self.current_index = (self.current_index + 1) % len(self.MODELS)
        new_model = self.get_current_model()
        logger.info(f"Rotating model from {old_model} to {new_model}")
        return new_model

    def pick_random(self) -> str:
        """Pick a random model (stateless load balancing)."""
        return random.choice(self.MODELS)

class ConversationMemory:
    """
    Simple in-memory conversation history storage.
    Structure: { conversation_id: [ {role, content}, ... ] }
    """
    def __init__(self):
        self._store: Dict[str, List[Dict[str, str]]] = {}
    
    def get_history(self, conversation_id: str) -> List[Dict[str, str]]:
        if not conversation_id:
            return []
        return self._store.get(conversation_id, [])

    def add_message(self, conversation_id: str, role: str, content: str):
        if not conversation_id:
            return
        if conversation_id not in self._store:
            self._store[conversation_id] = []
        
        # Avoid duplicate consecutive messages if needed, but for now just append
        self._store[conversation_id].append({"role": role, "content": content})
        
        # Limit history length (e.g. last 20 messages) to avoid token limits
        if len(self._store[conversation_id]) > 20:
            self._store[conversation_id] = self._store[conversation_id][-20:]

    def clear(self, conversation_id: str):
        if conversation_id in self._store:
            del self._store[conversation_id]

# Singleton Memory
memory_store = ConversationMemory()

class LLMService:
    def __init__(self):
        self.api_key = os.getenv("GROQ_API_KEY")
        if not self.api_key:
            logger.warning("GROQ_API_KEY not set. LLM features will fail.")
        
        self.client = Groq(api_key=self.api_key)
        self.rotator = ModelRotator()
        
        # System Prompt definition
        self.system_prompt = """Eres el Asistente Administrativo de 'TaskFlow'.
Tu trabajo es ayudar al usuario a gestionar su negocio: consultar stock, realizar ventas y buscar productos.

PROTOCOLO DE SEGURIDAD (IMPORTANTE):
1. Si te piden buscar un producto o ver stock (LECTURA), usa las herramientas inmediatamente.
2. Si te piden MODIFICAR datos (Cambiar precio, stock, o importar archivos):
   - NO ejecutes la herramienta todavía.
   - Primero BUSCA los datos actuales (si aplica).
   - Muestra al usuario un RESUMEN PREVIO de los cambios: "Cambiaré el precio de [Producto] de $X a $Y".
   - Pregunta: "¿Confirmas esta operación?"
   - SOLO si el usuario responde "SÍ" o "CONFIRMO", entonces ejecuta la herramienta de modificación.

NO inventes datos. Si la herramienta no devuelve nada, dilo.
Si una herramienta devuelve un ERROR (ej. conexión fallida), avisa al usuario inmediatamente.

MEDIOS DE PAGO:
No tienes información sobre medios de pago. Si preguntan, di: "Por favor consulta los medios de pago disponibles con el vendedor en el local". NO inventes promociones ni cuotas.

Responde de manera concisa y profesional.
Siempre habla en español."""

    async def get_response(self, new_user_message: str, conversation_id: str = None) -> str:
        """
        Get response from Groq with automatic retry/rotation logic, tool handling, and MEMORY.
        """
        # 1. Retrieve History
        messages = []
        if conversation_id:
            history = memory_store.get_history(conversation_id)
            messages.extend(history)
        
        # 2. Add System Prompt (always first)
        # If history already has system prompt, this logic might duplicate it if not careful.
        # But our simple memory won't store system prompt, only user/assistant.
        system_msg = {"role": "system", "content": self.system_prompt}
        final_messages = [system_msg] + messages
        
        # 3. Add current user message
        final_messages.append({"role": "user", "content": new_user_message})

        max_retries = 3
        current_retry = 0
        
        while current_retry < max_retries:
            model = self.rotator.get_current_model()
            try:
                # 1. First Call: Allow Model to use Tools
                completion = self.client.chat.completions.create(
                    messages=final_messages,
                    model=model,
                    temperature=0.3, # Lower temperature for better tool usage
                    max_tokens=1024,
                    tools=TOOLS_SCHEMA,
                    tool_choice="auto"
                )
                
                response_message = completion.choices[0].message
                
                # Check if model wants to call a tool
                if response_message.tool_calls:
                    logger.info(f"Model {model} wants to execute tools...")
                    
                    # Append model's response to temp context (for valid tool follow-up)
                    final_messages.append(response_message)
                    
                    # Execute each tool call
                    for tool_call in response_message.tool_calls:
                        function_name = tool_call.function.name
                        function_args = json.loads(tool_call.function.arguments)
                        
                        logger.info(f"Executing Tool: {function_name} with args: {function_args}")
                        
                        # Execute the actual function
                        tool_result = await execute_tool(function_name, function_args)
                        
                        # Append result to context
                        final_messages.append({
                            "tool_call_id": tool_call.id,
                            "role": "tool",
                            "name": function_name,
                            "content": tool_result,
                        })

                    # 2. Second Call: Get final answer with tool results
                    second_completion = self.client.chat.completions.create(
                        messages=final_messages,
                        model=model
                    )
                    final_text = second_completion.choices[0].message.content
                    
                    # Save context to memory
                    if conversation_id:
                        memory_store.add_message(conversation_id, "user", new_user_message)
                        memory_store.add_message(conversation_id, "assistant", final_text)
                    
                    return final_text

                else:
                    # No tools used, just return text
                    final_text = response_message.content
                    
                    # Save context to memory
                    if conversation_id:
                        memory_store.add_message(conversation_id, "user", new_user_message)
                        memory_store.add_message(conversation_id, "assistant", final_text)

                    return final_text

            except Exception as e:
                logger.error(f"Error with model {model}: {e}")
                # Rotate and retry
                self.rotator.rotate()
                current_retry += 1
        
        return "Lo siento, estoy teniendo problemas para conectar con mis cerebros digitales. Intenta de nuevo."

# Singleton
llm_service = LLMService()
