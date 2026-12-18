import asyncio
from types import SimpleNamespace
from google.genai import errors
from jarvis.brain.llm.model_router import TieredBrain


def test_sanitize_schema_strips_nested_additional_properties():
    raw = {
        "$schema": "http://json-schema.org/draft-07/schema#",
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "payload": {
                "anyOf": [
                    {"type": "object", "additionalProperties": True},
                    {"type": "null"},
                ]
            }
        },
    }
    clean = TieredBrain._sanitize_schema(raw)
    assert "$schema" not in clean
    assert "additionalProperties" not in clean
    assert "additionalProperties" not in clean["properties"]["payload"]["anyOf"][0]


def test_generate_with_failover_switches_to_fast_model_on_503():
    calls = []

    class FakeModels:
        async def generate_content(self, model, contents, config):
            calls.append(model)
            if model == "gemini-4-hydrogen":
                raise errors.ServerError(503, {"error": {"code": 503, "message": "Overloaded"}}, None)
            return SimpleNamespace(text="ok-from-fast")

    brain = TieredBrain.__new__(TieredBrain)
    brain.settings = SimpleNamespace(smart_model="gemini-4-hydrogen", fast_model="gemini-3.5-flash-lite")
    brain.client = SimpleNamespace(aio=SimpleNamespace(models=FakeModels()))

    res = asyncio.run(brain._generate_with_failover("gemini-4-hydrogen", [], None))
    assert res.text == "ok-from-fast"
    assert calls[-1] == "gemini-3.5-flash-lite"
