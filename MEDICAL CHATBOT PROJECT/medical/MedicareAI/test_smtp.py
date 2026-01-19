import requests

BASE_URL = "http://127.0.0.1:5000"

def test_registration():
    email = "unique_tester@example.com"
    print(f"Testing registration for {email}...")
    try:
        response = requests.post(f"{BASE_URL}/register", data={'email': email}, allow_redirects=True)
        print(f"Status Code: {response.status_code}")
        print(f"Final URL: {response.url}")
        if "verify-registration" in response.url:
            print("SUCCESS: Redirected to verification page.")
        else:
            print("FAILURE: Did not redirect as expected.")
    except Exception as e:
        print(f"ERROR: {e}")

if __name__ == "__main__":
    test_registration()
