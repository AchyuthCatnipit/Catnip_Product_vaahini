"""Create (or reset) the Super Admin.  Run:  python -m portal.backend.create_superadmin"""
from getpass import getpass

from .db import Base, SessionLocal, engine
from .models import User
from .security import hash_password

Base.metadata.create_all(engine)


def main():
    email = input("Super Admin email: ").strip().lower()
    name = input("Full name: ").strip()
    while True:
        pw = getpass("Password (min 8 characters, hidden): ")
        if len(pw) < 8:
            print("Too short - try again.")
        elif pw != getpass("Repeat password: "):
            print("Passwords do not match - try again.")
        else:
            break
    db = SessionLocal()
    user = db.query(User).filter(User.email == email).first()
    if user:
        user.password_hash, user.full_name, user.role, user.is_active = hash_password(pw), name, "super_admin", True
        print(f"Updated existing user {email} as Super Admin.")
    else:
        db.add(User(email=email, full_name=name, password_hash=hash_password(pw), role="super_admin"))
        print(f"Created Super Admin {email}.")
    db.commit()
    db.close()


if __name__ == "__main__":
    main()