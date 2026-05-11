import os
import sys
import asyncio
from typing import List
from pathlib import Path

# Add project root to sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../..")))

import dashscope
from dashscope import TextEmbedding
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from langchain_text_splitters import RecursiveCharacterTextSplitter

# Import models and DB
from backendApp.core.config import settings
from backendApp.core.database import async_session, engine
from backendApp.models.document import DocumentChunk

# Supported extensions
SUPPORTED_EXTENSIONS = [".txt", ".md", ".pdf", ".pptx"]

dashscope.api_key = settings.DASHSCOPE_API_KEY

def parse_txt(file_path: Path) -> str:
    with open(file_path, "r", encoding="utf-8") as f:
        return f.read()

def parse_pdf(file_path: Path) -> str:
    import pdfplumber
    text = ""
    with pdfplumber.open(file_path) as pdf:
        for page in pdf.pages:
            content = page.extract_text()
            if content:
                text += content + "\n"
    return text

def parse_pptx(file_path: Path) -> str:
    from pptx import Presentation
    text = ""
    prs = Presentation(file_path)
    for slide in prs.slides:
        for shape in slide.shapes:
            if hasattr(shape, "text"):
                text += shape.text + "\n"
    return text

def get_embedding(text: str) -> List[float]:
    resp = TextEmbedding.call(
        model=TextEmbedding.Models.text_embedding_v1,
        input=text
    )
    if resp.status_code == 200:
        return resp.output['embeddings'][0]['embedding']
    else:
        raise Exception(f"Embedding failed: {resp.message}")

async def ingest_docs():
    docs_root = Path("backendApp/data/docs")
    if not docs_root.exists():
        print(f"Error: {docs_root} does not exist.")
        return

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=600,
        chunk_overlap=60,
        length_function=len,
    )

    async with async_session() as session:
        # Traverse course directories (first level)
        for course_dir in docs_root.iterdir():
            if not course_dir.is_dir():
                continue
            
            course_name = course_dir.name
            print(f"Processing course: {course_name}")

            # Traverse files in course directory
            for file_path in course_dir.rglob("*"):
                if file_path.suffix.lower() not in SUPPORTED_EXTENSIONS:
                    continue
                
                print(f"  Ingesting: {file_path.name}")
                
                try:
                    # 1. Parse content
                    content = ""
                    if file_path.suffix.lower() in [".txt", ".md"]:
                        content = parse_txt(file_path)
                    elif file_path.suffix.lower() == ".pdf":
                        content = parse_pdf(file_path)
                    elif file_path.suffix.lower() == ".pptx":
                        content = parse_pptx(file_path)
                    
                    if not content.strip():
                        continue

                    # 2. Split into chunks
                    chunks = splitter.split_text(content)
                    print(f"    Split into {len(chunks)} chunks.")

                    # 3. Process each chunk
                    for i, chunk_text in enumerate(chunks):
                        # Generate embedding
                        # Note: For production, batch these calls! 
                        # DashScope supports up to 25 inputs per call.
                        embedding = get_embedding(chunk_text)
                        
                        # Create record
                        db_chunk = DocumentChunk(
                            course_name=course_name,
                            filename=file_path.name,
                            content=chunk_text,
                            embedding=embedding
                        )
                        session.add(db_chunk)
                        
                        if (i + 1) % 5 == 0:
                            print(f"    Processed {i+1} chunks...")

                    await session.commit()
                    print(f"    Done: {file_path.name}")

                except Exception as e:
                    print(f"    Error processing {file_path.name}: {e}")
                    await session.rollback()

    print("\nIngestion complete!")

if __name__ == "__main__":
    asyncio.run(ingest_docs())
