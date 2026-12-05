-- Optional PostgreSQL bootstrap for PKGE.
-- The application creates its own tables on startup; this file only enables
-- extensions that improve text search. Safe to run more than once.
CREATE EXTENSION IF NOT EXISTS pg_trgm;
