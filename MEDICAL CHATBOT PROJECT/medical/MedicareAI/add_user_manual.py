from app import app, db, User
from werkzeug.security import generate_password_hash

with app.app_context():
    username = 'hello'
    password = '1234'
    email = 'hello@test.com' # Dummy email
    
    if User.query.filter_by(username=username).first():
        print(f"User '{username}' already exists. Updating password...")
        user = User.query.filter_by(username=username).first()
        user.password_hash = generate_password_hash(password, method='scrypt')
        db.session.commit()
    else:
        print(f"Creating user '{username}'...")
        new_user = User(
            username=username,
            email=email,
            password_hash=generate_password_hash(password, method='scrypt')
        )
        db.session.add(new_user)
        db.session.commit()
    
    print("Success. You can now login.")
