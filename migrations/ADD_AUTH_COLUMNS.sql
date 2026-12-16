-- Add missing auth_provider and provider_id columns to users table
-- Run this SQL directly on your database if migrations aren't working

-- Check if columns exist first (PostgreSQL)
DO $$ 
BEGIN
    -- Add auth_provider column if it doesn't exist
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_name = 'users' AND column_name = 'auth_provider'
    ) THEN
        ALTER TABLE users ADD COLUMN auth_provider VARCHAR(50) NULL;
        RAISE NOTICE 'Added auth_provider column';
    ELSE
        RAISE NOTICE 'auth_provider column already exists';
    END IF;

    -- Add provider_id column if it doesn't exist
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_name = 'users' AND column_name = 'provider_id'
    ) THEN
        ALTER TABLE users ADD COLUMN provider_id VARCHAR(255) NULL;
        RAISE NOTICE 'Added provider_id column';
    ELSE
        RAISE NOTICE 'provider_id column already exists';
    END IF;
END $$;





