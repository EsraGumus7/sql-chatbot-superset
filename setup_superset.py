import requests

BASE_URL = "http://localhost:8088"

session = requests.Session()

# Login and get tokens
login_resp = session.post(f"{BASE_URL}/api/v1/security/login", json={
    "username": "admin",
    "password": "admin",
    "provider": "db"
})
print(f"Login: {login_resp.status_code}")
tokens = login_resp.json()
access_token = tokens["access_token"]
print(f"Token alındı: {access_token[:20]}...")

headers = {
    "Authorization": f"Bearer {access_token}",
    "Content-Type": "application/json"
}

# Get CSRF token
csrf_resp = session.get(f"{BASE_URL}/api/v1/security/csrf_token/", headers=headers)
csrf_token = csrf_resp.json()["result"]
headers["X-CSRFToken"] = csrf_token
headers["Referer"] = BASE_URL
print(f"CSRF token alındı")

# Add Chinook database
db_payload = {
    "database_name": "Chinook",
    "engine": "sqlite",
    "sqlalchemy_uri": "sqlite:////app/chinook.db",
    "expose_in_sqllab": True,
    "allow_run_async": False,
    "allow_ctas": False,
    "allow_cvas": False,
    "allow_dml": False,
}

db_resp = session.post(f"{BASE_URL}/api/v1/database/", headers=headers, json=db_payload)
print(f"Database ekleme: {db_resp.status_code}")
print(f"Yanıt: {db_resp.json()}")

if db_resp.status_code in [201, 200]:
    db_id = db_resp.json().get("id")
    print(f"\nChinook veritabanı Superset'e bağlandı! DB ID: {db_id}")

    # List datasets (tables)
    datasets_resp = session.get(f"{BASE_URL}/api/v1/database/{db_id}/tables/?q=(schema_name:main)", headers=headers)
    if datasets_resp.status_code == 200:
        print(f"\nTablolar:")
        for t in datasets_resp.json().get("result", []):
            print(f"  - {t}")
else:
    print(f"\nHata oluştu: {db_resp.text}")
