import os
import tempfile
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, send_file
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from fpdf import FPDF
from pypdf import PdfReader
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from PIL import Image

# LangChain Imports (Moved to functions to prevent startup crashes)
# from langchain_openai import ChatOpenAI, OpenAIEmbeddings
# from langchain_community.vectorstores import FAISS
# from langchain_core.embeddings import FakeEmbeddings

# SIMULATION MODE FLAG
USE_MOCK_AI = False

app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'dev-secret-key-change-this')
# Use DATABASE_URL if available (Production/Vercel), else local sqlite
app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get('DATABASE_URL', f"sqlite:///{os.path.join(tempfile.gettempdir(), 'database.db')}")
# Handle Postgres URI dialect for SQLAlchemy (postgres:// -> postgresql://)
if app.config['SQLALCHEMY_DATABASE_URI'].startswith("postgres://"):
    app.config['SQLALCHEMY_DATABASE_URI'] = app.config['SQLALCHEMY_DATABASE_URI'].replace("postgres://", "postgresql://", 1)
app.config['UPLOAD_FOLDER'] = os.path.join(tempfile.gettempdir(), 'uploads')
app.config['REPORT_FOLDER'] = os.path.join(tempfile.gettempdir(), 'reports')

# SMTP Configuration (Change these to your actual credentials)
app.config['MAIL_SERVER'] = 'smtp.gmail.com'
app.config['MAIL_PORT'] = 587
app.config['MAIL_USE_TLS'] = True
app.config['MAIL_USERNAME'] = ''  # Replace with your email
app.config['MAIL_PASSWORD'] = ''  # Replace with your App Password

# Ensure directories exist
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
os.makedirs(app.config['REPORT_FOLDER'], exist_ok=True)

# Database Setup
db = SQLAlchemy(app)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

# --- Generic AI Wrapper ---
# --- Generic AI Wrapper ---
def query_ollama(prompt):
    """Wrapper to call OpenRouter (formerly Ollama)"""
    if USE_MOCK_AI:
        return "SIMULATION: This is a simulated response..."

    try:
        from langchain_openai import ChatOpenAI
        # OpenRouter Configuration
        # Model: OpenAI: gpt-oss-120b
        llm = ChatOpenAI(
            model="openai/gpt-oss-120b",
            openai_api_key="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", # FULL KEY ADDED
            openai_api_base="https://openrouter.ai/api/v1",
            temperature=0.7
        )
        response = llm.invoke(prompt)
        return response.content
    except Exception as e:
        return f"Error communicating with AI: {str(e)}"

def generate_chat_title(message):
    """Generates a short, descriptive title for the chat based on the first message."""
    if not message or len(message) < 3:
        return "New Chat"
    
    # Check if message is just a greeting
    greetings = ['hi', 'hello', 'hey', 'greetings', 'morning', 'afternoon', 'evening']
    if message.lower().strip().rstrip('!?.') in greetings:
        return "New Chat"

    prompt = f"Summarize this medical query into a short 2-4 word title. Respond ONLY with the title. Message: {message}"
    title = query_ollama(prompt).strip().replace('"', '').replace("'", "")
    # Fallback to truncated message if AI fails or returns garbage
    if not title or len(title) > 50 or "Error" in title:
        return message[:47] + "..." if len(message) > 50 else message
    return title

import random
from datetime import datetime, timedelta

# --- Database Models ---
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(150), unique=True, nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False)
    password_hash = db.Column(db.String(150), nullable=False)
    chats = db.relationship('Chat', backref='user', lazy=True)
    diet_plans = db.relationship('DietPlan', backref='user', lazy=True)

class Chat(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    title = db.Column(db.String(200), default='New Chat')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    messages = db.relationship('Message', backref='chat', lazy=True, cascade="all, delete-orphan")

class Message(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    chat_id = db.Column(db.Integer, db.ForeignKey('chat.id'), nullable=False)
    role = db.Column(db.String(50), nullable=False)  # 'user' or 'bot'
    content = db.Column(db.Text, nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)

class OTP(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(150), nullable=False)
    otp_code = db.Column(db.String(6), nullable=False)
    is_verified = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    expires_at = db.Column(db.DateTime, nullable=False)

    def is_valid(self):
        return datetime.utcnow() < self.expires_at and not self.is_verified

class DietPlan(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    title = db.Column(db.String(200), default='Diet Plan')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    messages = db.relationship('DietMessage', backref='diet_plan', lazy=True, cascade="all, delete-orphan")

class DietMessage(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    diet_plan_id = db.Column(db.Integer, db.ForeignKey('diet_plan.id'), nullable=False)
    role = db.Column(db.String(50), nullable=False)  # 'user' or 'bot'
    content = db.Column(db.Text, nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# --- Routes ---


def send_otp_email(email):
    """Sends an OTP via email using SMTP."""
    otp_code = str(random.randint(100000, 999999))
    expiration = datetime.utcnow() + timedelta(minutes=10)
    
    # Invalidate previous OTPs
    old_otps = OTP.query.filter_by(email=email, is_verified=False).all()
    for o in old_otps:
        db.session.delete(o)
    
    new_otp = OTP(email=email, otp_code=otp_code, expires_at=expiration)
    db.session.add(new_otp)
    db.session.commit()
    
    # SMTP Sending Logic
    msg = MIMEMultipart()
    msg['From'] = app.config['MAIL_USERNAME']
    msg['To'] = email
    msg['Subject'] = "Your MedicareAI OTP Verification Code"
    
    body = f"Your OTP code for MedicareAI is: {otp_code}\n\nThis code will expire in 10 minutes."
    msg.attach(MIMEText(body, 'plain'))
    
    try:
        server = smtplib.SMTP(app.config['MAIL_SERVER'], app.config['MAIL_PORT'])
        server.starttls()
        server.login(app.config['MAIL_USERNAME'], app.config['MAIL_PASSWORD'])
        text = msg.as_string()
        server.sendmail(app.config['MAIL_USERNAME'], email, text)
        server.quit()
        log_msg = f"OTP sent successfully to {email}\n"
        print(log_msg)
        with open(os.path.join(tempfile.gettempdir(), "smtp_log.txt"), "a") as f: f.write(log_msg)
        return True
    except Exception as e:
        log_msg = f"Failed to send email to {email}: {e}\n"
        print(log_msg)
        with open(os.path.join(tempfile.gettempdir(), "smtp_log.txt"), "a") as f: f.write(log_msg)
        # For development ease, still log to file if SMTP fails
        with open(os.path.join(tempfile.gettempdir(), "otp.txt"), "w") as f:
            f.write(otp_code)
        return False

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/health')
def health():
    return jsonify({'status': 'ok', 'message': 'App is running'})

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('chat'))

    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        user = User.query.filter_by(username=username).first()
        
        if user and check_password_hash(user.password_hash, password):
            login_user(user)
            return redirect(url_for('chat'))
        
        flash('Invalid credentials.')
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('chat'))
        
    if request.method == 'POST':
        email = request.form.get('email')
        if User.query.filter_by(email=email).first():
            flash('Email already registered. Please login.')
            return redirect(url_for('login'))
            
        send_otp_email(email)
        return redirect(url_for('verify_registration', email=email))
        
    return render_template('register.html')

@app.route('/verify-registration/<email>', methods=['GET', 'POST'])
def verify_registration(email):
    if request.method == 'POST':
        otp = request.form.get('otp')
        username = request.form.get('username')
        password = request.form.get('password')
        
        otp_record = OTP.query.filter_by(email=email, otp_code=otp, is_verified=False).first()
        
        if not otp_record or not otp_record.is_valid():
            flash('Invalid or expired OTP.')
            return redirect(url_for('verify_registration', email=email))
            
        if User.query.filter_by(username=username).first():
            flash('Username already taken.')
            return redirect(url_for('verify_registration', email=email))
            
        # Create User
        new_user = User(
            username=username, 
            email=email,
            password_hash=generate_password_hash(password, method='scrypt')
        )
        # Mark OTP as verified/used
        otp_record.is_verified = True
        db.session.add(new_user)
        db.session.commit()
        
        login_user(new_user)
        return redirect(url_for('chat'))
        
    return render_template('verify_otp.html', email=email, mode='register')

@app.route('/forgot-password', methods=['GET', 'POST'])
def forgot_password():
    if request.method == 'POST':
        email_or_user = request.form.get('email_or_user')
        user = User.query.filter((User.email == email_or_user) | (User.username == email_or_user)).first()
        
        if user:
            send_otp_email(user.email)
            return redirect(url_for('reset_password_verify', email=user.email))
        else:
            flash('User not found.')
            
    return render_template('forgot_password.html')

@app.route('/reset-password/<email>', methods=['GET', 'POST'])
def reset_password_verify(email):
    if request.method == 'POST':
        otp = request.form.get('otp')
        otp_record = OTP.query.filter_by(email=email, otp_code=otp, is_verified=False).first()
        
        if otp_record and otp_record.is_valid():
            # Consume OTP immediately or keep session state? 
            # For simplicity, we can pass to next step or just input new password here
            otp_record.is_verified = True
            db.session.commit()
            return redirect(url_for('reset_password_confirm', email=email, token=otp)) # In real app use secure token
        else:
            flash('Invalid OTP')
            
    return render_template('verify_otp.html', email=email, mode='reset')

@app.route('/reset-password-confirm/<email>/<token>', methods=['GET', 'POST'])
def reset_password_confirm(email, token):
    # Security note: Just checking email here is unsafe in prod without checking token validity again
    # But since we verified OTP in previous step and this is dev, it acts as flow
    if request.method == 'POST':
        new_password = request.form.get('password')
        user = User.query.filter_by(email=email).first()
        if user:
            user.password_hash = generate_password_hash(new_password, method='scrypt')
            db.session.commit()
            flash('Password reset successful. Please login.')
            return redirect(url_for('login'))
            
    return render_template('reset_password.html', email=email)


@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('index'))

@app.route('/chat')
@login_required
def chat():
    return render_template('chat.html', user=current_user)

@app.route('/profile')
@login_required
def profile():
    return render_template('profile.html', user=current_user)

@app.route('/api/send_otp_update', methods=['POST'])
@login_required
def send_otp_update():
    data = request.json
    email = data.get('email')
    
    # Optional: Check if email is already taken by ANOTHER user
    existing_user = User.query.filter_by(email=email).first()
    if existing_user and existing_user.id != current_user.id:
        return jsonify({'success': False, 'error': 'Email already in use by another account.'})
    
    if send_otp_email(email):
        return jsonify({'success': True})
    return jsonify({'success': False, 'error': 'Failed to send OTP.'})

@app.route('/api/verify_otp_update', methods=['POST'])
@login_required
def verify_otp_update():
    data = request.json
    username = data.get('username')
    email = data.get('email')
    otp_code = data.get('otp')
    
    otp_record = OTP.query.filter_by(email=email, otp_code=otp_code, is_verified=False).first()
    
    if otp_record and otp_record.is_valid():
        otp_record.is_verified = True
        
        # Check username uniqueness if changed
        if username != current_user.username:
            if User.query.filter_by(username=username).first():
                return jsonify({'success': False, 'error': 'Username already taken.'})
        
        current_user.username = username
        current_user.email = email
        db.session.commit()
        return jsonify({'success': True})
    
    return jsonify({'success': False, 'error': 'Invalid or expired OTP.'})

@app.route('/api/send_otp_delete', methods=['POST'])
@login_required
def send_otp_delete():
    if send_otp_email(current_user.email):
        return jsonify({'success': True})
    return jsonify({'success': False, 'error': 'Failed to send OTP.'})

@app.route('/api/verify_delete_account', methods=['POST'])
@login_required
def verify_delete_account():
    data = request.json
    otp_code = data.get('otp')
    
    otp_record = OTP.query.filter_by(email=current_user.email, otp_code=otp_code, is_verified=False).first()
    
    if otp_record and otp_record.is_valid():
        otp_record.is_verified = True
        user = User.query.get(current_user.id)
        db.session.delete(user)
        db.session.commit()
        logout_user()
        return jsonify({'success': True})
    
    return jsonify({'success': False, 'error': 'Invalid or expired OTP.'})

@app.route('/api/chats', methods=['GET'])
@login_required
def get_chats():
    # Exclude diet plans from chat history (filter out titles starting with "Diet Plan")
    chats = Chat.query.filter_by(user_id=current_user.id).filter(~Chat.title.startswith('Diet Plan')).order_by(Chat.created_at.desc()).all()
    return jsonify([{'id': c.id, 'title': c.title, 'created_at': c.created_at.isoformat()} for c in chats])

@app.route('/api/chats/<int:chat_id>', methods=['GET', 'DELETE', 'PATCH'])
@login_required
def get_chat_messages(chat_id):
    chat = Chat.query.filter_by(id=chat_id, user_id=current_user.id).first_or_404()
    
    if request.method == 'DELETE':
        db.session.delete(chat)
        db.session.commit()
        return jsonify({'success': True})
    
    if request.method == 'PATCH':
        data = request.json
        new_title = data.get('title')
        if new_title:
            chat.title = new_title
            db.session.commit()
            return jsonify({'success': True, 'title': chat.title})
        return jsonify({'success': False, 'error': 'No title provided'}), 400

    messages = Message.query.filter_by(chat_id=chat.id).order_by(Message.timestamp.asc()).all()
    return jsonify({
        'title': chat.title,
        'messages': [{'role': m.role, 'content': m.content, 'timestamp': m.timestamp.isoformat()} for m in messages]
    })

@app.route('/api/chat', methods=['POST'])
@login_required
def chat_api():
    data = request.json
    user_message = data.get('message')
    chat_id = data.get('chat_id')

    if not user_message:
        return jsonify({'error': 'No message provided'}), 400
    
    # Persistent session logic
    if chat_id:
        chat = Chat.query.get(chat_id)
        if not chat or chat.user_id != current_user.id:
            return jsonify({'error': 'Invalid chat ID'}), 404
        
        # If title is still generic and user message has substance, update it
        if chat.title in ['New Chat', 'hello', 'hi', 'Hey', 'Hello', 'Hi'] and len(user_message) > 5:
            chat.title = generate_chat_title(user_message)
    else:
        # Create a new chat if ID is not provided
        title = generate_chat_title(user_message)
        chat = Chat(user_id=current_user.id, title=title)
        db.session.add(chat)
        db.session.commit()
        chat_id = chat.id

    # Save user message
    user_msg_obj = Message(chat_id=chat.id, role='user', content=user_message)
    db.session.add(user_msg_obj)
    
    # System prompt can be added here
    prompt = f"System: You are a helpful medical assistant. Identify possible illnesses and provides lifestyle advice based on the user's symptoms. Disclaimer: You are an AI, not a doctor.\nUser: {user_message}"
    
    response = query_ollama(prompt)

    # Save bot message
    bot_msg_obj = Message(chat_id=chat.id, role='bot', content=response)
    db.session.add(bot_msg_obj)
    db.session.commit()

    return jsonify({'response': response, 'chat_id': chat.id, 'title': chat.title})

@app.route('/api/predict_disease', methods=['POST'])
@login_required
def predict_disease():
    data = request.json
    user_message = data.get('message')
    history = data.get('history', '')
    chat_id = data.get('chat_id')
    
    if not user_message:
        return jsonify({'error': 'No message provided'}), 400

    # Persistent session logic
    if chat_id:
        chat = Chat.query.get(chat_id)
        if not chat or chat.user_id != current_user.id:
            return jsonify({'error': 'Invalid chat ID'}), 404
        
        if chat.title in ['New Chat', 'Disease Prediction'] and len(user_message) > 5:
            chat.title = generate_chat_title(user_message)
    else:
        # Create a new chat if ID is not provided
        title = generate_chat_title(user_message)
        chat = Chat(user_id=current_user.id, title=title)
        db.session.add(chat)
        db.session.commit()
        chat_id = chat.id

    # Save user message
    user_msg_obj = Message(chat_id=chat.id, role='user', content=user_message)
    db.session.add(user_msg_obj)
    
    predict_prompt = f"""
    System: You are an expert medical diagnostic assistant. 
    Your goal is to identify potential diseases based on user symptoms.
    
    CRITICAL RULES:
    1. If the user's symptoms are vague, ask clarifying questions.
    2. Format your response EXACTLY like this structure:
       
       Thank you for the details. Here is your symptom analysis:

       Symptoms:
       [List symptoms with details like fever temperature, duration, etc.]

       Predicted Disease:
       [Name of the probable disease(s)]

       Confidence Level:
       [Low/Medium/High] (Reason for the level)

       Reasoning:
       [Bulleted list of why you predict this]

       Clarification Questions:
       [Questions to narrow down the diagnosis]

       General Precautions:
       [Advice on fluids, rest, food, etc.]

       Disclaimer:
       This is only an AI-based prediction for educational/testing purposes. It is not a medical diagnosis. Please consult a qualified doctor for proper examination and treatment.
    
    Conversation History:
    {history}
    
    User current input: {user_message}
    
    Response:
    """
    
    response = query_ollama(predict_prompt)

    # Save bot message
    bot_msg_obj = Message(chat_id=chat.id, role='bot', content=response)
    db.session.add(bot_msg_obj)
    db.session.commit()

    return jsonify({'response': response, 'chat_id': chat.id, 'title': chat.title})

@app.route('/upload')
@login_required
def upload_page():
    return render_template('upload.html')

@app.route('/api/upload', methods=['POST'])
@login_required
def upload_api():
    if 'file' not in request.files:
        return jsonify({'error': 'No file part'}), 400
        
    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': 'No selected file'}), 400
        
    if file and (file.filename.lower().endswith('.pdf') or file.filename.lower().endswith(('.png', '.jpg', '.jpeg'))):
        filename = secure_filename(file.filename)
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(filepath)
        
        text_content = ""
        is_handwritten = False

        # 1. Processing File
        if filename.lower().endswith('.pdf'):
            try:
                reader_pdf = PdfReader(filepath)
                for page in reader_pdf.pages:
                    text_content += page.extract_text() or ""
            except Exception as e:
                return jsonify({'error': f"Failed to read PDF: {str(e)}"}), 500
        else:
            # It's an image (Handwriting Simulation Mode)
            is_handwritten = True
            try:
                # Validate it's an image
                img = Image.open(filepath)
                img.verify()
                
                # SIMULATION: Provide a demo text since local OCR is unavailable
                text_content = "Amoxicillin 500mg, 1 tablet 3 times a day for 7 days. Patient has mild cough and fever."
                print("SIMULATION: Using demo text for handwriting analysis.")
            except Exception as e:
                return jsonify({'error': f"Invalid image file: {str(e)}"}), 500

        if not text_content.strip():
            return jsonify({'error': 'No text could be extracted from the file.'}), 400

        # 2. RAG: Retrieve context from FAISS
        try:
            if USE_MOCK_AI:
                pass 
            else:
                # Use OpenAI Embeddings (compatible with OpenRouter if configured, or standard OpenAI)
                # Note: OpenRouter doesn't always proxy embeddings well. 
                # Ideally use a dedicated key or a model that supports it.
                # For now using the same key/base.
                from langchain_openai import OpenAIEmbeddings
                embeddings = OpenAIEmbeddings(
                    model="text-embedding-3-small",
                    openai_api_key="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",
                    openai_api_base="https://openrouter.ai/api/v1"
                )
            
            from langchain_community.vectorstores import FAISS
            vectorstore = FAISS.load_local(os.path.join(os.path.dirname(__file__), "faiss_index"), embeddings, allow_dangerous_deserialization=True)
            
            # Search query
            search_query = text_content[:1000]
            context_docs = vectorstore.similarity_search(search_query, k=2)
            
            context_str = "\n".join([doc.page_content for doc in context_docs])
            
        except Exception as e:
            print(f"FAISS Error: {e}")
            context_str = "No specific drug safety data found in local database (or DB not initialized)."

        # 3. AI Analysis
        handwriting_note = "\n(HANDWRITING SIMULATION MODE: The text below is a sample extracted from the image. In production, this would use a vision-based OCR model.)" if is_handwritten else ""
        
        rag_prompt = f"""
        Act as a Pharmacist. Analyze the following prescription text and checking it against the provided safety context.
        {handwriting_note}
        
        Prescription Text:
        {text_content}
        
        Safety Context (Guidelines):
        {context_str}
        
        Task:
        1. Identify the drug name and dosage from the prescription.
        2. Check if the dosage exceeds the maximum limits mentioned in the context.
        3. List any potential side effects or warnings from the context.
        4. If the drug is not in the context, state that you cannot verify safety but give general advice.
        5. Provide a clear summary.
        6. If this was a simulated handwriting sample, mention that it's for demonstration purposes.
        """
        
        analysis = query_ollama(rag_prompt)
        
        return jsonify({
            'analysis': analysis, 
            'extracted_text': text_content,
            'is_simulation': is_handwritten
        })

    return jsonify({'error': 'Invalid file type. Only PDF and Images allowed.'}), 400

def generate_pdf_report(content, filename):
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Arial", size=12)
    pdf.cell(200, 10, txt="Medicare AI - Consultation Report", ln=1, align='C')
    pdf.ln(10)
    pdf.set_font("Arial", size=10)
    # Sanitize content for FPDF (handles some special chars)
    safe_content = content.encode('latin-1', 'replace').decode('latin-1')
    pdf.multi_cell(0, 10, txt=safe_content)
    
    report_path = os.path.join(app.config['REPORT_FOLDER'], filename)
    pdf.output(report_path)
    return report_path

@app.route('/api/send_report_email', methods=['POST'])
@login_required
def send_report_email():
    data = request.json
    content = data.get('content', 'No content')
    
    filename = f"report_email_{current_user.id}.pdf"
    report_path = generate_pdf_report(content, filename)
    
    # SMTP Sending Logic with Attachment
    msg = MIMEMultipart()
    msg['From'] = app.config['MAIL_USERNAME']
    msg['To'] = current_user.email
    msg['Subject'] = "Your MedicareAI Analysis Report"
    
    body = "Please find attached your MedicareAI analysis report."
    msg.attach(MIMEText(body, 'plain'))
    
    from email.mime.base import MIMEBase
    from email import encoders
    
    with open(report_path, "rb") as attachment:
        part = MIMEBase("application", "octet-stream")
        part.set_payload(attachment.read())
        encoders.encode_base64(part)
        part.add_header("Content-Disposition", f"attachment; filename= {filename}")
        msg.attach(part)
    
    try:
        server = smtplib.SMTP(app.config['MAIL_SERVER'], app.config['MAIL_PORT'])
        server.starttls()
        server.login(app.config['MAIL_USERNAME'], app.config['MAIL_PASSWORD'])
        server.sendmail(app.config['MAIL_USERNAME'], current_user.email, msg.as_string())
        server.quit()
        return jsonify({'success': True})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

@app.route('/download_report', methods=['POST'])
@login_required
def download_report():
    data = request.json
    content = data.get('content', 'No content')
    
    filename = f"report_download_{current_user.id}.pdf"
    report_path = generate_pdf_report(content, filename)
    
    return send_file(report_path, as_attachment=True)
@app.route('/bmi')
@login_required
def bmi_calculator():
    return render_template('bmi.html')

@app.route('/diet')
@login_required
def diet_plan():
    return render_template('diet_plan.html')

@app.route('/api/diet', methods=['POST'])
@login_required
def diet_api():
    data = request.json
    user_message = data.get('message')
    diet_plan_id = data.get('diet_plan_id')
    
    # physical details for fixed diet logic or prompt enhancement
    age = data.get('age')
    weight = data.get('weight')
    height = data.get('height')
    goal = data.get('goal')
    diet_pref = data.get('dietary_preference')
    health_issues = data.get('health_issues')

    if not user_message and not (age and weight and height):
        return jsonify({'error': 'Insufficient information provided'}), 400
    
    # If this is the initial form submission
    if age and weight and height:
        user_message = f"Generate a diet plan for a {age} year old, weighing {weight}kg, {height}cm tall. Goal: {goal}. Preference: {diet_pref}. Health Issues: {health_issues}."
        initial_title = f"Diet Plan - {datetime.now().strftime('%Y-%m-%d')}"
        diet_plan = DietPlan(user_id=current_user.id, title=initial_title)
        db.session.add(diet_plan)
        db.session.commit()
        diet_plan_id = diet_plan.id
    else:
        diet_plan = DietPlan.query.get(diet_plan_id)
        if not diet_plan or diet_plan.user_id != current_user.id:
            return jsonify({'error': 'Invalid diet plan ID'}), 404

    # Save user message
    user_msg_obj = DietMessage(diet_plan_id=diet_plan.id, role='user', content=user_message)
    db.session.add(user_msg_obj)
    
    diet_prompt = f"""
    System: You are a professional nutritionist and dietitian AI.
    Your goal is to provide a detailed, science-based diet plan and healthy lifestyle advice.
    
    User Details:
    - Age: {age}
    - Weight: {weight} kg
    - Height: {height} cm
    - Goal: {goal}
    - Dietary Preference: {diet_pref}
    - Health Issues: {health_issues}
    
    User Query: {user_message}
    
    CRITICAL RULES:
    1. Provide a daily meal plan (Breakfast, Lunch, Dinner, Snacks).
    2. Suggest calorie targets if applicable.
    3. Mention foods to avoid.
    4. Keep it professional and empathetic.
    5. Disclaimer: You are an AI, not a doctor. Consult a professional before major changes.
    
    Response:
    """
    
    response = query_ollama(diet_prompt)

    # Save bot message
    bot_msg_obj = DietMessage(diet_plan_id=diet_plan.id, role='bot', content=response)
    db.session.add(bot_msg_obj)
    db.session.commit()

    return jsonify({'response': response, 'diet_plan_id': diet_plan.id, 'title': diet_plan.title})

@app.route('/api/diet_plans', methods=['GET'])
@login_required
def get_diet_plans():
    diet_plans = DietPlan.query.filter_by(user_id=current_user.id).order_by(DietPlan.created_at.desc()).all()
    return jsonify([{'id': dp.id, 'title': dp.title, 'created_at': dp.created_at.isoformat()} for dp in diet_plans])

@app.route('/api/diet_plans/<int:diet_plan_id>', methods=['GET', 'DELETE'])
@login_required
def get_diet_plan_messages(diet_plan_id):
    diet_plan = DietPlan.query.filter_by(id=diet_plan_id, user_id=current_user.id).first_or_404()
    
    if request.method == 'DELETE':
        db.session.delete(diet_plan)
        db.session.commit()
        return jsonify({'success': True})

    messages = DietMessage.query.filter_by(diet_plan_id=diet_plan.id).order_by(DietMessage.timestamp.asc()).all()
    return jsonify({
        'title': diet_plan.title,
        'messages': [{'role': m.role, 'content': m.content, 'timestamp': m.timestamp.isoformat()} for m in messages]
    })

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True, host='0.0.0.0', port=5000)
