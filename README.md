# SQL Chatbot + Apache Superset

Doğal dilde soru sorup SQL veritabanından veri çeken, sonuçları **tablo + grafik + Türkçe cevap** olarak gösteren rol bazlı chatbot. Sorgular **Apache Superset API** üzerinden çalıştırılır.

![Python](https://img.shields.io/badge/Python-3.10+-blue) ![Streamlit](https://img.shields.io/badge/Streamlit-1.28+-red) ![Gemini](https://img.shields.io/badge/Google-Gemini%20API-green)

---

## Özellikler

- **Text-to-SQL:** Doğal dil → Gemini AI → SQL üretimi
- **Superset entegrasyonu:** Sorgular Superset SQL Lab API ile çalışır
- **Rol bazlı erişim:** Admin, Satış Müdürü, Müzik Editörü, ABD Temsilcisi (şema filtreleme + satır filtresi)
- **Güvenlik:** Sadece SELECT, yasaklı komut kontrolü, yetkisiz tablo engeli
- **Grafik:** Sonuca göre otomatik bar/line/pie chart (Plotly)
- **Chinook veritabanı:** Hazır örnek veri (11 tablo)

---

## Gereksinimler

- Python 3.10+
- Docker & Docker Compose (Superset için)
- [Google Gemini API Key](https://aistudio.google.com/apikey) (ücretsiz kota)

---

## Kurulum

### 1. Repoyu klonla

```bash
git clone https://github.com/EsraGumus7/sql-chatbot-superset.git
cd sql-chatbot-superset
```

### 2. Chinook veritabanını indir

Chinook SQLite dosyasını [buradan](https://github.com/lerocha/chinook-database/raw/refs/heads/master/ChinookDatabase/DataSources/Chinook_Sqlite.sqlite) indirip proje klasörüne `chinook.db` adıyla kaydet.

```bash
# Windows (PowerShell)
Invoke-WebRequest -Uri "https://github.com/lerocha/chinook-database/raw/refs/heads/master/ChinookDatabase/DataSources/Chinook_Sqlite.sqlite" -OutFile "chinook.db"
```

### 3. Python bağımlılıklarını kur

```bash
pip install -r requirements.txt
```

### 4. Superset'i başlat (Docker)

```bash
docker compose up -d
```

İlk seferde Superset'in ayağa kalkması 1–2 dakika sürebilir. Ardından:

```bash
# Veritabanı migration (ilk kurulumda bir kez)
docker exec superset superset db upgrade
docker exec superset superset fab create-admin --username admin --firstname Admin --lastname Admin --email admin@admin.com --password admin
docker exec superset superset init
```

Chinook'u Superset'e bağlamak için (bir kez):

```bash
python setup_superset.py
```

### 5. Chatbot'u çalıştır

```bash
streamlit run app.py
```

Tarayıcıda **http://localhost:8501** açılır.

---

## Kullanım

1. Sol panelden **Rol** seç (örn. Yönetici).
2. **Gemini API Key**'i yapıştır ([Google AI Studio](https://aistudio.google.com/apikey)).
3. **Model** seç (örn. gemini-2.5-flash-lite).
4. Alttaki kutuya doğal dilde soru yaz:
   - *"Toplam kaç müşteri var?"*
   - *"Hangi ülkeden kaç müşteri var?"*
   - *"En çok satan 5 şarkı hangisi?"*

Sonuç: üretilen SQL, tablo, otomatik grafik ve Türkçe cevap.

---

## Proje yapısı

| Dosya | Açıklama |
|-------|----------|
| `app.py` | Ana Streamlit uygulaması (rol, Superset API, grafik) |
| `docker-compose.yml` | Superset container tanımı |
| `superset_config.py` | Superset ayarları (SQLite izni vb.) |
| `setup_superset.py` | Chinook DB'yi Superset'e bağlayan script |
| `test_accuracy.py` | Örnek sorular için doğruluk testi |
| `chinook.db` | Chinook SQLite veritabanı (indirilir) |

---

## Rol ve erişim

| Rol | Tablolar | Özel kısıt |
|-----|----------|------------|
| Yönetici | Tümü | - |
| Satış Müdürü | Customer, Invoice, Track, Album, Artist... | - |
| Müzik Editörü | Track, Album, Artist, Genre, Playlist... | - |
| ABD Satış Temsilcisi | Customer, Invoice, InvoiceLine | Sadece USA verileri |

---

## Teknolojiler

- **Python 3**, **Streamlit**, **Pandas**, **Plotly**
- **Google Gemini API** (Text-to-SQL + cevap + grafik önerisi)
- **Apache Superset** (Docker), **SQLite** (Chinook)

---

## Lisans

MIT
