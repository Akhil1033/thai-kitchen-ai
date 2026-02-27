import os
import uuid
import json
import numpy as np
from dotenv import load_dotenv
from flask import Flask, render_template, request, jsonify, Response, stream_with_context
from sentence_transformers import SentenceTransformer
from groq import Groq as GroqClient
import psycopg
from psycopg.rows import dict_row

# --------------------------------------------------
# Environment
# --------------------------------------------------
load_dotenv()

GROQ_API_KEY = os.getenv("GROQ_API_KEY")
if not GROQ_API_KEY:
    raise RuntimeError("GROQ_API_KEY not set in .env")

DB_CONN = "postgresql://ai:ai@localhost:5532/ai"

app = Flask(__name__)

# --------------------------------------------------
# Load embedding model (free, local, 384 dims)
# --------------------------------------------------
print("Loading embedding model...")
embedder = SentenceTransformer("all-MiniLM-L6-v2")
print("Embedding model ready!")

# --------------------------------------------------
# Groq client
# --------------------------------------------------
groq_client = GroqClient(api_key=GROQ_API_KEY)

# --------------------------------------------------
# DB setup
# --------------------------------------------------
def get_conn():
    return psycopg.connect(DB_CONN, row_factory=dict_row)

def setup_db():
    with get_conn() as conn:
        conn.execute("CREATE EXTENSION IF NOT EXISTS vector;")
        conn.execute("CREATE SCHEMA IF NOT EXISTS ai;")
        conn.execute("DROP TABLE IF EXISTS ai.recipes;")
        conn.execute("""
            CREATE TABLE ai.recipes (
                id TEXT PRIMARY KEY,
                content TEXT,
                embedding vector(384)
            );
        """)
        conn.commit()
    print("Database ready!")

# --------------------------------------------------
# Load PDF into DB
# --------------------------------------------------
def load_pdf():
    import urllib.request
    import io
    try:
        import pypdf
    except ImportError:
        os.system("pip install pypdf -q")
        import pypdf

    url = "https://phi-public.s3.amazonaws.com/recipes/ThaiRecipes.pdf"
    print(f"Downloading PDF from {url}...")
    with urllib.request.urlopen(url) as response:
        pdf_bytes = response.read()

    reader = pypdf.PdfReader(io.BytesIO(pdf_bytes))
    chunks = []
    for page in reader.pages:
        text = page.extract_text()
        if text and text.strip():
            # Split into ~500 char chunks
            words = text.split()
            chunk = ""
            for word in words:
                chunk += word + " "
                if len(chunk) > 500:
                    chunks.append(chunk.strip())
                    chunk = ""
            if chunk.strip():
                chunks.append(chunk.strip())

    print(f"Embedding {len(chunks)} chunks...")
    with get_conn() as conn:
        for chunk in chunks:
            embedding = embedder.encode(chunk).tolist()
            conn.execute(
                "INSERT INTO ai.recipes (id, content, embedding) VALUES (%s, %s, %s::vector)",
                (str(uuid.uuid4()), chunk, str(embedding))
            )
        conn.commit()
    print(f"Loaded {len(chunks)} chunks into database!")

# --------------------------------------------------
# Search similar chunks
# --------------------------------------------------
def search(query: str, top_k: int = 3):
    query_embedding = embedder.encode(query).tolist()
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT content, embedding <-> %s::vector AS distance
            FROM ai.recipes
            ORDER BY distance
            LIMIT %s
            """,
            (str(query_embedding), top_k)
        ).fetchall()
    return [row["content"] for row in rows]

# --------------------------------------------------
# Startup
# --------------------------------------------------
print("Setting up database...")
setup_db()
print("Loading PDF knowledge base... (first run takes ~30 seconds)")
load_pdf()
print("All ready! Starting server...")

# --------------------------------------------------
# Routes
# --------------------------------------------------
@app.route("/")
def index():
    return render_template("index.html")

@app.route("/api/chat", methods=["POST"])
def chat():
    data = request.json
    user_message = data.get("message", "").strip()
    history = data.get("history", [])

    if not user_message:
        return jsonify({"error": "Empty message"}), 400

    # Get relevant context from PDF
    context_chunks = search(user_message, top_k=3)
    context = "\n\n".join(context_chunks)

    # Build messages
    messages = [
        {
            "role": "system",
            "content": f"""You are a friendly and helpful Thai cooking assistant named Malee. 
You are warm, conversational, and love talking about Thai food.

For casual messages like greetings, thanks, or small talk — respond naturally and warmly like a friendly chef would.
For cooking questions — use the following Thai recipe knowledge to answer:

{context}

If a cooking question is not covered in the context, use your general knowledge about Thai cuisine to help."""
        }
    ]

    # Add chat history
    for msg in history[-6:]:  # last 6 messages for context
        messages.append(msg)

    messages.append({"role": "user", "content": user_message})

    def generate():
        stream = groq_client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=messages,
            stream=True,
            max_tokens=1024,
        )
        for chunk in stream:
            delta = chunk.choices[0].delta.content
            if delta:
                yield f"data: {delta}\n\n"
        yield "event: done\ndata: done\n\n"

    return Response(stream_with_context(generate()), mimetype="text/event-stream")

if __name__ == "__main__":
    app.run(debug=False, port=5000)
