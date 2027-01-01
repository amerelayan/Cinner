-- Messages sent from the /feedback page. Run once in Supabase -> SQL Editor,
-- before deploying the code that uses it. Safe to run more than once.
create table if not exists public.feedback (
    id bigint generated always as identity primary key,
    -- Set only when the sender was logged in. Deleting the account deletes its messages.
    user_id uuid references auth.users (id) on delete cascade,
    message text not null check (char_length(message) between 1 and 2000),
    email text check (char_length(email) <= 254),
    created_at timestamptz not null default now()
);

create index if not exists feedback_created_at_idx on public.feedback (created_at);

-- Supabase exposes the public schema to browsers through its own API. With row level
-- security on, no policies, and no grants, only the backend and the dashboard can read this.
alter table public.feedback enable row level security;
revoke all on public.feedback from anon, authenticated;
