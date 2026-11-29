import psycopg
from pgvector.psycopg import register_vector
from app.config import settings

SCHEMA = """
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS documents (
    id SERIAL PRIMARY KEY,
    file_name TEXT UNIQUE NOT NULL,
    sha256 TEXT NOT NULL,
    loaded_at TIMESTAMPTZ DEFAULT now()
);

CREATE TABLE IF NOT EXISTS chunks (
    id SERIAL PRIMARY KEY,
    document_id INT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    chunk_index INT NOT NULL,
    page INT NOT NULL,
    content TEXT NOT NULL,
    embedding VECTOR(1536) NOT NULL
);

CREATE INDEX IF NOT EXISTS chunks_embedding_idx
    ON chunks USING hnsw (embedding vector_cosine_ops);
"""

def init_db():
    with psycopg.connect(settings.database_url, autocommit=True) as conn:
        conn.execute(SCHEMA)

def connect():
    conn = psycopg.connect(settings.database_url, autocommit=True)
    register_vector(conn)
    return conn