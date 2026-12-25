"""create family_links, family_invites and devices

Revision ID: 0002
Revises: 0001

Only adds tables. Nothing in the existing ones changes.
"""

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

CREATE_TABLES = """
create table public.family_links (
    family_member_id bigint primary key references public.family_members (id) on delete cascade,
    owner_id uuid not null references auth.users (id) on delete cascade,
    user_id uuid not null references auth.users (id) on delete cascade,
    joined_at timestamptz not null default now(),
    unique (owner_id, user_id),
    check (owner_id <> user_id)
);
create index family_links_user_id_idx on public.family_links (user_id);

create table public.family_invites (
    family_member_id bigint primary key references public.family_members (id) on delete cascade,
    code_hash text not null unique,
    expires_at timestamptz not null,
    created_at timestamptz not null default now()
);

create table public.devices (
    id bigint generated always as identity primary key,
    user_id uuid not null references auth.users (id) on delete cascade,
    expo_push_token text not null unique,
    platform text not null check (platform in ('ios', 'android')),
    created_at timestamptz not null default now(),
    last_seen_at timestamptz not null default now()
);
create index devices_user_id_idx on public.devices (user_id);
"""

# With no policies, Supabase's own web API can't read or change these tables at all.
# Only this backend can.
ENABLE_SECURITY = """
alter table public.family_links enable row level security;
alter table public.family_invites enable row level security;
alter table public.devices enable row level security;
"""


def upgrade() -> None:
    op.execute(CREATE_TABLES)
    op.execute(ENABLE_SECURITY)


def downgrade() -> None:
    op.execute("drop table public.devices, public.family_invites, public.family_links")
