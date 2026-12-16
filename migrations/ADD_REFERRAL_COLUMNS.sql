-- Migration: Add referral system columns to users table
-- Run this migration to add referral functionality

-- Add referral code column (unique, nullable for existing users)
ALTER TABLE users ADD COLUMN IF NOT EXISTS referral_code VARCHAR(20);
CREATE UNIQUE INDEX IF NOT EXISTS idx_user_referral_code ON users(referral_code) WHERE referral_code IS NOT NULL;

-- Add referred_by_id column (foreign key to users table)
ALTER TABLE users ADD COLUMN IF NOT EXISTS referred_by_id UUID;
ALTER TABLE users ADD CONSTRAINT IF NOT EXISTS fk_user_referred_by 
    FOREIGN KEY (referred_by_id) REFERENCES users(id) ON DELETE SET NULL;

-- Add referral count column
ALTER TABLE users ADD COLUMN IF NOT EXISTS referral_count INTEGER DEFAULT 0 NOT NULL;

-- Add referral rewards claimed column
ALTER TABLE users ADD COLUMN IF NOT EXISTS referral_rewards_claimed INTEGER DEFAULT 0 NOT NULL;

-- Generate referral codes for existing users (optional)
-- This can be done via the application when users first access their referral code

