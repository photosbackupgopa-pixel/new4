from app import app, db, User
from werkzeug.security import check_password_hash

with app.app_context():
    username = 'hello'
    password = '1234'
    
    user = User.query.filter_by(username=username).first()
    
    if user:
        print(f"User found: {user.username}")
        print(f"Hash in DB: {user.password_hash}")
        is_valid = check_password_hash(user.password_hash, password)
        print(f"Password '1234' valid? {is_valid}")
    else:
        print("User 'hello' NOT found!")
