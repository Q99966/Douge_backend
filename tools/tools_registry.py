import json
import numexpr
from duckduckgo_search import DDGS
from typing import List, Dict, Any, Optional
from backendApp.core.logger import logger

class ToolsRegistry:
    @staticmethod
    def web_search(query: str) -> str:
        """
        Performs a web search using DuckDuckGo and returns summaries of results.
        """
        logger.info(f"Executing Tool: web_search for query: {query}")
        try:
            # Using the latest DDGS context manager pattern
            with DDGS() as ddgs:
                # Add a reasonable timeout via results limit and proxy settings if needed
                # Note: 'text' method is the standard for web results
                results = ddgs.text(query, max_results=5)
                
                if not results:
                    logger.warning(f"Web search returned NO results for query: {query}")
                    return "No search results found for this query. Please inform the user that real-time information is currently unavailable for this specific topic."
                
                formatted_results = []
                for i, r in enumerate(results):
                    title = r.get('title', 'No Title')
                    body = r.get('body', 'No Description')
                    href = r.get('href', 'No Link')
                    formatted_results.append(f"[{i+1}] {title}\n{body}\nSource: {href}")
                
                result_str = "\n\n".join(formatted_results)
                logger.info(f"Web search successful. Result length: {len(result_str)} chars. Snippet: {result_str[:100]}...")
                return result_str
        except Exception as e:
            logger.error(f"Web search failed: {e}")
            return f"Search service is temporarily unavailable due to network issues. Error: {str(e)}. If the requested information is about facts after 2024, DO NOT hallucinate. Tell the user you cannot access real-time data at this moment."

    @staticmethod
    def calculate(expression: str) -> str:
        """
        Evaluates a mathematical expression safely using numexpr.
        """
        logger.info(f"Executing Tool: calculate for expression: {expression}")
        try:
            # Clean expression (optional, numexpr is relatively safe)
            result = numexpr.evaluate(expression).item()
            return str(result)
        except Exception as e:
            logger.error(f"Calculation failed: {e}")
            return f"Error evaluating expression: {str(e)}"

    @staticmethod
    async def generate_quiz(topic: str, num_questions: int = 3, course_filter: Optional[str] = None) -> str:
        """
        Generates a quiz based on the knowledge base (RAG).
        """
        logger.info(f"Executing Tool: generate_quiz for topic: {topic} (course: {course_filter})")
        from backendApp.services.rag_service import RAGService
        from backendApp.core.database import async_session
        
        rag_service = RAGService()
        try:
            async with async_session() as db:
                chunks = await rag_service.retrieve_relevant_chunks(db, topic, course_filter=course_filter, top_k=5)
                if not chunks:
                    return f"Could not find enough information in the knowledge base about '{topic}' to generate a quiz."
                
                context = "\n\n".join([c['content'] for c in chunks])
                
                # We return the context to the LLM and instruct it via the tool response 
                # that it should now generate the quiz questions.
                return f"FOUND CONTEXT FROM KNOWLEDGE BASE:\n{context}\n\nPlease generate {num_questions} quiz questions based on this information."
        except Exception as e:
            logger.error(f"Quiz generation failed: {e}")
            return f"Error generating quiz: {str(e)}"

    @classmethod
    def get_tools_schemas(cls) -> List[Dict[str, Any]]:
        """
        Returns the JSON schemas for all available tools in OpenAI/DashScope format.
        """
        return [
            {
                "type": "function",
                "function": {
                    "name": "web_search",
                    "description": "【强制触发条件】：当用户询问天气、最新新闻、实时信息、当前时间、以及任何发生在 2024 年之后的实时事实时，或者当你内部知识库不包含该信息时，必须优先调用此工具联网获取最新数据。不要尝试使用基础模型记忆来回答此类问题。",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "query": {
                                "type": "string",
                                "description": "搜索查询语句"
                            }
                        },
                        "required": ["query"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "calculate",
                    "description": "进行精准的数学计算。支持加减乘除、幂运算、三角函数等。输入必须是有效的数学表达式字符串。",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "expression": {
                                "type": "string",
                                "description": "数学表达式，例如 '12345 * 67890' 或 'sqrt(144) + sin(0.5)'"
                            }
                        },
                        "required": ["expression"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "generate_quiz",
                    "description": "基于本地知识库（RAG）针对特定主题或课程生成测验题目（选择题或问答题）。",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "topic": {
                                "type": "string",
                                "description": "测验的主题或具体知识点"
                            },
                            "num_questions": {
                                "type": "integer",
                                "description": "生成的题目数量，默认为 3",
                                "default": 3
                            },
                            "course_filter": {
                                "type": "string",
                                "description": "（可选）限制搜索的课程范围，例如 '操作系统' 或 '计算机网络'"
                            }
                        },
                        "required": ["topic"]
                    }
                }
            }
        ]

    @classmethod
    async def call_tool(cls, name: str, arguments: Dict[str, Any]) -> str:
        """
        Dispatches a tool call to the appropriate method.
        """
        if name == "web_search":
            return cls.web_search(**arguments)
        elif name == "calculate":
            return cls.calculate(**arguments)
        elif name == "generate_quiz":
            return await cls.generate_quiz(**arguments)
        else:
            return f"Error: Tool '{name}' not found."
