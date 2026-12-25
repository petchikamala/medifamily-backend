"""create sos_alerts and sos_recipients

Revision ID: 0003
Revises: 0002

Only adds tables. Nothing in the existing ones changes.
"""

from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

CREATE_TABLES = """
create table public.sos_alerts (
    id bigint generated always as identity primary key,
    user_id uuid not null references auth.users (id) on delete cascade,
    sender_name text not null,
    phone text,
    blood_group text,
    existing_diseases text not null default '',
    message text not null,
    created_at timestamptz not null default now(),
    resolved_at timestamptz,
    resolved_by uuid references auth.users (id) on delete set null
);
create index sos_alerts_user_id_created_at_idx on public.sos_alerts (user_id, created_at desc);
create index sos_alerts_resolved_by_idx on public.sos_alerts (resolved_by);

create table public.sos_recipients (
    alert_id bigint not null references public.sos_alerts (id) on delete cascade,
    user_id uuid not null references auth.users (id) on delete cascade,
    name text not null,
    sender_relation text not null,
    phones_alerted integer not null default 0 check (phones_alerted >= 0),
    primary key (alert_id, user_id)
);
create index sos_recipients_user_id_idx on public.sos_recipients (user_id);
"""

# With no policies, Supabase's own web API can't read or change these tables at all.
# Only this backend can.
ENABLE_SECURITY = """
alter table public.sos_alerts enable row level security;
alter table public.sos_recipients enable row level security;
"""


def upgrade() -> None:
    op.execute(CREATE_TABLES)
    op.execute(ENABLE_SECURITY)


def downgrade() -> None:
    op.execute("drop table public.sos_recipients, public.sos_alerts")
