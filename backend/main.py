from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
import shutil
import os
import uuid
from typing import List
from document_processor import extract_text_from_file, chunk_text, generate_embedding
from vector_store import VectorStore
import google.generativeai as genai
import os
from pathlib import Path

# Load .env file
env_path = Path(__file__).resolve().parent.parent / '.env'
if env_path.exists():
    with open(env_path) as f:
        for line in f:
            if '=' in line:
                key, value = line.strip().split('=', 1)
                os.environ[key] = value

def extract_answer_from_context(question: str, context: str) -> str:
    """Simple fallback function to extract answers from context when AI fails."""
    question_lower = question.lower()

    # For analysis questions, provide a summary
    if "analyze" in question_lower or "summarize" in question_lower or "explain" in question_lower:
        # Split into sentences and take first few
        sentences = [s.strip() for s in context.split(".") if s.strip()]
        summary = ". ".join(sentences[:3]) + "."
        return f"This document discusses: {summary}"

    # For "what is" questions
    if "what is" in question_lower:
        # Look for definitions
        sentences = context.split(".")
        for sentence in sentences:
            if "is" in sentence.lower() and len(sentence.split()) < 20:
                return sentence.strip()

    # For specific questions, find relevant sentences
    keywords = [word for word in question_lower.split() if len(word) > 3]
    relevant_sentences = []
    sentences = context.split(".")

    for sentence in sentences:
        sentence_lower = sentence.lower()
        if any(keyword in sentence_lower for keyword in keywords):
            relevant_sentences.append(sentence.strip())

    if relevant_sentences:
        return " ".join(relevant_sentences[:2])

    # Default summary
    words = context.split()[:50]
    summary = " ".join(words) + "..."
    return f"The document contains information about: {summary}"

app = FastAPI(title="AI Document Intelligence")

# Serve frontend
@app.get("/")
async def read_root():
    frontend_path = os.path.join(os.path.dirname(__file__), '..', 'frontend', 'index.html')
    return FileResponse(frontend_path)

@app.get("/app.js")
async def get_app_js():
    app_js_path = os.path.join(os.path.dirname(__file__), '..', 'frontend', 'app.js')
    return FileResponse(app_js_path, media_type='application/javascript')

# CORS for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],  # React dev server
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global vector store (in production, use persistent storage)
vector_store = VectorStore()

# Session management (simple in-memory for demo)
sessions = {}

# Configure Gemini for generation
api_key = os.environ.get('GOOGLE_API_KEY')
if not api_key:
    print("Warning: GOOGLE_API_KEY not found in environment variables")
    api_key = "AIzaSyDlsLCBAn_rC_HohZ7_HIc8F1nEX7TRBuU"  # fallback
genai.configure(api_key=api_key)

# Test Gemini API on startup
try:
    response = genai.generate_text(prompt="Hello")
    print("Gemini API test successful")
except Exception as e:
    print(f"Gemini API test failed: {str(e)}")

@app.post("/api/upload")
async def upload_documents(files: List[UploadFile] = File(...), session_id: str = Form(...)):
    """Upload and process multiple documents."""
    uploaded_files = []
    
    for file in files:
        if not file.filename.endswith(('.pdf', '.docx', '.txt')):
            continue  # Skip unsupported files

        # Save file temporarily
        temp_path = f"temp_{file.filename}"
        with open(temp_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        try:
            # Extract text
            text = extract_text_from_file(temp_path)
            chunks = chunk_text(text)

            # Store each chunk
            for i, chunk in enumerate(chunks):
                metadata = {"filename": file.filename, "chunk_id": i, "session_id": session_id}
                vector_store.store_embedding(chunk, metadata)

            uploaded_files.append({
                "filename": file.filename,
                "size": os.path.getsize(temp_path)
            })

            os.remove(temp_path)
        except Exception as e:
            os.remove(temp_path)
            continue

    if not uploaded_files:
        raise HTTPException(status_code=400, detail="No valid files uploaded")

    return {
        "status": "success",
        "message": f"Successfully processed {len(uploaded_files)} document(s)",
        "files": uploaded_files
    }

@app.post("/api/chat")
async def chat(message: str = Form(...), session_id: str = Form(...)):
    """Chat with the AI assistant."""
    try:
        # Generate embedding for query
        query_embedding = generate_embedding(message)

        # Search for similar chunks (filter by session if needed)
        results = vector_store.search_similar(query_embedding, top_k=3)
        
        # Filter results by session_id if available
        session_results = [r for r in results if r["metadata"].get("session_id") == session_id]
        if not session_results:
            session_results = results  # Fallback to all results
        
        context = "\n".join([res["text"] for res in session_results])

        # Try Gemini first, fallback to extraction
        if context.strip():
            try:
                prompt = f"Based on the following document content, answer the question: {message}\n\nContext:\n{context}\n\nAnswer:"
                response = genai.generate_text(prompt=prompt)
                answer = response.result.strip() if response.result else extract_answer_from_context(message, context)
            except Exception as e:
                print(f"Gemini failed: {e}")
                answer = extract_answer_from_context(message, context)
        else:
            answer = "I don't have any relevant information from uploaded documents to answer this question. Please upload some documents first."

        sources = [{"filename": res["metadata"]["filename"], "preview": res["text"][:100] + "..."} for res in session_results]

        return {
            "status": "success",
            "message": {
                "content": answer,
                "sources": sources
            }
        }
    except Exception as e:
        return {
            "status": "error",
            "message": str(e)
        }

@app.post("/api/chat/new")
async def create_new_chat():
    """Create a new chat session."""
    session_id = str(uuid.uuid4())
    sessions[session_id] = {"messages": [], "documents": []}
    
    return {
        "status": "success",
        "session_id": session_id
    }

@app.get("/api/chat/history")
async def get_chat_history(session_id: str):
    """Get chat history for a session."""
    if session_id not in sessions:
        return {"messages": []}
    
    return {"messages": sessions[session_id]["messages"]}

@app.get("/api/documents")
async def get_documents(session_id: str):
    """Get documents for a session."""
    if session_id not in sessions:
        return {"documents": []}
    
    return {"documents": sessions[session_id]["documents"]}

# Legacy endpoints for backward compatibility
@app.post("/upload")
async def legacy_upload_document(file: UploadFile = File(...)):
    """Legacy upload endpoint."""
    return await upload_documents([file], "legacy")

@app.post("/query")
async def legacy_query_documents(data: dict):
    """Legacy query endpoint."""
    query = data.get("query", "")
    if not query:
        from fastapi import HTTPException
        raise HTTPException(status_code=400, detail="Query is required")

    # Create a temporary session for legacy queries
    temp_session = "legacy"

    # Simulate the chat endpoint
    return await chat(query, temp_session)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)
