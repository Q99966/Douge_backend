from sqlalchemy import Column, Integer, String, Text
from pgvector.sqlalchemy import Vector
from backendApp.core.database import Base

class DocumentChunk(Base):
    __tablename__ = "document_chunks"

    id = Column(Integer, primary_key=True, index=True)
    course_name = Column(String, index=True) # e.g., "计算机网络"
    filename = Column(String)               # e.g., "lecture1.pdf"
    content = Column(Text)                  # The actual text snippet
    embedding = Column(Vector(1536))       # DashScope text-embedding-v1 dimension
