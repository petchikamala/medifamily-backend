# medifamily-backend

The Python API for the [MediFamily app](https://github.com/petchikamala/medifamily).
It uses [FastAPI](https://fastapi.tiangolo.com) for the API and [Supabase](https://supabase.com)
for the Postgres database and user login.

## Setup

You need [uv](https://docs.astral.sh/uv/getting-started/installation/) (Python's npm) and a
Supabase project.

1. Install the packages. uv also installs the right Python version.

   ```sh
   uv sync
   ```

2. Create your `.env` file, then fill in `DATABASE_URL` and `SUPABASE_URL`. The comments in the
   file say where to find each one. Use the **session pooler** string, because Supabase's direct
   connection doesn't work on IPv4-only networks.

   ```sh
   cp .env.example .env
   ```

3. Create the tables in Supabase. If `profiles`, `family_members` and `uploads` are already
   there, this leaves them alone and only records the migration as done.

   ```sh
   uv run alembic upgrade head
   ```

4. Start the API. It restarts when you save a file, like nodemon.

   ```sh
   uv run uvicorn app.main:app --reload
   ```

Open <http://localhost:8000/health/db>. If it says `"database": "connected"`, Supabase is working.
<http://localhost:8000/docs> lists every endpoint and lets you try them.

## Endpoints

| Endpoint | Login needed | What it does |
| --- | --- | --- |
| `GET /health` | No | Checks that the API is running |
| `GET /health/db` | No | Checks the connection to Supabase |
| `GET /api/v1/me` | Yes | Returns your profile |
| `PATCH /api/v1/me` | Yes | Changes your profile. Send only the fields you want to change |

## How login works

1. The app signs the user up or in with Supabase Auth, using `supabase-js`.
2. Supabase gives the app an access token.
3. The app sends it to this API as `Authorization: Bearer <token>`.
4. `app/core/security.py` checks the token against Supabase's public keys.

If every token gets a 401, look at **JWT signing keys** in the Supabase dashboard. The key in use
must be ECC (P-256) or RSA. The old shared secret (HS256) isn't supported here.

## Tables

| Table | What it holds | Endpoints yet? |
| --- | --- | --- |
| `profiles` | One row per user. A trigger adds it when someone signs up | Yes, `/api/v1/me` |
| `family_members` | People the user looks after. The user's own row has the relation `You` | No |
| `uploads` | Details of saved health files. The files go in Supabase Storage | No |

The API connects as the owner of these tables, so Supabase's row level security rules don't limit
it. Every query must filter by the logged-in user's id.

The `medical-uploads` storage bucket and its rules were set up in the Supabase dashboard and
aren't part of the migrations.

## Folders

| Path | What goes there | In a MERN app |
| --- | --- | --- |
| `app/main.py` | Creates the app and adds the routers | `app.js` |
| `app/core/` | Settings and the login check | config, auth middleware |
| `app/db/` | The database connection | `mongoose.connect` |
| `app/models/` | Database tables | Mongoose models |
| `app/schemas/` | Request and response shapes | Zod or Joi schemas |
| `app/routers/` | Endpoints | Express routes |
| `app/services/` | Logic shared by routes, such as AI chat and SOS | services |
| `migrations/` | Versioned changes to the tables | none |
| `tests/` | Tests | Jest tests |

## Adding a table

1. Add a model in `app/models/` and import it in `app/models/__init__.py`.
2. Generate a migration: `uv run alembic revision --autogenerate -m "create members"`
3. Read the new file in `migrations/versions/`, and turn on row level security for the table, as
   the first migration does. A test fails if you forget.
4. Apply it: `uv run alembic upgrade head`

## Tests

The tests use a throwaway Postgres in Docker, never your Supabase database.

```sh
docker compose up -d --wait
uv run pytest
uv run ruff check .
uv run ruff format .
```
