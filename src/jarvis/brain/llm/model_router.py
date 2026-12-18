import asyncio
from typing import Any, Dict, List
import httpx
from google import genai
from google.genai import errors, types
from jarvis.core.configuration import Settings
from jarvis.mcp_hub.host.mcp_client_manager import MCPClientManager
from jarvis.personality.system_prompt import JARVIS_SYSTEM_PROMPT

class TieredBrain:
    def __init__(self, settings: Settings, mcp_manager: MCPClientManager):
        self.settings = settings
        self.mcp_manager = mcp_manager
        self.use_gemini = bool(
            settings.gemini_api_key and settings.gemini_api_key != "paste_your_aistudio_key_here"
        )
        self.client = genai.Client(api_key=settings.gemini_api_key) if self.use_gemini else None
        self._cached_gemini_tools: List[types.Tool] | None = None

    def _select_gemini_model(self, user_input: str) -> str:
        deep_keywords = {
            "write", "create", "note", "ingest", "document", "analyze",
            "code", "plan", "debug", "explain", "compare", "summarize", "why", "how",
            "open", "launch", "window", "click", "type", "search", "web", "news", "url", "read"
        }
        tokens = set(user_input.lower().split())
        if len(user_input) > 110 or (tokens & deep_keywords):
            return self.settings.smart_model
        return self.settings.fast_model

    @classmethod
    def _sanitize_schema(cls, obj: Any) -> Any:
        if isinstance(obj, dict):
            return {
                k: cls._sanitize_schema(v)
                for k, v in obj.items()
                if k not in {"$schema", "additionalProperties", "additional_properties"}
            }
        if isinstance(obj, list):
            return [cls._sanitize_schema(item) for item in obj]
        return obj

    async def _get_gemini_tools(self) -> List[types.Tool]:
        if self._cached_gemini_tools is not None:
            return self._cached_gemini_tools
        mcp_tools = await self.mcp_manager.list_tools()
        declarations = []
        for tool in mcp_tools:
            schema = self._sanitize_schema(dict(tool["input_schema"]))
            declarations.append(
                types.FunctionDeclaration(
                    name=tool["name"],
                    description=tool["description"],
                    parameters=schema,
                )
            )
        self._cached_gemini_tools = [types.Tool(function_declarations=declarations)] if declarations else []
        return self._cached_gemini_tools
        mcp_tools = await self.mcp_manager.list_tools()
        declarations = []
        for tool in mcp_tools:
            schema = dict(tool["input_schema"])
            schema.pop("$schema", None)
            schema.pop("additionalProperties", None)
            declarations.append(
                types.FunctionDeclaration(
                    name=tool["name"],
                    description=tool["description"],
                    parameters=schema,
                )
            )
        self._cached_gemini_tools = [types.Tool(function_declarations=declarations)] if declarations else []
        return self._cached_gemini_tools

    async def _generate_with_failover(
        self, primary_model: str, contents: List[types.Content], config: types.GenerateContentConfig
    ):
        candidates = [primary_model]
        if self.settings.fast_model not in candidates:
            candidates.append(self.settings.fast_model)

        last_err = None
        for model_id in candidates:
            for attempt in range(2):
                try:
                    return await self.client.aio.models.generate_content(
                        model=model_id,
                        contents=contents,
                        config=config,
                    )
                except (errors.ServerError, errors.APIError) as exc:
                    last_err = exc
                    code = getattr(exc, "code", 0)
                    if code in {429, 500, 502, 503, 504}:
                        print(f"  [Brain] {model_id} transient error ({code}), failing over...")
                        await asyncio.sleep(0.5 * (attempt + 1))
                        continue
                    raise
        raise last_err

    async def think(self, user_input: str, history: List[Dict[str, str]]) -> str:
        if self.use_gemini and self.client:
            try:
                return await self._think_gemini(user_input, history)
            except Exception as exc:
                print(f"  [Brain] Gemini unavailable ({exc}), falling back to Ollama...")
                return await self._think_ollama(user_input, history)
        return await self._think_ollama(user_input, history)

    async def _think_gemini(self, user_input: str, history: List[Dict[str, str]]) -> str:
        model_id = self._select_gemini_model(user_input)
        gemini_tools = await self._get_gemini_tools()

        contents: List[types.Content] = []
        for msg in history[-6:-1]:
            role = "user" if msg["role"] == "user" else "model"
            contents.append(types.Content(role=role, parts=[types.Part.from_text(text=msg["content"])]))
        contents.append(types.Content(role="user", parts=[types.Part.from_text(text=user_input)]))

        config = types.GenerateContentConfig(
            system_instruction=JARVIS_SYSTEM_PROMPT + "\nKeep voice-friendly replies under 2 concise sentences unless asked for detail.",
            tools=gemini_tools,
            temperature=0.2,
        )

        for _ in range(5):
            response = await self._generate_with_failover(model_id, contents, config)
            candidate = response.candidates[0]
            contents.append(candidate.content)

            function_calls = [
                part.function_call for part in candidate.content.parts if part.function_call
            ]
            if not function_calls:
                return response.text or "(No response generated)"

            tool_response_parts = []
            for fc in function_calls:
                args = dict(fc.args) if fc.args else {}
                print(f"  [Brain -> {model_id}] Calling tool: {fc.name}({args})")
                result = await self.mcp_manager.call_tool(fc.name, args)
                tool_response_parts.append(
                    types.Part.from_function_response(
                        name=fc.name,
                        response={"result": result},
                    )
                )

            contents.append(types.Content(role="user", parts=tool_response_parts))

        return "Reached maximum reasoning steps for this request."

    async def _think_ollama(self, user_input: str, history: List[Dict[str, str]]) -> str:
        messages = [{"role": "system", "content": JARVIS_SYSTEM_PROMPT}] + history
        try:
            async with httpx.AsyncClient(timeout=60.0) as http:
                res = await http.post(
                    f"{self.settings.ollama_base_url}/api/chat",
                    json={"model": self.settings.ollama_model, "messages": messages, "stream": False},
                )
                res.raise_for_status()
                return res.json()["message"]["content"]
        except Exception as exc:
            return f"All cloud models are temporarily overloaded and local Ollama fallback is offline ({exc})."



