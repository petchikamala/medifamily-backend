"""create profiles, family_members and uploads

Revision ID: 0001
Revises:

The tables were first made in the Supabase dashboard, and this is a copy of them. If they
already exist, this migration leaves them alone and only records that it has run.
"""

import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

TABLES = {"profiles", "family_members", "uploads"}

HEALTH_COLUMNS = """
    age numeric(4,1) check (age is null or (age > 0 and age <= 120)),
    height_cm numeric(5,1) check (height_cm is null or (height_cm >= 30 and height_cm <= 260)),
    weight_kg numeric(5,1) check (weight_kg is null or (weight_kg >= 2 and weight_kg <= 350)),
    blood_group text check (
        blood_group is null or blood_group = ''
        or blood_group in ('A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-')
    ),
    existing_diseases text not null default '',
"""

CREATE_TABLES = f"""
create table public.profiles (
    id uuid primary key references auth.users (id) on delete cascade,
    full_name text not null default '',
    email text not null default '',
    phone text,
    photo_path text,
    reminders_enabled boolean not null default true,
    {HEALTH_COLUMNS}
    tour_completed boolean not null default false,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

create table public.family_members (
    id bigint generated always as identity primary key,
    user_id uuid not null references auth.users (id) on delete cascade,
    name text not null check (char_length(trim(name)) > 0),
    relation text not null check (
        relation in ('You', 'Mother', 'Father', 'Child', 'Spouse', 'Sibling', 'Other')
    ),
    phone text,
    photo_path text,
    {HEALTH_COLUMNS}
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);
create index family_members_user_id_created_at_idx
    on public.family_members (user_id, created_at);
create unique index family_members_one_primary_per_user_idx
    on public.family_members (user_id) where relation = 'You';

create table public.uploads (
    id bigint generated always as identity primary key,
    user_id uuid not null references auth.users (id) on delete cascade,
    family_member_id bigint references public.family_members (id) on delete set null,
    member_name text not null default 'Family',
    file_name text not null check (char_length(trim(file_name)) > 0),
    size_bytes bigint not null check (size_bytes >= 0),
    kind text not null check (kind in ('Camera', 'Photo', 'Lab Document', 'File')),
    mime_type text,
    storage_bucket text not null default 'medical-uploads',
    storage_path text not null unique,
    uploaded_at timestamptz not null default now()
);
create index uploads_family_member_id_idx on public.uploads (family_member_id);
create index uploads_user_id_uploaded_at_idx on public.uploads (user_id, uploaded_at desc);
"""

CREATE_TRIGGERS = """
create function public.set_updated_at() returns trigger
language plpgsql set search_path to '' as $$
begin
  new.updated_at = now();
  return new;
end;
$$;
create trigger profiles_set_updated_at before update on public.profiles
    for each row execute function public.set_updated_at();
create trigger family_members_set_updated_at before update on public.family_members
    for each row execute function public.set_updated_at();

-- Creates a profile when someone signs up.
create function public.handle_new_user() returns trigger
language plpgsql security definer set search_path to '' as $$
begin
  insert into public.profiles (id, full_name, email, photo_path)
  values (
    new.id,
    coalesce(
      nullif(trim(new.raw_user_meta_data ->> 'full_name'), ''),
      nullif(trim(new.raw_user_meta_data ->> 'name'), ''),
      split_part(coalesce(new.email, ''), '@', 1)
    ),
    coalesce(new.email, ''),
    nullif(
      coalesce(
        new.raw_user_meta_data ->> 'avatar_url',
        new.raw_user_meta_data ->> 'picture'
      ),
      ''
    )
  )
  on conflict (id) do nothing;

  return new;
end;
$$;
revoke execute on function public.handle_new_user() from public, anon, authenticated;
create trigger on_auth_user_created after insert on auth.users
    for each row execute function public.handle_new_user();
"""

# These rules apply to apps that use Supabase's own web API. This backend connects as the
# owner of the tables, which skips them, so its code must check who owns each row.
CREATE_POLICIES = """
alter table public.profiles enable row level security;
alter table public.family_members enable row level security;
alter table public.uploads enable row level security;

create policy "Users can view own profile" on public.profiles
    for select to authenticated using ((select auth.uid()) = id);
create policy "Users can insert own profile" on public.profiles
    for insert to authenticated with check ((select auth.uid()) = id);
create policy "Users can update own profile" on public.profiles
    for update to authenticated
    using ((select auth.uid()) = id) with check ((select auth.uid()) = id);

create policy "Users can view own family members" on public.family_members
    for select to authenticated using ((select auth.uid()) = user_id);
create policy "Users can insert own family members" on public.family_members
    for insert to authenticated with check ((select auth.uid()) = user_id);
create policy "Users can update own family members" on public.family_members
    for update to authenticated
    using ((select auth.uid()) = user_id) with check ((select auth.uid()) = user_id);
create policy "Users can delete own non-primary family members" on public.family_members
    for delete to authenticated using ((select auth.uid()) = user_id and relation <> 'You');

create policy "Users can view own uploads" on public.uploads
    for select to authenticated using ((select auth.uid()) = user_id);
create policy "Users can insert own uploads" on public.uploads
    for insert to authenticated with check (
        (select auth.uid()) = user_id
        and (family_member_id is null or exists (
            select 1 from public.family_members fm
            where fm.id = uploads.family_member_id and fm.user_id = (select auth.uid())
        ))
    );
create policy "Users can update own uploads" on public.uploads
    for update to authenticated
    using ((select auth.uid()) = user_id)
    with check (
        (select auth.uid()) = user_id
        and (family_member_id is null or exists (
            select 1 from public.family_members fm
            where fm.id = uploads.family_member_id and fm.user_id = (select auth.uid())
        ))
    );
create policy "Users can delete own uploads" on public.uploads
    for delete to authenticated using ((select auth.uid()) = user_id);
"""


def upgrade() -> None:
    # Keeps Supabase's web API away from the table where Alembic tracks migrations.
    op.execute("alter table alembic_version enable row level security")

    existing = TABLES & set(sa.inspect(op.get_bind()).get_table_names(schema="public"))
    if existing == TABLES:
        return
    if existing:
        raise RuntimeError(f"Only some of the tables exist: {', '.join(sorted(existing))}")
    op.execute(CREATE_TABLES)
    op.execute(CREATE_TRIGGERS)
    op.execute(CREATE_POLICIES)


def downgrade() -> None:
    # This would delete everyone's data, so do it by hand if you really mean to.
    raise RuntimeError("The first migration can't be undone")
