import os
from dotenv import load_dotenv
from werkzeug.security import generate_password_hash
from app import app, db, AdminUser

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"), override=True)

email = os.getenv("ADMIN_EMAIL", "").strip().lower()
password = os.getenv("ADMIN_PASSWORD", "")

if not email or not password:
    raise ValueError("Check ADMIN_EMAIL and ADMIN_PASSWORD in .env")

with app.app_context():
    admin = AdminUser.query.filter_by(email=email).first()

    if admin:
        admin.password_hash = generate_password_hash(password)
        print("Administrator password updated.")
    else:
        admin = AdminUser(
            email=email,
            password_hash=generate_password_hash(password)
        )
        db.session.add(admin)
        print("Administrator created.")

    db.session.commit()
    print("Admin credentials are ready.")
