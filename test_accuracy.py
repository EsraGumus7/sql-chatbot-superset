import sqlite3

DB_PATH = "chinook.db"

test_cases = [
    {
        "question": "En çok satan 5 şarkı hangisi?",
        "expected_sql": """
            SELECT T.Name, SUM(IL.Quantity) as ToplamSatis
            FROM Track T
            JOIN InvoiceLine IL ON T.TrackId = IL.TrackId
            GROUP BY T.TrackId, T.Name
            ORDER BY ToplamSatis DESC
            LIMIT 5
        """
    },
    {
        "question": "Hangi ülkeden kaç müşteri var?",
        "expected_sql": """
            SELECT Country, COUNT(*) as MusteriSayisi
            FROM Customer
            GROUP BY Country
            ORDER BY MusteriSayisi DESC
        """
    },
    {
        "question": "Toplam kaç şarkı var?",
        "expected_sql": "SELECT COUNT(*) FROM Track"
    },
    {
        "question": "En pahalı 3 şarkı hangisi?",
        "expected_sql": """
            SELECT Name, UnitPrice
            FROM Track
            ORDER BY UnitPrice DESC
            LIMIT 3
        """
    },
    {
        "question": "Rock türünde kaç şarkı var?",
        "expected_sql": """
            SELECT COUNT(*)
            FROM Track T
            JOIN Genre G ON T.GenreId = G.GenreId
            WHERE G.Name = 'Rock'
        """
    },
]

def run_query(sql):
    conn = sqlite3.connect(DB_PATH)
    try:
        cur = conn.execute(sql)
        columns = [desc[0] for desc in cur.description]
        rows = cur.fetchall()
        conn.close()
        return columns, rows
    except Exception as e:
        conn.close()
        return None, str(e)


print("=" * 60)
print("DOGRULUK TESTI - Beklenen SQL Sonuclari")
print("=" * 60)

for i, tc in enumerate(test_cases, 1):
    print(f"\n--- Test {i}: {tc['question']} ---")
    columns, rows = run_query(tc["expected_sql"])
    if columns is None:
        print(f"  HATA: {rows}")
    else:
        print(f"  Sutunlar: {columns}")
        for row in rows[:5]:
            print(f"  {row}")
        if len(rows) > 5:
            print(f"  ... ve {len(rows) - 5} satir daha")
        print(f"  Toplam: {len(rows)} satir")

print("\n" + "=" * 60)
print("Bu sonuclari chatbot'un verdigi sonuclarla karsilastirin.")
print("=" * 60)
