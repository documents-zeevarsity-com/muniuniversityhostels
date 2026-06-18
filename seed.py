"""
Run this once after creating the database and tables to set up the
default admin account. Usage:

    python seed.py
"""
from app import create_app, db
from app.models import User
from config import Config


def seed():
    app = create_app()
    with app.app_context():
        admin_email = Config.ADMIN_EMAIL
        admin_password = Config.ADMIN_PASSWORD

        existing = User.query.filter_by(email=admin_email).first()
        if existing:
            print(f"Admin account '{admin_email}' already exists. Skipping.")
            return

        admin = User(
            full_name="System Administrator",
            email=admin_email,
            phone="0700000000",
            role="admin",
            is_active_flag=True,
        )
        admin.set_password(admin_password)

        db.session.add(admin)
        db.session.commit()

        print(f"Created admin account:\n  email: {admin_email}\n  password: {admin_password}")
        print("IMPORTANT: log in and change this password immediately.")


if __name__ == "__main__":
    seed()
