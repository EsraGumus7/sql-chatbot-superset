import requests

BASE_URL = "http://localhost:8088"

session = requests.Session()
login_resp = session.post(f"{BASE_URL}/api/v1/security/login", json={
    "username": "admin", "password": "admin", "provider": "db"
})
token = login_resp.json()["access_token"]
session.headers.update({
    "Authorization": f"Bearer {token}",
    "Content-Type": "application/json"
})

csrf_resp = session.get(f"{BASE_URL}/api/v1/security/csrf_token/")
csrf_token = csrf_resp.json()["result"]
session.headers["X-CSRFToken"] = csrf_token
session.headers["Referer"] = BASE_URL

# Get DB ID
db_resp = session.get(f"{BASE_URL}/api/v1/database/")
db_id = None
for db in db_resp.json().get("result", []):
    if db["database_name"] == "Chinook":
        db_id = db["id"]
        break
print(f"DB ID: {db_id}")

# Get tables
tables_resp = session.get(f"{BASE_URL}/api/v1/database/{db_id}/tables/?q=(schema_name:main)")
print(f"\nTables endpoint status: {tables_resp.status_code}")
tables = tables_resp.json().get("result", [])
print(f"Tables: {[t['value'] for t in tables]}")

# Get metadata for first table
table_name = tables[0]["value"] if tables else "Album"
print(f"\nMetadata for '{table_name}':")

meta_resp = session.get(f"{BASE_URL}/api/v1/database/{db_id}/table_metadata/main/{table_name}")
print(f"Status: {meta_resp.status_code}")
if meta_resp.status_code == 200:
    meta = meta_resp.json()
    print(f"Columns: {[c['column_name'] for c in meta.get('columns', [])]}")
    print(f"FKs: {meta.get('foreignKeys', [])}")
else:
    print(f"Error: {meta_resp.text[:500]}")

# Also try without schema prefix
print(f"\nTrying without schema prefix:")
meta_resp2 = session.get(f"{BASE_URL}/api/v1/database/{db_id}/table_metadata/{table_name}")
print(f"Status: {meta_resp2.status_code}")
if meta_resp2.status_code == 200:
    print(f"Columns: {[c['column_name'] for c in meta_resp2.json().get('columns', [])]}")

# Try the table extra metadata endpoint
print(f"\nTrying table_extra_metadata:")
meta_resp3 = session.get(f"{BASE_URL}/api/v1/database/{db_id}/table_extra/{table_name}/main/")
print(f"Status: {meta_resp3.status_code}")

# Test a SQL query
print(f"\n--- SQL Query Test ---")
sql_resp = session.post(f"{BASE_URL}/api/v1/sqllab/execute/", json={
    "database_id": db_id,
    "sql": "SELECT * FROM Album LIMIT 3",
    "runAsync": False,
    "schema": "main"
})
print(f"SQL Status: {sql_resp.status_code}")
if sql_resp.status_code == 200:
    data = sql_resp.json()
    print(f"Columns: {[c['column_name'] for c in data.get('columns', [])]}")
    print(f"Rows: {data.get('data', [])[:3]}")
else:
    print(f"Error: {sql_resp.text[:500]}")
