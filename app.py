import os
import secrets
import string
from datetime import datetime
from functools import wraps
from decimal import Decimal, InvalidOperation

from flask import Flask, render_template, request, redirect, url_for, flash, session, abort
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from flask_wtf.csrf import CSRFProtect
from werkzeug.security import generate_password_hash, check_password_hash
from dotenv import load_dotenv
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"))
app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "CHANGE-THIS-TO-A-LONG-RANDOM-SECRET")
app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get(
    "DATABASE_URL", "sqlite:///" + os.path.join(BASE_DIR, "biruk_bank.db")
).replace("postgres://", "postgresql://", 1)
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = os.environ.get("COOKIE_SECURE", "0") == "1"

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = "login"
csrf = CSRFProtect(app)


class AdminUser(UserMixin, db.Model):
    __tablename__ = "admin_user"
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    def get_id(self):
        return f"admin:{self.id}"

    @property
    def is_admin(self):
        return True


class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    account_number = db.Column(db.String(10), unique=True, nullable=False, index=True)
    full_name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    phone = db.Column(db.String(25), nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    pin_hash = db.Column(db.String(255), nullable=False)
    balance = db.Column(db.Numeric(14, 2), nullable=False, default=Decimal("0.00"))
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    def get_id(self):
        return str(self.id)

    @property
    def is_admin(self):
        return False


class Transaction(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    reference = db.Column(db.String(20), unique=True, nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    transaction_type = db.Column(db.String(20), nullable=False)
    amount = db.Column(db.Numeric(14, 2), nullable=False)
    balance_after = db.Column(db.Numeric(14, 2), nullable=False)
    description = db.Column(db.String(180), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    user = db.relationship("User", backref=db.backref("transactions", lazy=True))


@login_manager.user_loader
def load_user(user_id):
    if user_id.startswith("admin:"):
        try:
            return db.session.get(AdminUser, int(user_id.split(":", 1)[1]))
        except (ValueError, TypeError):
            return None
    try:
        return db.session.get(User, int(user_id))
    except (ValueError, TypeError):
        return None


def admin_required(view):
    @wraps(view)
    @login_required
    def wrapped(*args, **kwargs):
        if not getattr(current_user, "is_admin", False):
            abort(403)
        return view(*args, **kwargs)
    return wrapped


def new_account_number():
    for _ in range(20):
        candidate = "".join(secrets.choice(string.digits) for _ in range(10))
        if not User.query.filter_by(account_number=candidate).first():
            return candidate
    raise RuntimeError("Could not generate a unique account number.")


def parse_money(raw):
    try:
        value = Decimal(raw).quantize(Decimal("0.01"))
        if not value.is_finite() or value <= 0 or value > Decimal("1000000000"):
            return None
        return value
    except (InvalidOperation, TypeError):
        return None


def add_transaction(user, kind, amount, description):
    tx = Transaction(
        reference="BB" + secrets.token_hex(6).upper(),
        user_id=user.id,
        transaction_type=kind,
        amount=amount,
        balance_after=user.balance,
        description=description,
    )
    db.session.add(tx)


@app.context_processor
def inject_globals():
    return {"bank_name": "BIRUK BANK"}


@app.route("/")
def index():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    return render_template("index.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        phone = request.form.get("phone", "").strip()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")
        pin = request.form.get("pin", "")
        confirm_pin = request.form.get("confirm_pin", "")

        if not all([name, email, phone, password, pin]):
            flash("Please complete every field.", "error")
        elif len(name) > 100 or len(email) > 120 or len(phone) > 25:
            flash("One or more fields are too long.", "error")
        elif "@" not in email:
            flash("Enter a valid email address.", "error")
        elif len(password) < 10:
            flash("Password must contain at least 10 characters.", "error")
        elif password != confirm:
            flash("Passwords do not match.", "error")
        elif len(pin) != 4 or not pin.isdigit():
            flash("ATM PIN must be exactly 4 digits.", "error")
        elif pin != confirm_pin:
            flash("PINs do not match.", "error")
        elif User.query.filter_by(email=email).first():
            flash("An account with that email already exists.", "error")
        else:
            user = User(
                account_number=new_account_number(),
                full_name=name,
                email=email,
                phone=phone,
                password_hash=generate_password_hash(password),
                pin_hash=generate_password_hash(pin),
                balance=Decimal("0.00"),
            )
            db.session.add(user)
            try:
                db.session.commit()
                login_user(user)
                flash("Your account has been created. Welcome to Biruk Bank!", "success")
                return redirect(url_for("dashboard"))
            except IntegrityError:
                db.session.rollback()
                flash("Registration could not be completed. Please try again.", "error")
    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = User.query.filter_by(email=email).first()
        if user and user.is_active and check_password_hash(user.password_hash, password):
            login_user(user)
            flash("Welcome back.", "success")
            return redirect(url_for("dashboard"))
        flash("Invalid credentials or inactive account.", "error")
    return render_template("login.html")


@app.route("/logout", methods=["POST"])
@login_required
def logout():
    logout_user()
    flash("You have been securely logged out.", "success")
    return redirect(url_for("index"))


@app.route("/dashboard")
@login_required
def dashboard():
    recent = Transaction.query.filter_by(user_id=current_user.id).order_by(Transaction.created_at.desc()).limit(6).all()
    return render_template("dashboard.html", recent=recent)


@app.route("/atm", methods=["GET", "POST"])
@login_required
def atm():
    if request.method == "POST":
        pin = request.form.get("pin", "")
        if check_password_hash(current_user.pin_hash, pin):
            session["atm_verified_at"] = datetime.utcnow().timestamp()
            flash("ATM session verified.", "success")
            return redirect(url_for("dashboard"))
        flash("Incorrect ATM PIN.", "error")
    return render_template("atm.html")


@app.route("/deposit", methods=["POST"])
@login_required
def deposit():
    amount = parse_money(request.form.get("amount", ""))
    if amount is None:
        flash("Enter a valid amount greater than zero.", "error")
        return redirect(url_for("dashboard"))
    try:
        user = db.session.execute(select(User).where(User.id == current_user.id).with_for_update()).scalar_one()
        user.balance = Decimal(user.balance) + amount
        add_transaction(user, "DEPOSIT", amount, "Cash deposit (simulated)")
        db.session.commit()
        flash(f"Deposit recorded: ETB {amount:,.2f}.", "success")
    except Exception:
        db.session.rollback()
        flash("Deposit could not be completed. No changes were saved.", "error")
    return redirect(url_for("dashboard"))


@app.route("/withdraw", methods=["POST"])
@login_required
def withdraw():
    amount = parse_money(request.form.get("amount", ""))
    pin = request.form.get("pin", "")
    if amount is None:
        flash("Enter a valid amount greater than zero.", "error")
    elif not check_password_hash(current_user.pin_hash, pin):
        flash("Incorrect ATM PIN. Withdrawal declined.", "error")
    else:
        try:
            user = db.session.execute(select(User).where(User.id == current_user.id).with_for_update()).scalar_one()
            if Decimal(user.balance) < amount:
                flash("Insufficient funds.", "error")
            else:
                user.balance = Decimal(user.balance) - amount
                add_transaction(user, "WITHDRAWAL", amount, "ATM cash withdrawal (simulated)")
                db.session.commit()
                flash(f"Withdrawal recorded: ETB {amount:,.2f}.", "success")
        except Exception:
            db.session.rollback()
            flash("Withdrawal could not be completed. No changes were saved.", "error")
    return redirect(url_for("dashboard"))


@app.route("/transfer", methods=["GET", "POST"])
@login_required
def transfer():
    if request.method == "POST":
        target_number = request.form.get("account_number", "").strip()
        amount = parse_money(request.form.get("amount", ""))
        pin = request.form.get("pin", "")
        recipient = User.query.filter_by(account_number=target_number, is_active=True).first()
        if amount is None:
            flash("Enter a valid amount greater than zero.", "error")
        elif not check_password_hash(current_user.pin_hash, pin):
            flash("Incorrect ATM PIN. Transfer declined.", "error")
        elif not recipient or recipient.id == current_user.id:
            flash("Recipient account was not found.", "error")
        else:
            try:
                sender = db.session.execute(select(User).where(User.id == current_user.id).with_for_update()).scalar_one()
                receiver = db.session.execute(select(User).where(User.id == recipient.id).with_for_update()).scalar_one()
                if Decimal(sender.balance) < amount:
                    flash("Insufficient funds.", "error")
                else:
                    sender.balance = Decimal(sender.balance) - amount
                    receiver.balance = Decimal(receiver.balance) + amount
                    add_transaction(sender, "TRANSFER OUT", amount, f"Transfer to {receiver.account_number}")
                    add_transaction(receiver, "TRANSFER IN", amount, f"Transfer from {sender.account_number}")
                    db.session.commit()
                    flash("Transfer completed successfully.", "success")
                    return redirect(url_for("dashboard"))
            except Exception:
                db.session.rollback()
                flash("Transfer failed. No changes were saved.", "error")
    return render_template("transfer.html")


@app.route("/transactions")
@login_required
def transactions():
    items = Transaction.query.filter_by(user_id=current_user.id).order_by(Transaction.created_at.desc()).all()
    return render_template("transactions.html", items=items)


@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if current_user.is_authenticated:
        if getattr(current_user, "is_admin", False):
            return redirect(url_for("admin_dashboard"))
        flash("Sign out of your customer account before accessing administration.", "error")
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        admin = AdminUser.query.filter_by(email=email).first()
        if admin and check_password_hash(admin.password_hash, password):
            login_user(admin)
            flash("Administrator access granted.", "success")
            return redirect(url_for("admin_dashboard"))
        flash("Invalid administrator credentials.", "error")
    return render_template("admin_login.html")


@app.route("/admin")
@admin_required
def admin_dashboard():
    total_customers = User.query.count()
    active_customers = User.query.filter_by(is_active=True).count()
    suspended_customers = total_customers - active_customers
    total_balance = db.session.query(db.func.coalesce(db.func.sum(User.balance), 0)).scalar()
    total_transactions = Transaction.query.count()
    total_deposits = db.session.query(db.func.coalesce(db.func.sum(Transaction.amount), 0)).filter(Transaction.transaction_type == "DEPOSIT").scalar()
    total_withdrawals = db.session.query(db.func.coalesce(db.func.sum(Transaction.amount), 0)).filter(Transaction.transaction_type == "WITHDRAWAL").scalar()
    customers = User.query.order_by(User.created_at.desc()).limit(100).all()
    transactions = Transaction.query.order_by(Transaction.created_at.desc()).limit(20).all()
    return render_template("admin_dashboard.html", total_customers=total_customers,
        active_customers=active_customers, suspended_customers=suspended_customers,
        total_balance=total_balance, total_transactions=total_transactions,
        total_deposits=total_deposits, total_withdrawals=total_withdrawals,
        customers=customers, transactions=transactions)


@app.route("/admin/customer/<int:user_id>/status", methods=["POST"])
@admin_required
def admin_customer_status(user_id):
    customer = db.session.get(User, user_id)
    if not customer:
        abort(404)
    if customer.id == getattr(current_user, "id", None) and isinstance(current_user, User):
        abort(403)
    customer.is_active = not customer.is_active
    db.session.commit()
    flash(f"Account {customer.account_number} is now {'active' if customer.is_active else 'suspended'}.", "success")
    return redirect(url_for("admin_dashboard"))


@app.route("/health")
def health():
    return {"status": "ok", "application": "Biruk Bank Simulator"}


with app.app_context():
    db.create_all()
    # Create the first owner account from environment variables; never hard-code credentials.
    owner_email = os.environ.get("ADMIN_EMAIL", "").strip().lower()
    owner_password = os.environ.get("ADMIN_PASSWORD", "")
    if owner_email and owner_password and not AdminUser.query.filter_by(email=owner_email).first():
        db.session.add(AdminUser(email=owner_email, password_hash=generate_password_hash(owner_password)))
        db.session.commit()

if __name__ == "__main__":
    app.run(
        host="127.0.0.1",
        port=5001,
        debug=os.environ.get("FLASK_DEBUG", "0") == "1"
    )