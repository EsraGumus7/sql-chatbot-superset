import sqlite3

conn = sqlite3.connect("chinook.db")
cur = conn.cursor()

cur.execute("SELECT name FROM sqlite_master WHERE type='table'")
tables = cur.fetchall()

print("=== CHINOOK VERITABANI ===")
print(f"Toplam {len(tables)} tablo:\n")

for t in tables:
    name = t[0]
    count = cur.execute(f"SELECT COUNT(*) FROM [{name}]").fetchone()[0]
    print(f"  {name:20s} -> {count} satır")

conn.close()
