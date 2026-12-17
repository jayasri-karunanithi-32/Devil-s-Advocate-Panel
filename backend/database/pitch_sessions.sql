-- User-scoped pitch sessions table for Devil's Advocate Panel
-- Run in Supabase SQL Editor. Enforces per-user isolation via Row Level Security.

CREATE TABLE IF NOT EXISTS public.pitch_sessions (
    id TEXT PRIMARY KEY,
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    status TEXT NOT NULL DEFAULT 'active',
    current_round INTEGER NOT NULL DEFAULT 1,
    max_rounds INTEGER NOT NULL DEFAULT 4,
    pitch JSONB NOT NULL,
    messages JSONB NOT NULL DEFAULT '[]'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_pitch_sessions_user_updated
    ON public.pitch_sessions (user_id, updated_at DESC);

ALTER TABLE public.pitch_sessions ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "Users can view their own pitch sessions" ON public.pitch_sessions;
CREATE POLICY "Users can view their own pitch sessions"
    ON public.pitch_sessions
    FOR SELECT
    TO authenticated
    USING (auth.uid() = user_id);

DROP POLICY IF EXISTS "Users can insert their own pitch sessions" ON public.pitch_sessions;
CREATE POLICY "Users can insert their own pitch sessions"
    ON public.pitch_sessions
    FOR INSERT
    TO authenticated
    WITH CHECK (auth.uid() = user_id);

DROP POLICY IF EXISTS "Users can update their own pitch sessions" ON public.pitch_sessions;
CREATE POLICY "Users can update their own pitch sessions"
    ON public.pitch_sessions
    FOR UPDATE
    TO authenticated
    USING (auth.uid() = user_id)
    WITH CHECK (auth.uid() = user_id);

DROP POLICY IF EXISTS "Users can delete their own pitch sessions" ON public.pitch_sessions;
CREATE POLICY "Users can delete their own pitch sessions"
    ON public.pitch_sessions
    FOR DELETE
    TO authenticated
    USING (auth.uid() = user_id);
