from jarvis.mcp_hub.host.external_loader import load_external_mcp_configs
import asyncio
import os
import sys
from contextlib import AsyncExitStack
from pathlib import Path
from typing import Any, Dict, List
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from jarvis.security.audit.audit_logger import AuditLogger
from jarvis.security.authorization.policy_engine import PolicyEngine

class MCPClientManager:
    def __init__(self, policy_engine: PolicyEngine, audit_logger: AuditLogger):
        self.policy_engine = policy_engine
        self.audit_logger = audit_logger
        self.exit_stack = AsyncExitStack()
        self.sessions: Dict[str, ClientSession] = {}
        self.tool_to_server: Dict[str, str] = {}
        self._cached_tools: List[Dict[str, Any]] = []

    async def connect_server(self, server_name: str, module_path: str) -> None:
        if server_name in self.sessions:
            return
        env = os.environ.copy()
        env["PYTHONPATH"] = str(Path("src").resolve())

        server_params = StdioServerParameters(
            command=sys.executable,
            args=["-m", module_path],
            env=env,
        )
        read_stream, write_stream = await self.exit_stack.enter_async_context(
            stdio_client(server_params)
        )
        session = await self.exit_stack.enter_async_context(
            ClientSession(read_stream, write_stream)
        )
        await session.initialize()
        self.sessions[server_name] = session

        response = await session.list_tools()
        for tool in response.tools:
            if tool.name in self.tool_to_server:
                continue
            self.tool_to_server[tool.name] = server_name
            self._cached_tools.append(
                {
                    "name": tool.name,
                    "description": tool.description or "",
                    "input_schema": tool.input_schema or {"type": "object", "properties": {}},
                }
            )

    async def connect_default_servers(self) -> None:
        self._cached_tools.clear()
        self.tool_to_server.clear()
        await self.connect_server("system", "jarvis.mcp_hub.internal_servers.system_server")
        await self.connect_server("memory", "jarvis.mcp_hub.internal_servers.memory_server")
        await self.connect_server("os_web", "jarvis.mcp_hub.internal_servers.os_web_server")
        await self.connect_server("code", "jarvis.mcp_hub.internal_servers.code_server")
        await self.connect_server("automation", "jarvis.mcp_hub.internal_servers.automation_server")
        await self.connect_server("screen", "jarvis.mcp_hub.internal_servers.screen_server")
        await self.connect_server("iot", "jarvis.mcp_hub.internal_servers.iot_server")
        await self.connect_server("macro", "jarvis.mcp_hub.internal_servers.macro_server")
        await self.connect_server("hardware", "jarvis.mcp_hub.internal_servers.hardware_server")
        await self.connect_server("apps", "jarvis.mcp_hub.internal_servers.apps_server")
        await self.connect_server("companion", "jarvis.mcp_hub.internal_servers.companion_server")
        await self.connect_external_servers()

    async def list_tools(self) -> List[Dict[str, Any]]:
        return self._cached_tools

    async def call_tool(self, tool_name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        server_name = self.tool_to_server.get(tool_name)
        if not server_name or server_name not in self.sessions:
            return {"status": "error", "message": f"Unknown tool '{tool_name}'."}

        session = self.sessions[server_name]
        risk = self.policy_engine.get_risk(tool_name)
        approved = await self.policy_engine.authorize(tool_name, arguments)

        if not approved:
            self.audit_logger.record(tool_name, arguments, risk, False, "denied", "User declined")
            return {"status": "denied", "message": f"Execution of '{tool_name}' was denied by user."}

        try:
            result = await session.call_tool(tool_name, arguments)
            output = [block.text for block in result.content if hasattr(block, "text")]
            self.audit_logger.record(tool_name, arguments, risk, True, "success")
            return {"status": "success", "output": output}
        except Exception as exc:
            self.audit_logger.record(tool_name, arguments, risk, True, "error", str(exc))
            return {"status": "error", "message": str(exc)}

    async def close(self) -> None:
        await self.exit_stack.aclose()







    async def connect_external_servers(self, config_path: str = "config/external_mcp.yaml") -> None:
        from mcp import StdioServerParameters
        from mcp.client.session import ClientSession
        from mcp.client.stdio import stdio_client
        import os

        for cfg in load_external_mcp_configs(config_path):
            if cfg.name in self.sessions:
                continue
            try:
                merged_env = {**os.environ, **cfg.env}
                params = StdioServerParameters(command=cfg.command, args=cfg.args, env=merged_env)
                read, write = await self.exit_stack.enter_async_context(stdio_client(params))
                session = await self.exit_stack.enter_async_context(ClientSession(read, write))
                await session.initialize()
                self.sessions[cfg.name] = session
                tools_resp = await session.list_tools()
                for tool in tools_resp.tools:
                    self.tool_to_server[tool.name] = cfg.name
                print(f"  [MCP] Connected external plugin: {cfg.name} ({len(tools_resp.tools)} tools)")
            except Exception as exc:
                print(f"  [MCP] Skipping external plugin '{cfg.name}': {exc}")



