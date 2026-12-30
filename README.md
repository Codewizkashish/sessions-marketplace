# Sangam

A marketplace for live meditation, yoga and breathwork sessions. You sign in with GitHub or Google, pick a session and book a seat. Creators publish their own sessions and see who's coming. Paid sessions go through Razorpay in test mode.

Live site: <https://sangam-sessions.onrender.com>. It's on a free plan, so if nobody has visited for a while the first load takes about a minute.

![Session catalog](docs/catalog.png)

The frontend is React with TypeScript (Vite) and the backend is Django REST Framework on PostgreSQL. Redis keeps the rate-limit counters, MinIO stores uploaded images, and Nginx sits in front. Everything runs in Docker Compose.

## Running it locally

You need [Docker](https://docs.docker.com/get-docker/) with Compose.

```bash
git clone https://github.com/Codewizkashish/sessions-marketplace.git
cd sessions-marketplace
cp .env.example .env
docker-compose up --build
```

Then open <http://localhost:8080>. The first start adds a few example sessions so the catalog isn't empty.

The sign-in page has "Demo user" and "Demo creator" buttons, so you can click around before setting up any keys. Only paid bookings need more setup. The demo buttons are switched off in production.

If something else is using port 8080, change both `APP_PORT` and `SITE_URL` in `.env`. Run `docker compose up -d` after editing `.env` to pick up the changes.

## Setting up OAuth

You only need one of these. The sign-in page shows a button for each provider that has keys in `.env`.

### GitHub

1. Go to [OAuth Apps in your developer settings](https://github.com/settings/developers) and create a new one.
2. Set the homepage URL to `http://localhost:8080`.
3. Set the redirect URI to `http://localhost:8080/auth/callback/github`. Leave wildcard matching and device flow off.
4. Generate a client secret, then put the ID and secret in `GITHUB_CLIENT_ID` and `GITHUB_CLIENT_SECRET`.

### Google

1. Create or pick a project in the [Google Cloud console](https://console.cloud.google.com/auth/clients).
2. Fill in the consent screen with the audience set to External. While the app is in testing, only accounts you add as test users can sign in.
3. Create an OAuth client of type "Web application" with the redirect URI `http://localhost:8080/auth/callback/google`.
4. Put the ID and secret in `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET`.

The redirect URI has to match `SITE_URL` exactly. Both providers accept more than one, so the same client can cover localhost and a deployed site.

## Payments

Switch the [Razorpay dashboard](https://dashboard.razorpay.com/) to test mode, generate API keys and set `RAZORPAY_KEY_ID` (it starts with `rzp_test_`) and `RAZORPAY_KEY_SECRET`. You can then pay with Razorpay's [test cards and UPI IDs](https://razorpay.com/docs/payments/payments/test-card-details/), and no real money moves. Without keys, free sessions still work and paid ones say that payments aren't set up.

On a deployed site, add a webhook for `payment.captured` pointing to `<SITE_URL>/api/payments/webhook/` and put its secret in `RAZORPAY_WEBHOOK_SECRET`. That way a booking is confirmed even if someone closes the tab right after paying.

One thing to watch for in a new test account: Razorpay takes its fee out of each payment, and refunds come from what's left. The first refund can fail because the balance is a few rupees short. The booking shows the refund as on its way until another test payment tops up the balance and you run:

```bash
docker compose exec backend python manage.py retry_refunds
```

Pending refunds are also retried whenever the backend starts.

## Trying the whole flow

1. Sign in with "Demo creator", or use your own account and pick "I want to teach".
2. In Creator studio, click "New session", fill in the form and publish it.
3. Sign out and come back as "Demo user" or a different account.
4. Open the session from the catalog and click "Book now". The meeting link shows up once you're booked.
5. "My bookings" now lists it, and you can cancel from there. Sign back in as the creator to see the attendee, seats taken and revenue.

## How it works

```
                  +-- /             --> frontend (built React app)
browser --> nginx +-- /api, /admin  --> backend (Django, Gunicorn) --> PostgreSQL
                  +-- /media        --> MinIO (images)                 Redis (rate limits)
```

Nginx is the only container with a published port. The frontend and API share an origin, so there's no CORS to configure, and moving to another domain only means changing `SITE_URL`.

| Folder | What's in it |
| --- | --- |
| `backend/accounts` | users, OAuth, JWT, profile |
| `backend/catalog` | sessions, both the public catalog and the creator side |
| `backend/bookings` | bookings and Razorpay; the seat rules are in `services.py` |
| `backend/core` | image handling, rate limits, permissions |
| `frontend/src` | pages, components, API client (`api.ts`), sign-in state (`auth.tsx`) |
| `nginx`, `deploy` | reverse proxy and deployment files |

### Auth and roles

The backend handles the OAuth exchange (with `state` and PKCE) and issues its own JWTs. The access token lasts 15 minutes and only lives in memory. The refresh token lasts 7 days in an HttpOnly cookie, and signing out revokes it.

Everyone starts as a user and can become a creator from the welcome page or their profile. Creators can book other people's sessions but not their own. Role checks happen in the API.

### Bookings and refunds

Booking locks the session row, so two people can't both get the last seat. If a session costs money, the seat is held for 15 minutes while you pay.

Cancelling a paid booking refunds it in full, and so does a creator cancelling the session. If a payment arrives after the seat has gone, it's refunded too.

### Uploads and rate limits

Images are resized and re-encoded on upload, which also strips metadata like GPS location. Nginx allows 20 API requests a second per address, and Django has tighter limits on sign-in, booking and uploads.

## API

| Endpoint | Who | What |
| --- | --- | --- |
| `GET /api/sessions/`, `/api/sessions/{id}/` | anyone | catalog (`search`, `category`, `price`, `sort`, `page`) and detail |
| `POST /api/auth/oauth/{provider}/start/`, `/callback/` | anyone | OAuth sign-in |
| `POST /api/auth/refresh/`, `/api/auth/logout/` | refresh cookie | renew or end a login |
| `GET`, `PATCH /api/me/` | signed in | profile |
| `POST /api/me/become-creator/` | signed in | switch to a creator account |
| `GET`, `POST /api/bookings/` | signed in | list (`when=active` or `past`) and book |
| `POST /api/bookings/{id}/cancel/`, `/verify-payment/` | whoever booked | cancel, or confirm a payment |
| `/api/creator/sessions/`, `/{id}/`, `/{id}/cancel/` | creators | manage their own sessions |
| `GET /api/creator/bookings/`, `/api/creator/stats/` | creators | bookings and totals |
| `POST /api/payments/webhook/` | Razorpay | payment confirmation |

There's also the Django admin at `/admin/`. Create a login for it with `docker compose exec backend python manage.py createsuperuser`.

## Tests

```bash
sh run_tests.sh
```

This starts a temporary PostgreSQL container and runs the backend tests against it. Google, GitHub and Razorpay are mocked. One of the tests has ten people go for three seats at the same time and checks that only three get in.

## Deploying to a server

Any Linux server with 2 GB of memory and ports 80 and 443 open should do. Clone the repo there and run:

```bash
sh deploy/setup.sh https://your-domain
```

Point the domain at the server first. If you don't have one, leave the argument out and the script uses a free `sslip.io` address based on the server's IP.

It installs Docker if it's missing, writes a `.env` with random secrets and starts everything, with Caddy handling the HTTPS certificate. It then prints the redirect and webhook addresses you need for your keys. Add the keys to `.env` and run the script again. To update later, `git pull` and run it once more; your `.env` and data stay as they are.

Production mode turns off debug and the demo accounts, and won't start if a required secret is missing. Set `SEED_DEMO_DATA=false` if you don't want the example sessions.

## Deploying for free on Render and Supabase

This is how the live site runs. Free Render services can't talk to each other privately, so Django serves the frontend from one container (`deploy/render/Dockerfile`). Supabase provides the database and image storage.

1. Create a [Supabase](https://supabase.com/dashboard) project in a region close to Frankfurt, which is what `render.yaml` uses. Turn off the Data API, since the app doesn't need it and it can expose the tables.
2. In Storage, make a public bucket called `media`, then create an S3 access key in the storage settings.
3. In [Render](https://dashboard.render.com/), create a Blueprint from this repo and fill in the values below.
4. Add `https://<your-service>.onrender.com/auth/callback/github` to the redirect URIs of your OAuth app.

| Variable | Value |
| --- | --- |
| `DATABASE_URL` | the "Session pooler" address under Connect in Supabase, with your password filled in |
| `S3_ENDPOINT_URL`, `S3_REGION` | from the S3 settings in Supabase |
| `S3_ACCESS_KEY`, `S3_SECRET_KEY` | the key from step 2 |
| `S3_PUBLIC_URL` | `https://<project-ref>.supabase.co/storage/v1/object/public/media` |
| `GITHUB_*`, `RAZORPAY_*` | same as in `.env` |

Render puts the service to sleep after 15 minutes without traffic. Supabase pauses a free project after a week of inactivity, and you can resume it from the dashboard.
