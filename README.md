# Sangam: a sessions marketplace

People sign in with Google or GitHub, browse live sessions and book a seat. Creators publish sessions and see who has booked. Paid sessions go through Razorpay in test mode.

**Live site:** <https://sangam-sessions.onrender.com> (free hosting: after a quiet period the first visit takes about a minute)

**Stack:** React (Vite, TypeScript), Django + Django REST Framework, PostgreSQL, Redis, MinIO, Nginx, Docker Compose.

## Run it

You need [Docker](https://docs.docker.com/get-docker/) with Compose.

```bash
git clone <repository-url>
cd <repository-folder>
cp .env.example .env
docker-compose up --build        # or: docker compose up --build
```

Open <http://localhost:8080>. Example sessions are created on the first start.

You can try everything except paid bookings right away with the **Demo user** and **Demo creator** buttons on the sign-in page. They exist only for local use and are always off in production. For the real sign-in, set up an OAuth client.

If port 8080 is taken, change both `APP_PORT` and `SITE_URL` in `.env`. After any change to `.env`, run `docker compose up -d` again.

## OAuth client setup

One provider is enough. The sign-in page shows a button for each provider that has keys.

### Google

1. Open the [Google Cloud console](https://console.cloud.google.com/auth/clients) and create or choose a project.
2. Complete the consent screen with audience **External**. While the app is in testing, add the accounts that will sign in as test users.
3. Create an OAuth client of type **Web application**.
4. Add this authorized redirect URI: `http://localhost:8080/auth/callback/google`
5. Copy the values to `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` in `.env`.

### GitHub

1. Open [Developer settings, OAuth Apps](https://github.com/settings/developers) and choose **New OAuth App**.
2. Homepage URL: `http://localhost:8080`
3. Redirect URI: `http://localhost:8080/auth/callback/github` (leave wildcard matching and device flow off)
4. Generate a client secret and copy both values to `GITHUB_CLIENT_ID` and `GITHUB_CLIENT_SECRET` in `.env`.

In production, replace `http://localhost:8080` with your `SITE_URL`. The addresses must match exactly. Both Google and GitHub accept several addresses, so one client can serve local and production use.

## Payments (Razorpay test mode)

1. In the [Razorpay dashboard](https://dashboard.razorpay.com/), switch to **Test mode** and generate API keys.
2. Set `RAZORPAY_KEY_ID` (it starts with `rzp_test_`) and `RAZORPAY_KEY_SECRET` in `.env`.
3. Book a paid session and pay with one of Razorpay's [test cards or test UPI IDs](https://razorpay.com/docs/payments/payments/test-card-details/). No money moves.

For a public deployment, also add a webhook for the `payment.captured` event with the address `<SITE_URL>/api/payments/webhook/`, and put its secret in `RAZORPAY_WEBHOOK_SECRET`. It confirms a booking even if the customer closes the tab right after paying.

Refunds are paid from your Razorpay balance, and Razorpay keeps a fee from each payment. In a new test account the first refund can therefore stay "in progress" until another test payment tops up the balance; then run the `retry_refunds` command below.

Without keys, free sessions work and paid ones show a message that payments aren't set up.

## Demo flow

1. **Log in as a creator.** Choose *Demo creator*, or sign in with Google/GitHub and pick *I want to teach*.
2. **Create a session.** Go to *Creator studio*, then *New session*. Fill in the form, add a photo and choose *Publish session*.
3. **Log in as someone else.** Sign out, then choose *Demo user* or use a different account.
4. **Book it.** Open the session from the catalog and choose *Book now*. The meeting link appears once the booking is confirmed.
5. **Check both dashboards.** *My bookings* lists active and past bookings and lets you cancel. *Creator studio* shows the attendee, the seats taken and the revenue.

## How it fits together

```
                  +-- /             --> frontend (built React app)
browser --> nginx +-- /api, /admin  --> backend (Django, Gunicorn) --> PostgreSQL
                  +-- /media        --> MinIO (images)                 Redis (rate limits)
```

Only Nginx is reachable from outside. Everything shares one origin, so the same images run on any domain; only `SITE_URL` changes.

| Path | Contents |
| --- | --- |
| `backend/accounts` | Users, OAuth, JWT, profile |
| `backend/catalog` | Sessions: public catalog and creator management |
| `backend/bookings` | Bookings, seat rules (`services.py`), Razorpay |
| `backend/core` | Image handling, rate limiting, permissions, shared helpers |
| `frontend/src` | `pages/`, `components/`, API client (`api.ts`), sign-in state (`auth.tsx`) |
| `nginx/`, `deploy/` | Reverse proxy, HTTPS for production, and the Render container |

### Design decisions

- **Tokens.** The backend runs the OAuth code flow with `state` and PKCE, then issues its own JWTs. The 15-minute access token stays in memory. The 7-day refresh token is an HttpOnly cookie that scripts can't read, and signing out revokes it.
- **Roles.** New accounts are users. Anyone can switch to a creator account from the welcome page or their profile. Creators can also book other people's sessions, but not their own. The API enforces roles; the interface only reflects them.
- **No overbooking.** Booking locks the session row, so simultaneous requests for the last seat can't both succeed. An unpaid seat is held for 15 minutes.
- **Refunds.** Cancelling a paid booking, or a whole session, refunds it in full. A payment that arrives after its seat was released is refunded too. Failed refunds are retried at startup or with `docker compose exec backend python manage.py retry_refunds`.
- **Uploads.** Images are checked, resized and re-encoded, which strips metadata such as location.
- **Rate limits.** Nginx limits each address to 20 API requests a second. Django adds stricter limits for sign-in, booking and uploads, counted in Redis.

### API

| Endpoint | Access | Purpose |
| --- | --- | --- |
| `GET /api/sessions/`, `/api/sessions/{id}/` | Public | Catalog (`search`, `category`, `price`, `sort`, `page`) and detail |
| `POST /api/auth/oauth/{provider}/start/`, `/callback/` | Public | OAuth sign-in |
| `POST /api/auth/refresh/`, `/api/auth/logout/` | Refresh cookie | Renew or end the login |
| `GET`, `PATCH /api/me/` | Signed in | Profile |
| `POST /api/me/become-creator/` | Signed in | Switch to a creator account |
| `GET`, `POST /api/bookings/` | Signed in | List (`when=active` or `past`) and book |
| `POST /api/bookings/{id}/cancel/`, `/verify-payment/` | Owner | Cancel, or confirm a payment |
| `/api/creator/sessions/`, `/{id}/`, `/{id}/cancel/` | Creator | Create, edit, delete and cancel own sessions |
| `GET /api/creator/bookings/`, `/api/creator/stats/` | Creator | Booking overview |
| `POST /api/payments/webhook/` | Razorpay signature | Payment confirmation |

## Tests

```bash
sh run_tests.sh
```

This runs the backend tests against a temporary PostgreSQL container and needs only Docker. They cover OAuth, roles, sessions, bookings, payments, rate limits, and ten people racing for three seats. Google, GitHub and Razorpay are simulated.

For the Django admin at `/admin/`, create an account with `docker compose exec backend python manage.py createsuperuser`.

## Deploy

You need a Linux server (Ubuntu, for example) with 2 GB of memory and ports 80 and 443 open. Clone the repository on it, then run:

```bash
sh deploy/setup.sh https://your-domain
```

The domain must already point to the server. If you don't have one, leave the address out and the script uses a free `sslip.io` name based on the server's IP.

The script installs Docker if needed, creates `.env` with random secrets, starts everything and prints the addresses to enter for OAuth and the Razorpay webhook. Then:

1. Create OAuth keys for the production address and add them to `.env`, together with your Razorpay keys.
2. Run `sh deploy/setup.sh` again to apply them.

To update later, run `git pull` and then the script again. Your `.env` and data are kept.

Caddy obtains and renews the HTTPS certificate. Production mode turns off debug mode and demo accounts, and refuses to start without the required secrets. Example sessions are created unless you set `SEED_DEMO_DATA=false` in `.env`.

### Free hosting (Render and Supabase)

This runs the app without a server of your own. Django serves the frontend from a single container (`deploy/render/Dockerfile`), and Supabase provides PostgreSQL and S3 storage.

1. In [Supabase](https://supabase.com/dashboard), create a project in a region near the one in `render.yaml` (Frankfurt). Turn the **Data API** off: the app doesn't use it, and it would expose the tables.
2. Under **Storage**, create a **public** bucket called `media`. In the S3 settings, create an access key.
3. In [Render](https://dashboard.render.com/), choose **New**, then **Blueprint**, and select this repository. Fill in the values it asks for:

| Variable | Value |
| --- | --- |
| `DATABASE_URL` | Supabase **Connect**, **Session pooler** address, with your password filled in |
| `S3_ENDPOINT_URL`, `S3_REGION` | From the Supabase S3 settings |
| `S3_ACCESS_KEY`, `S3_SECRET_KEY` | The access key from step 2 |
| `S3_PUBLIC_URL` | `https://<project-ref>.supabase.co/storage/v1/object/public/media` |
| `GITHUB_...`, `RAZORPAY_...` | The same keys as in `.env` |

4. Add `https://<your-service>.onrender.com/auth/callback/github` to the redirect addresses of the OAuth app.

The free Render service sleeps after 15 minutes without visitors and takes about a minute to wake. Supabase pauses a free project after a week without activity.
