from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List
import yaml


@dataclass
class ExternalMCPServerConfig:
    name: str
    command: str
    args: List[str] = field(default_factory=list)
    env: Dict[str, str] = field(default_factory=dict)
    enabled: bool = True


def load_external_mcp_configs(path: str | Path = "config/external_mcp.yaml") -> List[ExternalMCPServerConfig]:
    """Load enabled external MCP server definitions from YAML."""
    cfg_path = Path(path)
    if not cfg_path.exists():
        return []

    raw = yaml.safe_load(cfg_path.read_text(encoding="utf-8")) or {}
    servers = raw.get("servers", [])
    enabled_configs: List[ExternalMCPServerConfig] = []

    for item in servers:
        if not isinstance(item, dict) or not item.get("enabled", False):
            continue
        name = str(item.get("name", "")).strip()
        command = str(item.get("command", "")).strip()
        if not name or not command:
            continue
        enabled_configs.append(
            ExternalMCPServerConfig(
                name=name,
                command=command,
                args=[str(a) for a in item.get("args", [])],
                env={str(k): str(v) for k, v in (item.get("env") or {}).items()},
                enabled=True,
            )
        )
    return enabled_configs
