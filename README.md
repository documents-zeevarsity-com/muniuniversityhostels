# Hostel Booking System — Backend

A complete Flask + MySQL backend for a hostel/accommodation booking system: guest registration and login, room and room-type management, availability search, bookings, payments, reviews, and an admin dashboard.

## 1. Tech stack

- **Framework:** Flask 3
- **Database:** MySQL 8 (via SQLAlchemy + PyMySQL)
- **Auth:** Session-based login (Flask-Login) with hashed passwords (Flask-Bcrypt)
- **Migrations:** Flask-Migrate (Alembic)

## 2. Project structure

```
hostel_backend/
├── app/
│   ├── __init__.py        # App factory, extension setup, blueprint registration
│   ├── models.py          # SQLAlchemy models (mirrors schema.sql exactly)
│   ├── utils.py           # roles_required decorator
│   └── routes/
│       ├── auth.py        # register, login, logout, change password
│       ├── rooms.py       # room types, rooms, availability search
│       ├── bookings.py    # create/list/cancel/confirm/check-in/check-out
│       ├── payments.py    # record/confirm/fail/refund payments
│       ├── reviews.py     # guest reviews
│       └── admin.py       # dashboard stats, user management, audit log
├── schema.sql              # Full MySQL schema + seed data (run this first)
├── seed.py                 # Creates the default admin account via the app
├── config.py                # Reads DB credentials from .env
├── run.py                   # App entry point
├── requirements.txt
└── .env.example             # Copy to .env and fill in your values
```

## 3. Setup

### Step 1 — Create the database

Install MySQL locally (or use a hosted instance), then run:

```bash
mysql -u root -p < schema.sql
```

This creates the `hostel_booking` database, all tables, and inserts starter room types/rooms. (It also inserts a placeholder admin row — ignore it, since `seed.py` below creates the real one with a correctly hashed password.)

### Step 2 — Configure environment

```bash
cp .env.example .env
```

Edit `.env` with your real MySQL username/password and a random `SECRET_KEY`.

### Step 3 — Install dependencies

```bash
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### Step 4 — Create the admin account

```bash
python seed.py
```

This logs the admin email/password to the console (defaults to `admin@hostel.com` / `Admin@123` unless overridden in `.env`). **Change this password immediately after first login** via `POST /api/auth/change-password`.

### Step 5 — Run the server

```bash
python run.py
```

The API is now live at `http://localhost:5000`. Test it:

```bash
curl http://localhost:5000/api/health
```

## 4. Connecting your frontend

Your frontend should call these endpoints with `fetch(..., { credentials: 'include' })` (or `axios` with `withCredentials: true`) so the session cookie is sent. CORS is already configured to support credentials — if your frontend runs on a different origin/port, set `cors.init_app(app, supports_credentials=True, origins=["http://your-frontend-origin"])` in `app/__init__.py`.

Once you re-upload `login.html`, `frontend.html`, and `hosteladmin.html`, I'll wire the exact form field names and JS fetch calls to these endpoints so it works out of the box.

## 5. API reference

### Auth (`/api/auth`)
| Method | Endpoint | Auth | Description |
|---|---|---|---|
| POST | `/register` | none | Create a guest account `{full_name, email, password, phone?, gender?, national_id_or_reg?}` |
| POST | `/login` | none | `{email, password}` → sets session cookie |
| POST | `/logout` | login | Ends session |
| GET | `/me` | login | Current user info |
| POST | `/change-password` | login | `{old_password, new_password}` |

### Rooms (`/api/rooms`)
| Method | Endpoint | Auth | Description |
|---|---|---|---|
| GET | `/types` | none | List all room types with pricing |
| POST | `/types` | admin/staff | Create a room type |
| GET | `/` | none | List rooms (`?status=`, `?room_type_id=`) |
| POST | `/` | admin/staff | Create a room |
| GET | `/<id>` | none | Room detail |
| PUT | `/<id>` | admin/staff | Update room |
| DELETE | `/<id>` | admin | Delete room (blocked if active bookings exist) |
| GET | `/availability` | none | `?check_in=YYYY-MM-DD&check_out=YYYY-MM-DD&room_type_id=` → free rooms |

### Bookings (`/api/bookings`)
| Method | Endpoint | Auth | Description |
|---|---|---|---|
| POST | `/` | login | Create booking `{room_id, check_in_date, check_out_date, num_guests, special_requests?}` |
| GET | `/` | login | Guests see own bookings; admin/staff see all (`?status=`, `?user_id=`) |
| GET | `/<id>` | login (owner/admin) | Booking detail |
| POST | `/<id>/cancel` | login (owner/admin) | Cancel a booking |
| POST | `/<id>/confirm` | admin/staff | pending → confirmed |
| POST | `/<id>/check-in` | admin/staff | confirmed → checked_in (room → occupied) |
| POST | `/<id>/check-out` | admin/staff | checked_in → checked_out (room → available) |

### Payments (`/api/payments`)
| Method | Endpoint | Auth | Description |
|---|---|---|---|
| POST | `/` | login | Record a payment `{booking_id, amount, payment_method, transaction_ref?}` |
| POST | `/<id>/confirm` | admin/staff | Mark completed (auto-confirms booking) |
| POST | `/<id>/fail` | admin/staff | Mark failed |
| POST | `/<id>/refund` | admin | Mark refunded |
| GET | `/booking/<booking_id>` | login (owner/admin) | Payments for a booking |
| GET | `/` | admin/staff | All payments (`?status=`) |

### Reviews (`/api/reviews`)
| Method | Endpoint | Auth | Description |
|---|---|---|---|
| POST | `/` | login | Review a completed stay `{booking_id, rating, comment?}` |
| GET | `/room-type/<id>` | none | Reviews + average rating for a room type |
| GET | `/` | none | Latest reviews (`?limit=`) |

### Admin (`/api/admin`)
| Method | Endpoint | Auth | Description |
|---|---|---|---|
| GET | `/dashboard` | admin/staff | Occupancy, revenue, today's check-ins/outs, pending bookings |
| GET | `/users` | admin | List users (`?role=`) |
| GET | `/users/<id>` | admin | User detail |
| PUT | `/users/<id>/role` | admin | Change role |
| POST | `/users/<id>/deactivate` | admin | Disable account |
| POST | `/users/<id>/activate` | admin | Re-enable account |
| GET | `/rooms-overview` | admin/staff | Room grid with current occupant |
| GET | `/audit-logs` | admin | Recent admin actions |
| GET | `/revenue-report` | admin/staff | Revenue grouped by payment method |

## 6. Database schema (entity overview)

- **users** — guests, staff, and admins in one table (`role` column)
- **room_types** — categories like Single/Double/Dormitory with pricing
- **rooms** — physical rooms, each linked to a room type
- **bookings** — date-ranged reservations tied to a user and room
- **payments** — one or more payments per booking
- **reviews** — one review per completed booking
- **room_images** — gallery images per room type
- **audit_logs** — tracks sensitive admin actions

Full DDL with constraints, indexes, and seed data is in `schema.sql`.

## 7. Security notes already built in

- Passwords are hashed with bcrypt, never stored or returned in plaintext.
- Double-booking is prevented at the application layer via an overlap check on `(room_id, check_in_date, check_out_date)`.
- Role-based access control (`roles_required`) protects all admin/staff-only routes.
- A `CHECK` constraint in MySQL enforces `check_out_date > check_in_date` at the database level too, as defense in depth.
- Admins cannot deactivate or demote their own account, preventing accidental lockout.

## 8. Suggested next steps

- Re-upload your three HTML files so I can wire exact form fields/fetch calls to these routes.
- Add a real payment gateway integration (e.g. MTN/Airtel Mobile Money, Stripe) in place of the manual `confirm`/`fail` admin actions.
- Add email notifications (booking confirmation, payment receipt) using Flask-Mail.
- Add rate limiting (Flask-Limiter) on `/login` and `/register` to deter brute-force attempts.
