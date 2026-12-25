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
| `GET /api/v1/family-members` | Yes | Lists your family members |
| `POST /api/v1/family-members` | Yes | Adds a family member |
| `GET`, `PATCH`, `DELETE /api/v1/family-members/{id}` | Yes | Reads, changes or deletes one |
| `POST /api/v1/family-members/{id}/invite` | Yes | Makes an invite code for them |
| `DELETE /api/v1/family-members/{id}/link` | Yes | Disconnects their login from your list |
| `POST /api/v1/invites/preview` | Yes | Shows who an invite is from and who will see your details |
| `POST /api/v1/invites/accept` | Yes | Joins that family |
| `GET /api/v1/families` | Yes | Lists families you joined, with everyone's details |
| `DELETE /api/v1/families/{family_member_id}` | Yes | Leaves a family |
| `POST /api/v1/devices` | Yes | Saves this phone for push notifications |
| `POST /api/v1/devices/remove` | Yes | Removes this phone. Call it before logging out |
| `POST /api/v1/sos` | Yes | Sends an SOS to your family's phones |
| `GET /api/v1/sos` | Yes | Lists the last 50 alerts you sent or received |
| `POST /api/v1/sos/{id}/resolve` | Yes | Marks an alert as dealt with, for everyone |
| `GET /api/v1/uploads` | Yes | Lists your files, newest first. Filter with `?family_member_id=` |
| `POST /api/v1/uploads` | Yes | Saves the details of a file |
| `GET`, `PATCH`, `DELETE /api/v1/uploads/{id}` | Yes | Reads, changes or deletes one |

There is no endpoint to create or delete a profile. Supabase creates it at signup, and it goes
away when the user is deleted.

### Uploading a file

1. The app uploads the file to the `medical-uploads` bucket with `supabase-js`. The path must start
   with the user's id, such as `<user id>/blood-test.pdf`.
2. The app sends that path and the file's details to `POST /api/v1/uploads`.

Deleting an upload here removes only its details. The app deletes the file with `supabase-js`.

### Family members with their own login

1. The user adds a family member and calls `POST /api/v1/family-members/{id}/invite`. The code works
   once, for 7 days. Asking again replaces it.
2. The member signs up in the app, and sends the code to `/invites/preview`, then `/invites/accept`.
3. Everyone who has joined can see the health details and phone numbers of the whole family. They can
   only change their own, with `PATCH /api/v1/me`. The user who made the family can change anyone's.

After joining, a member's profile is the only copy of their health details. Blanks in it are filled
from the family list when they join. Members without a login, such as a young child, work as before.
Uploads and photos aren't shared.

### SOS alerts

1. The app calls `POST /api/v1/sos`, with an optional `note`.
2. The API finds everyone with their own login in the user's family, and in families the user joined.
3. It sends a notification to each of their phones in `devices`, through
   [Expo's push service](https://docs.expo.dev/push-notifications/sending-notifications/). There is
   no key to set up here. Android phones need the Firebase key uploaded to Expo, not to this API.
4. The answer lists who was alerted. `phones_alerted: 0` means no notification went to that person,
   so the app should call or text them.

The app should start the phone call without waiting for the answer. The notification shows the
sender's blood group and conditions, also on a locked phone, like the app's own SOS does.

Expo accepting a notification doesn't prove that it arrived. The API doesn't check Expo's delivery
receipts, so a wrong Firebase or Apple setup isn't noticed here. Test it with real phones.

## How login works

1. The app signs the user up or in with Supabase Auth, using `supabase-js`.
2. Supabase gives the app an access token.
3. The app sends it to this API as `Authorization: Bearer <token>`.
4. `app/core/security.py` checks the token against Supabase's public keys.

If every token gets a 401, look at **JWT signing keys** in the Supabase dashboard. The key in use
must be ECC (P-256) or RSA. The old shared secret (HS256) isn't supported here.

## Tables

| Table | What it holds |
| --- | --- |
| `profiles` | One row per user. A trigger adds it when someone signs up |
| `family_members` | People the user looks after. The user's own row has the relation `You` |
| `family_links` | Which login belongs to which family member, once they join |
| `family_invites` | Invite codes waiting to be used, saved only as a hash |
| `devices` | Push tokens of the phones each user is logged in on |
| `sos_alerts` | SOS alerts, with the sender's details as they were at that moment |
| `sos_recipients` | Who each alert was sent to, and how many of their phones |
| `uploads` | Details of saved health files. The files go in Supabase Storage |

The API connects as the owner of these tables, so Supabase's row level security rules don't limit
it. Every query must filter by the logged-in user's id, or check `family_links`.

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

## Hosting on AWS Lambda

`app/lambda_handler.py` lets Lambda run the same app.

`.github/workflows/deploy.yml` runs the tests on every pull request. After every push to `main`, it
also builds the zip, uploads it to Lambda and checks that `/health` answers. GitHub signs in to AWS
with a short-lived token, so no AWS keys are stored. The files in `deploy/` are the AWS role's
rules: only the `main` branch of this repo can use it, and only to update this function.

To upload by hand instead, run `./scripts/build_lambda.sh`. Then pick `build/medifamily-api.zip` in
the Lambda console, under **Code > Upload from > .zip file**.

| Lambda setting | Value |
| --- | --- |
| Type | Event Function (it has a monthly free tier) |
| Runtime and architecture | Python 3.13, x86_64 |
| Handler | `app.lambda_handler.handler` |
| Memory and timeout | 512 MB, 30 seconds |
| Function URL | Auth type `NONE`, with CORS left off because FastAPI handles it |
| Environment variables | `DATABASE_URL`, `SUPABASE_URL` and, for a website, `CORS_ORIGINS` |

On Lambda, use Supabase's **transaction pooler** string (port 6543) for `DATABASE_URL`, with
`?sslmode=require` at the end. Keep the session pooler (port 5432) in your local `.env`, and run
migrations from your computer.

## Tests

The tests use a throwaway Postgres in Docker, never your Supabase database.

```sh
docker compose up -d --wait
uv run pytest
uv run ruff check .
uv run ruff format .
```
