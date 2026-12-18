from jarvis.core.configuration import settings
from jarvis.mcp_hub.internal_servers import macro_server


def test_macro_tools_registered_in_permissions():
    perms = settings.load_permissions()
    assert "list_macros" in perms.tools
    assert "run_macro" in perms.tools
    assert perms.tools["run_macro"].risk == "high"


def test_list_macros_loads_yaml():
    macros = macro_server.list_macros()
    names = {m["name"] for m in macros}
    assert {"dev_mode", "git_check", "system_briefing"}.issubset(names)


def test_run_macro_handles_unknown_name():
    res = macro_server.run_macro("nonexistent_routine")
    assert res["status"] == "error"
