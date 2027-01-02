-- Answers to the taste questions new users get (app/taste_quiz.py). Run once in
-- Supabase -> SQL Editor, before deploying the code that uses it. Safe to run more than once.
-- NULL means the question was skipped. An empty list means "any" or "nothing".
alter table public.profiles
    add column if not exists loved_movie_ids integer[],
    add column if not exists avoided_genres text[],
    add column if not exists preferred_eras text[],
    add column if not exists preferred_languages text[],
    -- When the quiz was finished, even if every question was skipped.
    add column if not exists taste_quiz_at timestamptz;
