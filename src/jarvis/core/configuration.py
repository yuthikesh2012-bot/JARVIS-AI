from pathlib import Path
from typing import Dict, List, Literal
import yaml
from pydantic import BaseModel
from pydantic_settings import BaseSettings, SettingsConfigDict

RiskLevel = Literal["low", "medium", "high"]

class ToolPolicy(BaseModel):
    risk: RiskLevel = "high"
    description: str = ""

class PermissionsConfig(BaseModel):
    default_risk: RiskLevel = "high"
    allowed_directories: List[str] = ["./data"]
    tools: Dict[str, ToolPolicy] = {}

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "J.A.R.V.I.S."
    environment: str = "development"
    audit_log_path: Path = Path("logs/audit.jsonl")
    permissions_file: Path = Path("config/permissions.yaml")

    # Tiered LLM Settings
    gemini_api_key: str = ""
    fast_model: str = "gemini-3.5-flash-lite"
    smart_model: str = "gemini-4-hydrogen"
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "qwen2.5:7b"

    def load_permissions(self) -> PermissionsConfig:
        if not self.permissions_file.exists():
            return PermissionsConfig()
        raw = yaml.safe_load(self.permissions_file.read_text(encoding="utf-8")) or {}
        return PermissionsConfig(**raw)

settings = Settings()
