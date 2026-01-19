import sys
import os

# Ensure we can import the app
sys.path.append(os.getcwd())

from medical.MedicareAI.app import app, db, User
from werkzeug.security import generate_password_hash

print(f"Targeting Instance Path: {app.instance_path}")

with app.app_context():
    # Helper to create tables if they don't exist in this specific DB instance
    db.create_all()
    
    username = 'hello'
    password = '1234'
    email = 'hello@test.com'
    
    user = User.query.filter_by(username=username).first()
    
    if user:
        print(f"User '{username}' found in this DB. Updating password...")
        user.password_hash = generate_password_hash(password, method='scrypt')
    else:
        print(f"Creating user '{username}' in this DB...")
        new_user = User(
            username=username,
            email=email,
            password_hash=generate_password_hash(password, method='scrypt')
        )
        db.session.add(new_user)
    
    db.session.commit()
    print("User credentials updated successfully in the active database.")
