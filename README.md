# Biruk Bank

A web-based **banking simulator** built with Flask, SQLAlchemy, SQLite (local development), and a responsive interface.

## Features
- Customer registration with a generated 10-digit account number
- Secure password and ATM PIN hashing
- Customer login and logout
- Account dashboard and balance
- Simulated deposits and ATM withdrawals
- Transfers between registered Biruk Bank simulator accounts
- Transaction history with references and timestamps
- CSRF protection on forms

> **Important:** This is an educational banking simulator. Deposits and withdrawals do not move real money, connect to banks, or dispense physical cash. Do not use it to store real customer financial information or deploy it as a real bank.

## Run locally (Windows PowerShell)

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:SECRET_KEY = "put-a-long-random-secret-here"
python app.py
```

Open http://127.0.0.1:5000

## Run locally (macOS/Linux)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export SECRET_KEY="put-a-long-random-secret-here"
python app.py
```

## GitHub

Create a repository named `biruk-bank`, then from this folder:

```bash
git init
git add .
git commit -m "Build Biruk Bank web banking simulator"
git branch -M main
git remote add origin https://github.com/YOUR-USERNAME/biruk-bank.git
git push -u origin main
```

## Production notes
For a public deployment, use HTTPS, a strong secret key, a managed PostgreSQL database, secure cookies (`COOKIE_SECURE=1`), backups, monitoring, rate limiting, stronger account recovery, audit logging, and a security review. The included SQLite setup is for local learning/development. Never commit `.env`, database files, or real customer data.


## Owner / Bank Administration

The project includes a separate owner portal at `/admin/login`. Customer accounts cannot access this portal.

### Create the first owner account (local development)

1. Copy `.env.example` to a file named `.env` in the project root.
2. Set `ADMIN_EMAIL` to your private owner email and `ADMIN_PASSWORD` to a strong, unique password (16+ characters recommended).
3. Install the updated dependencies: `python -m pip install -r requirements.txt`.
4. Start the app with `python app.py`. On the first startup, the app creates the owner account using a password hash.
5. Open `http://127.0.0.1:5000/admin/login` and sign in with those credentials.

The owner account is stored separately from customer accounts. The first owner is created only if that email does not already exist; changing `.env` later does not reset an existing owner's password. Protect `.env` and never commit it to GitHub.

### Administration features

- Overview of customer count, active/suspended accounts, simulated deposits and withdrawals, transaction count, and combined displayed customer balances.
- Customer directory with account details and suspend/reactivate controls.
- Recent transaction ledger across customers.

This is an educational banking simulator, not a real bank. Deposits, withdrawals, transfers, and balances are simulated records and do not represent real money or bank reserves. Before public deployment, add stronger operational security such as rate limiting, audit logging, backup/restore procedures, and managed production database/secret configuration.
