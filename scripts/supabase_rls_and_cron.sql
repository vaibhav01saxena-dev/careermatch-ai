-- CareerMatch AI — Supabase RLS Lockdown & 5-Minute Scheduled Cleanup
-- Run AFTER Alembic migrations (0001 -> 0006_serverless_cleanup_tracking).
-- Zero secrets are stored in this file; CRON_SECRET lives in Supabase Vault.

-- 1. Enable Row Level Security (RLS) on every application table with NO public policies.
--    This blocks all Supabase Data API (anon / authenticated) access while keeping
--    backend SQLAlchemy connections (database owner role) fully functional.
ALTER TABLE public.alembic_version ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.resumes ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.job_descriptions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.matching_analyses ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.skill_gaps ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.resume_improvement_reports ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.demo_sessions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.rate_limit_buckets ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.pending_uploads ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.pending_storage_deletions ENABLE ROW LEVEL SECURITY;

-- 2. Enable pg_cron and pg_net extensions (included on Supabase Free).
CREATE EXTENSION IF NOT EXISTS pg_cron;
CREATE EXTENSION IF NOT EXISTS pg_net;

-- 3. Before running the schedule block below, insert your Vercel CRON_SECRET into Vault once:
--    SELECT vault.create_secret('<YOUR_CRON_SECRET>', 'careermatch_cron_secret');
--
--    Then schedule expired-session & private PDF cleanup every 5 minutes:
--    SELECT cron.schedule(
--      'careermatch-cleanup-5m',
--      '*/5 * * * *',
--      $$
--      SELECT net.http_get(
--        url := 'https://careermatch-ai-theta.vercel.app/api/v1/sessions/cleanup',
--        headers := jsonb_build_object(
--          'Authorization',
--          'Bearer ' || (
--            SELECT decrypted_secret
--            FROM vault.decrypted_secrets
--            WHERE name = 'careermatch_cron_secret'
--            LIMIT 1
--          )
--        ),
--        timeout_milliseconds := 25000
--      );
--      $$
--    );
