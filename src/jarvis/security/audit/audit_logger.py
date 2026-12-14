import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict

class AuditLogger:
    def __init__(self, log_path: Path):
        self.log_path = log_path
        self.log_path.parent.mkdir(parents=True, exist_ok=True)

    def record(
        self,
        tool_name: str,
        arguments: Dict[str, Any],
        risk: str,
        approved: bool,
        status: str,
        detail: str = "",
    ) -> None:
        entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "tool": tool_name,
            "arguments": arguments,
            "risk": risk,
            "approved": approved,
            "status": status,
            "detail": detail,
        }
        with self.log_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")