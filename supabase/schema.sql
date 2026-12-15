-- Apply in Supabase SQL Editor before pointing DATABASE_URL at Supabase PostgreSQL.
create table if not exists public.profiles (
  user_id text primary key,
  name varchar(80) not null default '',
  email text not null,
  focus_areas json not null default '[]'::json,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
alter table public.profiles add column if not exists name varchar(80) not null default '';
alter table public.profiles add column if not exists updated_at timestamptz not null default now();
alter table public.profiles add column if not exists focus_areas json not null default '[]'::json;
create index if not exists profiles_email_idx on public.profiles(email);

-- Local backend-issued guest sessions are stored hashed and are not exposed
-- through the Supabase client API.
create table if not exists public.guest_sessions (
  token_hash varchar(64) primary key,
  user_id varchar(36) not null,
  expires_at timestamptz not null,
  created_at timestamptz not null default now()
);
create index if not exists guest_sessions_user_idx on public.guest_sessions(user_id);
alter table public.guest_sessions enable row level security;
revoke all on table public.guest_sessions from anon, authenticated;

create table if not exists public.assessments (
  id serial primary key, user_id text not null,
  prompt text not null, instructions text default '', created_at timestamptz not null default now(),
  response text default '', overall_score integer,
  skill_scores jsonb not null default '{}'::jsonb, feedback jsonb not null default '{}'::jsonb
);
create index if not exists assessments_user_created_idx on public.assessments(user_id,created_at desc);

create table if not exists public.assessment_questions (
  id serial primary key,
  assessment_id integer not null references public.assessments(id) on delete cascade,
  user_id text not null, position integer not null default 0,
  prompt text not null, instructions text not null default ''
);
create index if not exists assessment_questions_owner_idx on public.assessment_questions(user_id,assessment_id);

create table if not exists public.assessment_responses (
  id serial primary key,
  assessment_id integer not null references public.assessments(id) on delete cascade,
  user_id text not null, answer text not null, transcript text, audio_reference text,
  overall_score integer, skill_scores jsonb not null default '{}'::jsonb,
  evaluation jsonb not null default '{}'::jsonb, created_at timestamptz not null default now()
);
create index if not exists assessment_responses_owner_idx on public.assessment_responses(user_id,created_at desc);

create table if not exists public.evaluation_reports (
  id serial primary key,
  response_id integer not null unique references public.assessment_responses(id) on delete cascade,
  user_id text not null, report jsonb not null, created_at timestamptz not null default now()
);
create index if not exists evaluation_reports_owner_idx on public.evaluation_reports(user_id,created_at desc);

create table if not exists public.skill_progress (
  id serial primary key, user_id text not null, skill text not null,
  latest_score integer not null, updated_at timestamptz not null default now(),
  unique(user_id,skill)
);

create table if not exists public.lessons (
  id serial primary key, user_id text not null, topic text not null,
  content jsonb not null, created_at timestamptz not null default now(), unique(user_id,topic)
);

create table if not exists public.lesson_progress (
  id serial primary key, user_id text not null, topic text not null,
  lesson_id integer references public.lessons(id) on delete cascade,
  completed integer not null default 0, content jsonb not null default '{}'::jsonb,
  updated_at timestamptz not null default now(), unique(user_id,topic)
);
alter table public.lesson_progress add column if not exists lesson_id integer references public.lessons(id) on delete cascade;
alter table public.lesson_progress add column if not exists content jsonb not null default '{}'::jsonb;
alter table public.lesson_progress add column if not exists completed integer not null default 0;

create table if not exists public.daily_tasks (
  id serial primary key, user_id text not null, title text not null,
  completed integer not null default 0, created_at timestamptz not null default now()
);
create index if not exists daily_tasks_owner_idx on public.daily_tasks(user_id,created_at desc);

create table if not exists public.roleplays (
  id serial primary key, user_id text not null, scenario text not null,
  messages jsonb not null default '[]'::jsonb, created_at timestamptz not null default now()
);
create index if not exists roleplays_owner_idx on public.roleplays(user_id,created_at desc);

create table if not exists public.roleplay_messages (
  id serial primary key,
  roleplay_id integer not null references public.roleplays(id) on delete cascade,
  user_id text not null, speaker text not null, text text not null,
  evaluation jsonb, created_at timestamptz not null default now()
);
create index if not exists roleplay_messages_owner_idx on public.roleplay_messages(user_id,roleplay_id,created_at);

create table if not exists public.weekly_reports (
  id serial primary key, user_id text not null, week_start timestamptz not null,
  report jsonb not null, created_at timestamptz not null default now(), unique(user_id,week_start)
);

-- All user-owned rows are protected for direct authenticated Supabase access.
do $$ declare t text; begin
  foreach t in array array['profiles','assessments','assessment_questions','assessment_responses','evaluation_reports','skill_progress','lessons','lesson_progress','daily_tasks','roleplays','roleplay_messages','weekly_reports'] loop
    execute format('alter table public.%I enable row level security',t);
    execute format('drop policy if exists %I on public.%I', 'owner access '||t,t);
    execute format('create policy %I on public.%I for all using (auth.uid()::text = user_id) with check (auth.uid()::text = user_id)', 'owner access '||t,t);
  end loop;
end $$;
