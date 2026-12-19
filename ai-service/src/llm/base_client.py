import json
import logging
import re
from abc import ABC, abstractmethod
from typing import Any, Dict, Optional

import httpx


logger = logging.getLogger(__name__)


class LLMClient(ABC):
    timeout_message = "Timeout: LLM request timed out"

    @abstractmethod
    async def generate(
        self,
        prompt: str,
        system: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 2048,
        stop: Optional[list] = None,
    ) -> str:
        """Generate a text response."""

    @abstractmethod
    async def close(self) -> None:
        """Release resources owned by this client."""

    async def generate_with_tools(
        self,
        prompt: str,
        tools: list,
        system_prompt: Optional[str] = None,
        temperature: float = 0.1,
    ) -> Dict[str, Any]:
        tools_description = self._format_tools(tools)
        enhanced_prompt = f"""{system_prompt or ''}

You have access to the following tools:
{tools_description}

Use the following format:

Thought: You should always think about what to do
Action: The exact tool name, one of [{', '.join([t['name'] for t in tools])}], or None
Action Input: A JSON object matching the selected tool's parameters, without backticks

For a tool request, output only Thought, Action, and Action Input, then STOP.
Never write a description of an action in place of the tool name.
Do not invent Observation or Final Answer after requesting a tool.
The application will execute the tool and provide the real Observation.
Once you have enough observations, output:
Thought: I now know the final answer
Action: None
Final Answer: The final answer to the original input question

Begin!

{prompt}"""

        try:
            response = await self.generate(
                prompt=enhanced_prompt,
                system=None,
                temperature=temperature,
                max_tokens=2048,
            )
            return self._parse_tool_response(response)
        except httpx.ReadTimeout as e:
            logger.error("LLM read timeout: %s", type(e).__name__)
            return {
                "thought": "Error occurred",
                "action": None,
                "action_input": None,
                "final_answer": None,
                "error": self.timeout_message,
            }
        except httpx.RequestError as e:
            logger.error("LLM request error in generate_with_tools: %s: %s", type(e).__name__, e)
            return {
                "thought": "Error occurred",
                "action": None,
                "action_input": None,
                "final_answer": None,
                "error": f"{type(e).__name__}: {str(e) or 'Connection issue'}",
            }
        except (RuntimeError, ValueError) as e:
            logger.error("Error in generate_with_tools: %s: %s", type(e).__name__, e)
            return {
                "thought": "Error occurred",
                "action": None,
                "action_input": None,
                "final_answer": None,
                "error": f"{type(e).__name__}: {str(e)}",
            }

    def _format_tools(self, tools: list) -> str:
        if not tools:
            return "No tools available"

        descriptions = []
        for tool in tools:
            tool_desc = f"- {tool['name']}: {tool.get('description', 'No description')}"
            if 'parameters' in tool:
                tool_desc += f"\n  Parameters: {json.dumps(tool['parameters'], indent=4)}"
            descriptions.append(tool_desc)
        return "\n".join(descriptions)

    def _parse_tool_response(self, response: str) -> Dict[str, Any]:
        result = {
            "thought": None,
            "action": None,
            "action_input": None,
            "final_answer": None,
        }

        thought_match = re.search(r"Thought:\s*(.+?)(?=\nAction:|$)", response, re.DOTALL)
        if thought_match:
            result["thought"] = thought_match.group(1).strip()

        final_match = re.search(r"Final Answer:\s*(.+?)$", response, re.DOTALL)
        if final_match:
            result["final_answer"] = final_match.group(1).strip()

        action_match = re.search(r"Action:[ \t]*([^\n]+)", response, re.IGNORECASE)
        if action_match:
            action = action_match.group(1).strip()
            if action.lower() not in ("none", "null"):
                result["action"] = action

        action_input_match = re.search(
            r"Action Input:\s*(.+?)(?=\n(?:Observation|Thought|Final Answer):|$)",
            response,
            re.DOTALL,
        )
        if action_input_match:
            input_str = action_input_match.group(1).strip()
            if input_str.startswith("```"):
                input_str = re.sub(r"^```(?:json)?\s*", "", input_str)
            elif input_str.startswith("`"):
                input_str = input_str[1:].strip()
            try:
                parsed_input, _ = json.JSONDecoder().raw_decode(input_str)
                if not isinstance(parsed_input, dict):
                    raise ValueError("Action Input must be a JSON object")
                result["action_input"] = parsed_input
            except (json.JSONDecodeError, ValueError) as exc:
                logger.error("Invalid Action Input: %s", exc)
                result["error"] = f"Invalid Action Input: {exc}"
                result["error_type"] = "invalid_action_input"

        return result
