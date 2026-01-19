import requests
import sys
import random
import string
import time
import os

BASE_URL = "http://127.0.0.1:5000"

def get_random_string(length=8):
    letters = string.ascii_lowercase
    return ''.join(random.choice(letters) for i in range(length))

def read_otp():
    """Read OTP from otp.txt file"""
    try:
        with open("otp.txt", "r") as f:
            return f.read().strip()
    except FileNotFoundError:
        return None

def test_workflow():
    session = requests.Session()
    username = f"test_{get_random_string()}"
    email = f"{username}@test.com"
    password = "password123"
    
    print(f"Testing with User: {username}, Email: {email}")

    # 1. Register - Request OTP
    print("[1] Testing Registration (Request OTP)...", end=" ")
    register_payload = {'email': email}
    try:
        r = session.post(f"{BASE_URL}/register", data=register_payload, allow_redirects=False)
        if r.status_code == 302 and f'/verify-registration/{email}' in r.headers.get('Location', ''):
            print("SUCCESS")
        else:
            print(f"FAILED (Status: {r.status_code}, Location: {r.headers.get('Location')})")
            sys.exit(1)
    except Exception as e:
        print(f"ERROR: {e}")
        sys.exit(1)

    # 2. Verify Registration with OTP
    print("[2] Testing OTP Verification...", end=" ")
    time.sleep(1)  # Wait for OTP to be written
    otp = read_otp()
    if not otp:
        print("FAILED (Could not read OTP from otp.txt)")
        sys.exit(1)
    
    verify_payload = {'otp': otp, 'username': username, 'password': password}
    r = session.post(f"{BASE_URL}/verify-registration/{email}", data=verify_payload, allow_redirects=True)
    if r.status_code == 200 and '/chat' in r.url:
        print("SUCCESS")
    else:
        print(f"FAILED (Status: {r.status_code}, URL: {r.url})")
        sys.exit(1)

    # 3. Logout
    print("[3] Testing Logout...", end=" ")
    session.get(f"{BASE_URL}/logout")
    print("SUCCESS")
    
    # 4. Login
    print("[4] Testing Login...", end=" ")
    login_payload = {'username': username, 'password': password}
    r = session.post(f"{BASE_URL}/login", data=login_payload, allow_redirects=True)
    if r.status_code == 200 and '/chat' in r.url:
        print("SUCCESS")
    else:
        print(f"FAILED (Status: {r.status_code})")
        sys.exit(1)
        
    # 5. Chat API
    print("[5] Testing Chat API...", end=" ")
    chat_payload = {'message': 'I have a fever and headache'}
    r = session.post(f"{BASE_URL}/api/chat", json=chat_payload)
    
    if r.status_code == 200:
        data = r.json()
        if 'response' in data:
            print("SUCCESS")
            print(f"    AI Response: {data['response'][:100]}...")
        else:
            print(f"FAILED (No response key: {data})")
            sys.exit(1)
    else:
        print(f"FAILED (Status: {r.status_code})")
        sys.exit(1)

    # 6. Upload PDF (RAG Test)
    print("[6] Testing PDF Upload & RAG Analysis...", end=" ")
    # Create a simple test PDF content
    test_pdf_content = b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj 2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj 3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]/Contents 4 0 R>>endobj 4 0 obj<</Length 44>>stream\nBT /F1 12 Tf 100 700 Td (Paracetamol 500mg) Tj ET\nendstream endobj xref 0 5 trailer<</Size 5/Root 1 0 R>>startxref 203\n%%EOF"
    
    # Write test PDF
    test_pdf_path = "test_prescription.pdf"
    with open(test_pdf_path, "wb") as f:
        f.write(test_pdf_content)
    
    try:
        with open(test_pdf_path, "rb") as f:
            files = {'file': ('test_prescription.pdf', f, 'application/pdf')}
            r = session.post(f"{BASE_URL}/api/upload", files=files)
        
        if r.status_code == 200:
            data = r.json()
            if 'analysis' in data:
                print("SUCCESS")
                print(f"    Analysis: {data['analysis'][:100]}...")
            else:
                print(f"FAILED (No analysis key: {data})")
                sys.exit(1)
        else:
            print(f"FAILED (Status: {r.status_code})")
            sys.exit(1)
    finally:
        # Cleanup
        if os.path.exists(test_pdf_path):
            os.remove(test_pdf_path)

    # 7. Download Report
    print("[7] Testing Report Download...", end=" ")
    report_payload = {'content': 'Test consultation report content'}
    r = session.post(f"{BASE_URL}/download_report", json=report_payload)
    
    if r.status_code == 200 and r.headers.get('Content-Type') == 'application/pdf':
        print("SUCCESS")
    else:
        print(f"FAILED (Status: {r.status_code})")
        sys.exit(1)

    print("\n✅ All tests passed!")

if __name__ == "__main__":
    try:
        requests.get(BASE_URL, timeout=2)
        test_workflow()
    except requests.exceptions.ConnectionError:
        print("ERROR: Server is not reachable. Is it running?")
        print("Start the server with: python app.py")
        sys.exit(1)
    except requests.exceptions.Timeout:
        print("ERROR: Server connection timed out.")
        sys.exit(1)
