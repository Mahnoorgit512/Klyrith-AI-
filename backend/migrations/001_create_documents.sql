
CREATE TABLE IF NOT EXISTS documents (
    document_id TEXT PRIMARY KEY,
    user_id VARCHAR(255) NOT NULL,
    source TEXT NOT NULL,
    file_name TEXT NOT NULL,
    file_type VARCHAR(20) NOT NULL,
    content_hash VARCHAR(64),
    chunk_count INTEGER NOT NULL DEFAULT 0,
    status VARCHAR(30) NOT NULL DEFAULT 'pending',
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_documents_user_id
ON documents(user_id);

CREATE INDEX IF NOT EXISTS idx_documents_content_hash
ON documents(content_hash);
