from functools import cache

from app.core.config import get_settings
from app.llm.anthropic_model import AnthropicCopilotModel
from app.llm.claude_client import get_anthropic
from app.llm.contracts import CopilotModel
from app.llm.offline import OfflineCopilotModel


@cache
def get_copilot_model() -> CopilotModel:
    """Claude when an API key is configured, otherwise the offline heuristics."""
    client = get_anthropic()
    if client is None:
        return OfflineCopilotModel()
    return AnthropicCopilotModel(client, get_settings().copilot_model)
