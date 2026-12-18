from jarvis.mcp_hub.host.external_loader import load_external_mcp_configs


def test_default_external_mcp_yaml_has_no_enabled_plugins():
    configs = load_external_mcp_configs("config/external_mcp.yaml")
    assert configs == []


def test_load_external_mcp_configs_filters_enabled_entries(tmp_path):
    cfg_file = tmp_path / "external_mcp.yaml"
    cfg_file.write_text(
        """
servers:
  - name: disabled_one
    enabled: false
    command: npx
    args: ["-y", "pkg-a"]
  - name: active_plugin
    enabled: true
    command: python
    args: ["-m", "custom_server"]
    env:
      API_MODE: "local"
""",
        encoding="utf-8",
    )
    configs = load_external_mcp_configs(cfg_file)
    assert len(configs) == 1
    assert configs[0].name == "active_plugin"
    assert configs[0].command == "python"
    assert configs[0].env == {"API_MODE": "local"}


def test_load_external_mcp_configs_handles_missing_file(tmp_path):
    assert load_external_mcp_configs(tmp_path / "missing.yaml") == []
