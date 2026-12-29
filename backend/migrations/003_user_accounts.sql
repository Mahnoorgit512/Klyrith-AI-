
-- ============================================
-- KLYRITH AI: USER ACCOUNT MIGRATION
-- ============================================

-- 1. Create the account table.
CREATE TABLE IF NOT EXISTS app_users (
    user_id VARCHAR(255) PRIMARY KEY,
    email VARCHAR(320) NOT NULL,
    password_hash TEXT NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

-- Emails must be unique, case-insensitively.
CREATE UNIQUE INDEX IF NOT EXISTS idx_app_users_email
ON app_users (LOWER(email));

-- 2. Add ownership to conversations.
ALTER TABLE conversations
ADD COLUMN IF NOT EXISTS user_id VARCHAR(255);

-- Existing conversations remain assigned to the legacy account.
UPDATE conversations
SET user_id = 'local_user'
WHERE user_id IS NULL;

ALTER TABLE conversations
ALTER COLUMN user_id SET DEFAULT 'local_user';

ALTER TABLE conversations
ALTER COLUMN user_id SET NOT NULL;

-- 3. Add ownership indexes.
CREATE INDEX IF NOT EXISTS idx_conversations_user_id
ON conversations (user_id);

CREATE INDEX IF NOT EXISTS idx_documents_user_id
ON documents (user_id);

CREATE INDEX IF NOT EXISTS idx_memories_user_id
ON memories (user_id);

-- 4. Index conversation message retrieval.
CREATE INDEX IF NOT EXISTS idx_messages_conversation_id
ON messages (conversation_id);
