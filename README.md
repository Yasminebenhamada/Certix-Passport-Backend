# Certix Passport — Backend BEYREM

## Prerequisites

Install the following tools:

- Git
- Docker Desktop
- Python
- Poetry

## 1. Clone the project

```bash
git clone https://github.com/beyremagrebi/certix_passport_server.git
cd certix-passport
```

Replace `https://github.com/beyremagrebi/certix_passport_server.git` with the actual Git repository URL.

## 2. Configure the root `.env`

Create a `.env` file in the project root, next to `docker-compose.yml`:

```env
POSTGRES_DB=certix_dev
POSTGRES_USER=certix
POSTGRES_PASSWORD=your_local_password
GATEWAY_SHARED_SECRET=generate_a_long_random_hex_secret
```

Use the same PostgreSQL password in the User Service `.env`. Generate a
gateway secret with `openssl rand -hex 32` and set the same value in the root
`.env` and `services/user-service/.env`.

## 3. Start Docker services

From the project root, run:

```bash
docker compose up -d db gateway
```

Check that PostgreSQL is running:

```bash
docker compose ps
```

## 4. Create the database if it does not exist

Run this command from the project root:

```bash
docker compose run --rm ensure-db
```

This checks whether `certix_dev` exists. If it does not exist, it creates the database.

## 5. Configure the User Service `.env`

Go to the User Service directory:

```bash
cd services/user-service
```

Create a `.env` file in this directory:

```env
PORT=8001

# Database
DATABASE_URL=postgresql+psycopg://certix:your_local_password@127.0.0.1:5432/certix_dev

# Application
SECRET_KEY=replace_with_a_secure_random_secret

# JWT
JWT_SECRET_KEY=replace_with_a_secure_random_secret
JWT_ACCESS_TOKEN_EXPIRES_MINUTES=15
JWT_REFRESH_TOKEN_EXPIRES_DAYS=30
GATEWAY_SHARED_SECRET=the_same_value_as_in_the_root_env
PROFILE_PHOTO_STORAGE_DIR=./storage/profile-photos
PROFILE_PHOTO_MAX_BYTES=5242880
PROFILE_PHOTO_MAX_WIDTH=2048
PROFILE_PHOTO_MAX_HEIGHT=2048
PROFILE_PHOTO_ALLOWED_FORMATS=JPEG,PNG,WEBP

# Email action links
APP_BASE_URL=http://localhost:8080/api/users
FRONTEND_BASE_URL=http://localhost:3000
EMAIL_CONFIRMATION_EXPIRES_MINUTES=1440
PASSWORD_RESET_EXPIRES_MINUTES=60

# SMTP (fill these in when SMTP access is available)
SMTP_HOST=
SMTP_PORT=587
SMTP_USERNAME=
SMTP_PASSWORD=
SMTP_FROM_ADDRESS=
SMTP_FROM_NAME=Certix Passport
SMTP_USE_TLS=true
SMTP_USE_SSL=false
SMTP_TIMEOUT_SECONDS=10
```

Replace `your_local_password` with the same password used in the root `.env`.

Generate secure random secrets for `SECRET_KEY` and `JWT_SECRET_KEY`. Do not commit real secrets to Git.
Configure SMTP with your mail server's host, credentials, and a verified sender
address. Use STARTTLS on port 587 (`SMTP_USE_TLS=true`) or implicit TLS on port
465 (`SMTP_USE_SSL=true` and `SMTP_USE_TLS=false`).

## 6. Install dependencies

From `services/user-service`:

```bash
poetry install
```

On Windows, starting from the repository root, use:

```powershell
cd services\user-service
poetry install
```

## 7. Run database migrations

Run this from `services\user-service` (the directory containing
`pyproject.toml`):

```bash
poetry run flask --app app db upgrade
```

On Windows, starting from the repository root:

```powershell
cd services\user-service
poetry run flask --app app db upgrade
```

This applies the existing migrations and creates or updates the database tables.

If migrations have not been generated yet, create an initial migration before running `upgrade`:

```bash
poetry run flask --app app db migrate -m "Initial migration"
poetry run flask --app app db upgrade
```

Only generate a migration if the project does not already have the required migration files.

## 8. Start the User Service

```bash
poetry run user-service
```

On Windows, if you are at the repository root:

```powershell
cd services\user-service
poetry run user-service
```

The service should run on:

```text
http://127.0.0.1:8001
```

Use the actual routes defined in the application to test the API.
Protected requests should go through `http://localhost:8080`; the gateway
validates access and refresh tokens and forwards trusted identity headers to
the User Service. The User Service port must remain reachable only by the
gateway, and the shared gateway secret must match in both environment files.

### Profile photo upload

Authenticated clients can upload a profile photo as multipart form data:

```text
POST http://localhost:8080/api/users/users/me/profile-photo
Authorization: Bearer <access_token>
Content-Type: multipart/form-data
photo=<image>
```

Send authenticated API requests through the gateway at `http://localhost:8080`.
The service validates the image bytes, format, file size, and dimensions before
storing it in the configured file store. The response contains an opaque
`asset_ref`; the internal storage path is never exposed.

### Email confirmation and password reset

These authentication endpoints are accessed through the gateway:

- `POST /api/users/auth/register` creates an unconfirmed account and sends a
  confirmation email. It does not issue JWTs.
- `GET /api/users/auth/confirm-email?token=...` consumes the single-use
  confirmation link.
- `POST /api/users/auth/resend-confirmation` accepts `{"email":"..."}` and
  returns a generic response.
- Login, token refresh, and authenticated requests require a confirmed email.
  Existing accounts are marked confirmed by the migration.
- `POST /api/users/auth/forgot-password` accepts `{"email":"..."}` and returns
  the same response whether or not the account exists.
- The reset email links to `FRONTEND_BASE_URL/reset-password?token=...`. The
  client submits `{"token":"...","new_password":"..."}` to
  `POST /api/users/auth/reset-password`.

Reset requests are allowed for unconfirmed accounts, but resetting a password
does not confirm the email. Password-reset tokens expire after the configured
interval and are single-use; completing a reset revokes the user's refresh
tokens.

## Quick Start

For subsequent starts, from the project root:

```bash
docker compose up -d db
docker compose run --rm ensure-db
```

Then start the User Service:

```bash
cd services/user-service
poetry run flask --app app db upgrade
poetry run user-service
```

## Stop Docker services

From the project root:

```bash
docker compose stop
```

To stop and remove the containers without deleting the database volume:

```bash
docker compose down
```

**Important:** Do not use `docker compose down -v` unless you intentionally want to delete the PostgreSQL volume and its stored data.
