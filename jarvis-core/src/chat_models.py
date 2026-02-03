import asyncio
import random
import uuid

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, ToolMessage
from langchain_core.outputs import ChatResult, ChatGeneration
from typing import Any, List, Optional

# Asynchronous fake chat model with tool binding support and random tool call ability
class FakeListToolChatModel(BaseChatModel):
    responses: List[str] = ["Hello!", "Sure!", "Done!"]
    idx: int = 0
    sleep_time: float = 0
    tools: List[Any] = []
    tool_call_probability: float = 0.5
 
    @property
    def _llm_type(self) -> str:
        return "fake-tool-chat"
    
    def bind_tools(self, tools: List[Any], **kwargs) -> "FakeListToolChatModel":
        self.tools = tools
        return self
    
    def _get_args_for_tool(self, tool_name: str) -> dict:
        if "calculator" in tool_name:
            return {"expression": random.choice(["25 * 17", "144 / 12", "sqrt(256)", "99 * 99"])}
        if "weather" in tool_name:
            return {"city": random.choice(["London", "Tokyo", "Paris", "Bratislava"])}
        if "time" in tool_name:
            return {"timezone": "UTC"}
        if "transfer" in tool_name:
            return {}
        return {}

    def _call_random_tool(self) -> Any:
        if not self.tools:
            return None
        tool = random.choice(self.tools)
        return {
            "id": f"call_{uuid.uuid4().hex[:8]}",
            "name": tool.name,
            "args": self._get_args_for_tool(tool.name)
        }
    
    def _generate(
        self,
        messages: List[BaseMessage],
        stop: Optional[List[str]] = None,
        **kwargs
        ) -> ChatResult:
        # Don't call tools if last message was a tool response
        last_was_tool = messages and isinstance(messages[-1], ToolMessage)
        use_tool = self.tools and not last_was_tool and random.random() < self.tool_call_probability

        if use_tool:
            tool_call = self._call_random_tool()
            message = AIMessage(content="", tool_calls=[tool_call])
        elif last_was_tool:
            # Respond based on tool result
            message = AIMessage(content=f"The result is: {messages[-1].content}")
        else:
            response = self.responses[self.idx % len(self.responses)]
            message = AIMessage(content=response)

        self.idx += 1
        generation = ChatGeneration(message=message)
        return ChatResult(generations=[generation])
    
    async def _agenerate(
        self,
        messages: List[BaseMessage],
        stop: Optional[List[str]] = None,
        **kwargs
        ) -> ChatResult:
        if self.sleep_time > 0:
            await asyncio.sleep(self.sleep_time)
        return self._generate(messages, stop, **kwargs)
    