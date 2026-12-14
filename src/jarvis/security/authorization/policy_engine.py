from typing import Any, Awaitable, Callable, Dict, Optional

ApprovalCallback = Callable[[str, Dict[str, Any], str], Awaitable[bool]]

class PolicyEngine:
    def __init__(self, permissions: Any):
        if isinstance(permissions, dict):
            self.default_risk: str = permissions.get("default_risk", "high")
            self.tools: Dict[str, Any] = permissions.get("tools", {})
        else:
            self.default_risk: str = getattr(permissions, "default_risk", "high")
            self.tools: Dict[str, Any] = getattr(permissions, "tools", {})
        self.approval_callback: Optional[ApprovalCallback] = None

    def get_risk(self, tool_name: str) -> str:
        tool_cfg = self.tools.get(tool_name)
        if tool_cfg is None:
            return self.default_risk
        if isinstance(tool_cfg, dict):
            return tool_cfg.get("risk", self.default_risk)
        return getattr(tool_cfg, "risk", self.default_risk)

    async def authorize(self, tool_name: str, arguments: Dict[str, Any]) -> bool:
        risk = self.get_risk(tool_name)
        if risk == "low":
            return True

        if self.approval_callback is not None:
            return await self.approval_callback(tool_name, arguments, risk)

        print(f"\n[SECURITY GATE - {risk.upper()} RISK]")
        print(f"  Tool: {tool_name}")
        print(f"  Args: {arguments}")
        answer = input("  Approve execution? [y/N]: ").strip().lower()
        return answer in {"y", "yes"}
