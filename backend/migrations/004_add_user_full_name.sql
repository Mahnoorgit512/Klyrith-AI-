
ALTER TABLE app_users
ADD COLUMN IF NOT EXISTS full_name VARCHAR(100);

UPDATE app_users
SET full_name = 'Klyrith User'
WHERE full_name IS NULL;

ALTER TABLE app_users
ALTER COLUMN full_name SET NOT NULL;
