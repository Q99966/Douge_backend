import re
import json
import asyncio
from openai import AsyncOpenAI
from backendApp.core.config import settings
from backendApp.core.logger import logger
from backendApp.tools.tools_registry import ToolsRegistry
from backendApp.core.prompts import PromptManager
import httpx

class LLMService:
    def __init__(self):
        self.client = AsyncOpenAI(
            http_client=httpx.AsyncClient(verify=False),
            api_key=settings.DASHSCOPE_API_KEY,
            base_url="https://dashscope.aliyuncs.com/compatible-mode/v1"
        )
        self.model = settings.LLM_MODEL_NAME

    def _clean_text(self, text: str) -> str:
        if not text:
            return ""
        # Remove emojis and special characters if necessary
        text = re.sub(r'[\U00010000-\U0010ffff]', '', text)
        return text.strip()

    async def ask_stream(self, prompt: str, history: list = None, use_tts: bool = True):
        """
        Agentic streaming LLM call with support for Function Calling.
        """
        try:
            logger.info(f"LLM Agent requesting stream (TTS: {use_tts}) with model {self.model}")
            
            # Use centralized PromptManager
            system_content = PromptManager.get_system_prompt(use_tts=use_tts)

            messages = [{"role": "system", "content": system_content}]
            if history:
                messages.extend(history)
            messages.append({"role": "user", "content": prompt})

            # Get tool definitions
            tools = ToolsRegistry.get_tools_schemas()

            # The Agent Loop: Handle potential tool calls
            while True:
                response = await self.client.chat.completions.create(
                    model=self.model,
                    messages=messages,
                    stream=True,
                    max_tokens=2048,
                    tools=tools,
                    tool_choice="auto"
                )
                
                full_content = ""
                tool_calls_accumulator = {} # index -> call info
                buffer = ""
                is_first_chunk = True
                punctuations = {"，", "。", "！", "？", ",", ".", "!", "?", "\n"}

                async for chunk in response:
                    delta = chunk.choices[0].delta
                    
                    # 1. Handle normal text streaming
                    if delta.content:
                        content = delta.content
                        full_content += content
                        buffer += content
                        
                        # Streaming UI/TTS logic
                        if is_first_chunk:
                            for char in buffer:
                                if char in punctuations:
                                    yield {"type": "text", "content": buffer}
                                    buffer = ""
                                    is_first_chunk = False
                                    break
                        else:
                            if len(buffer) >= 5 or any(p in buffer for p in punctuations):
                                yield {"type": "text", "content": buffer}
                                buffer = ""

                    # 2. Handle tool call chunks
                    if delta.tool_calls:
                        for tc in delta.tool_calls:
                            idx = tc.index
                            if idx not in tool_calls_accumulator:
                                tool_calls_accumulator[idx] = {
                                    "id": tc.id,
                                    "name": tc.function.name,
                                    "arguments": ""
                                }
                            if tc.function.arguments:
                                tool_calls_accumulator[idx]["arguments"] += tc.function.arguments

                # If we were streaming text, push the remaining buffer
                if buffer:
                    yield {"type": "text", "content": buffer}

                # 3. Process Tool Calls if any
                if tool_calls_accumulator:
                    # Construct assistant message with content and tool calls
                    assistant_msg = {
                        "role": "assistant",
                        "content": full_content if full_content else None,
                        "tool_calls": []
                    }
                    
                    for idx in sorted(tool_calls_accumulator.keys()):
                        call = tool_calls_accumulator[idx]
                        assistant_msg["tool_calls"].append({
                            "id": call["id"],
                            "type": "function",
                            "function": {
                                "name": call["name"],
                                "arguments": call["arguments"]
                            }
                        })
                    
                    messages.append(assistant_msg)
                    
                    # Execute tools
                    for tc_info in assistant_msg["tool_calls"]:
                        call_id = tc_info["id"]
                        fn_name = tc_info["function"]["name"]
                        fn_args = json.loads(tc_info["function"]["arguments"])
                        
                        logger.info(f"Agent executing tool: {fn_name} with args: {fn_args}")
                        
                        # Signal tool execution start
                        yield {"type": "tool", "name": fn_name, "status": "calling"}
                        
                        # Handle async and sync tools
                        try:
                            result = await ToolsRegistry.call_tool(fn_name, fn_args)
                        except Exception as e:
                            logger.error(f"Tool execution error: {e}")
                            result = f"Error: {str(e)}"
                            yield {"type": "tool", "name": fn_name, "status": "error"}
                        
                        # Add tool result to history
                        messages.append({
                            "role": "tool",
                            "tool_call_id": call_id,
                            "name": fn_name,
                            "content": result
                        })
                    
                    # Signal tool execution end
                    yield {"type": "tool", "status": "complete"}
                    
                    # Loop back to let the model generate the final answer based on tool results
                    logger.info("Tool results injected. Looping back for final response...")
                    continue 

                # If we have content but no tool calls, we are finished with this turn
                if full_content:
                    messages.append({"role": "assistant", "content": full_content})
                    break

                # If no content and no tool calls, break to avoid infinite loop
                break

            logger.info("Agent generation complete.")

        except Exception as e:
            logger.error(f"LLM Agent Error: {e}")
            yield {"type": "text", "content": "对不起，我现在有点忙，请稍后再试。"}
