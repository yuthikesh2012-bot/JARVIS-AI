from typing import Dict, List

class ConversationMemory:
    """Short-term rolling conversation buffer with automatic window compaction."""

    def __init__(self, max_turns: int = 12):
        self.max_turns = max_turns
        self.messages: List[Dict[str, str]] = []

    def add_user(self, text: str) -> None:
        self.messages.append({"role": "user", "content": text})
        self._trim()

    def add_assistant(self, text: str) -> None:
        self.messages.append({"role": "assistant", "content": text})
        self._trim()

    def _trim(self) -> None:
        if len(self.messages) > self.max_turns * 2:
            self.messages = self.messages[-(self.max_turns * 2):]
