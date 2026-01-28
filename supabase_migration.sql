-- Requirements Extraction Tool Database Schema
-- Run this in your Supabase SQL Editor

-- Enable UUID extension if not already enabled
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Create requirements table
CREATE TABLE IF NOT EXISTS requirements (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    source_doc TEXT NOT NULL,
    page INTEGER,
    raw_text TEXT NOT NULL,
    extracted_text TEXT NOT NULL,
    is_complex BOOLEAN DEFAULT FALSE,
    format_smart TEXT,
    format_ears TEXT,
    references JSONB DEFAULT '[]'::jsonb,
    metadata JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Create indexes for better query performance
CREATE INDEX IF NOT EXISTS idx_requirements_source_doc ON requirements(source_doc);
CREATE INDEX IF NOT EXISTS idx_requirements_created_at ON requirements(created_at);
CREATE INDEX IF NOT EXISTS idx_requirements_is_complex ON requirements(is_complex);

-- Create a function to automatically update updated_at timestamp
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Create trigger to automatically update updated_at
CREATE TRIGGER update_requirements_updated_at
    BEFORE UPDATE ON requirements
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- Create a view for easy requirement statistics
CREATE OR REPLACE VIEW requirement_stats AS
SELECT 
    source_doc,
    COUNT(*) as total_requirements,
    SUM(CASE WHEN is_complex THEN 1 ELSE 0 END) as complex_requirements,
    SUM(CASE WHEN format_smart IS NOT NULL THEN 1 ELSE 0 END) as smart_formatted,
    SUM(CASE WHEN format_ears IS NOT NULL THEN 1 ELSE 0 END) as ears_formatted,
    MIN(created_at) as first_extracted,
    MAX(updated_at) as last_updated
FROM requirements
GROUP BY source_doc;

-- Comments for documentation
COMMENT ON TABLE requirements IS 'Stores extracted requirements from documents';
COMMENT ON COLUMN requirements.source_doc IS 'Name of the source document file';
COMMENT ON COLUMN requirements.page IS 'Page number where requirement was found';
COMMENT ON COLUMN requirements.raw_text IS 'Original text from document';
COMMENT ON COLUMN requirements.extracted_text IS 'Cleaned/extracted requirement text';
COMMENT ON COLUMN requirements.is_complex IS 'Whether requirement was originally complex and split';
COMMENT ON COLUMN requirements.format_smart IS 'SMART-formatted version of requirement';
COMMENT ON COLUMN requirements.format_ears IS 'EARS-formatted version of requirement';
COMMENT ON COLUMN requirements.references IS 'JSON array of referenced documents';
COMMENT ON COLUMN requirements.metadata IS 'Additional metadata about the requirement';