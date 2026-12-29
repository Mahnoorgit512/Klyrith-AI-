CREATE TABLE IF NOT EXISTS document_chunks (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    document_id TEXT NOT NULL
        REFERENCES documents(document_id)
        ON DELETE CASCADE,

    chunk_index INTEGER NOT NULL,

    chunk_text TEXT NOT NULL,

    search_vector TSVECTOR GENERATED ALWAYS AS (
        to_tsvector('english', chunk_text)
    ) STORED,

    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT unique_document_chunk
        UNIQUE (document_id, chunk_index)
);

CREATE INDEX IF NOT EXISTS idx_document_chunks_search
    ON document_chunks
    USING GIN (search_vector);

CREATE INDEX IF NOT EXISTS idx_document_chunks_document
    ON document_chunks (document_id);