create table if not exists public.investlab_responses (
 respondent_id text primary key,
 received_at timestamptz not null default now(),
 payload jsonb not null
);
alter table public.investlab_responses enable row level security;
revoke all on public.investlab_responses from anon, authenticated;
grant select, insert, update, delete on public.investlab_responses to service_role;
