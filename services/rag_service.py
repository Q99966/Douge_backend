import asyncio
from typing import List, Dict, Optional
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession
import dashscope
from dashscope import TextEmbedding

from backendApp.core.config import settings
from backendApp.models.document import DocumentChunk

class RAGService:
    def __init__(self):
        dashscope.api_key = settings.DASHSCOPE_API_KEY

    def get_query_embedding(self, query: str) -> List[float]:
        resp = TextEmbedding.call(
            model=TextEmbedding.Models.text_embedding_v1,
            input=query
        )
        if resp.status_code == 200:
            return resp.output['embeddings'][0]['embedding']
        else:
            raise Exception(f"Query embedding failed: {resp.message}")

    async def retrieve_relevant_chunks(
        self, 
        db: AsyncSession, 
        query: str, 
        course_filter: Optional[str] = None, 
        top_k: int = 3
    ) -> List[Dict]:
        """
        Retrieves top-k relevant document chunks, optionally filtered by course_name.
        """
        query_vector = self.get_query_embedding(query)
        
        # Use pgvector's cosine distance operator <=>
        # We use a raw SQL approach for simplicity with pgvector 
        # or SQLAlchemy's hybrid properties if configured.
        # Here we use a safe parameterized query.
        
        where_clause = ""
        params = {"vec": str(query_vector), "limit": top_k}
        
        if course_filter and course_filter != "全部课程":
            where_clause = "WHERE course_name = :course"
            params["course"] = course_filter
            
        sql = text(f"""
            SELECT course_name, filename, content, embedding <=> :vec AS distance
            FROM document_chunks
            {where_clause}
            ORDER BY distance ASC
            LIMIT :limit
        """)
        
        result = await db.execute(sql, params)
        rows = result.all()
        
        return [
            {
                "course_name": r.course_name,
                "filename": r.filename,
                "content": r.content,
                "distance": r.distance
            } for r in rows
        ]

    def build_rag_prompt(self, query: str, context_chunks: List[Dict]) -> str:
        """
        Combines retrieved chunks into a system prompt for the LLM.
        """
        if not context_chunks:
            return query
            
        context_str = "\n\n".join([
            f"--- 来源: {c['course_name']} / {c['filename']} ---\n{c['content']}"
            for c in context_chunks
        ])
        
        prompt = f"""你是一名专业的考试辅导导师。请基于以下提供的【参考资料】回答用户的问题。
要求：
1. 优先使用参考资料中的原话或核心观点。
2. 如果参考资料中没有相关信息，请明确告知用户“参考资料中未提及此知识点”，并基于你的一般知识给出简短回答。
3. 结构清晰，重点突出。

【参考资料】：
{context_str}

【用户问题】：
{query}
"""
        return prompt
