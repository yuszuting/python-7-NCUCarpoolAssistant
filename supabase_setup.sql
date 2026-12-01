create table if not exists public.app_data (
    name text primary key check (name in ('trips', 'users')),
    data jsonb not null
);

alter table public.app_data enable row level security;

revoke all on table public.app_data from anon, authenticated;
grant select, insert, update, delete on table public.app_data to service_role;
