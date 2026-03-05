import re
import json
import time
import requests
import pandas as pd
import plotly.express as px
import streamlit as st
import google.generativeai as genai

SUPERSET_URL = "http://localhost:8088"
SUPERSET_USER = "admin"
SUPERSET_PASS = "admin"
MODELS = ["gemini-2.5-flash-lite", "gemini-2.5-flash", "gemini-3-flash-preview", "gemini-2.0-flash-lite", "gemini-2.0-flash"]

# --- Rol Tanımları ---

ROLES = {
    "admin": {
        "label": "Admin",
        "password": "admin123",
        "allowed_tables": "*",
        "row_filters": {},
        "description": "Tüm tablolara tam erişim",
    },
    "sales": {
        "label": "Satış Müdürü",
        "password": "sales123",
        "allowed_tables": ["Customer", "Invoice", "InvoiceLine", "Track", "Album", "Artist"],
        "row_filters": {},
        "description": "Müşteri, fatura ve müzik verilerine erişim",
    },
    "music_editor": {
        "label": "Müzik Editörü",
        "password": "music123",
        "allowed_tables": ["Track", "Album", "Artist", "Genre", "MediaType", "Playlist", "PlaylistTrack"],
        "row_filters": {},
        "description": "Sadece müzik kataloğuna erişim",
    },
    "us_sales": {
        "label": "ABD Satış Temsilcisi",
        "password": "us123",
        "allowed_tables": ["Customer", "Invoice", "InvoiceLine"],
        "row_filters": {"Customer": "Country = 'USA'", "Invoice": "BillingCountry = 'USA'"},
        "description": "Sadece ABD müşteri ve faturalarına erişim",
    },
}

BLOCKED_KEYWORDS = ["DROP", "DELETE", "UPDATE", "INSERT", "ALTER", "CREATE", "TRUNCATE", "EXEC", "EXECUTE", "--", ";--"]


# --- Superset API ---

def get_superset_session():
    if "superset_session" in st.session_state and st.session_state.superset_session:
        return st.session_state.superset_session

    session = requests.Session()
    login_resp = session.post(f"{SUPERSET_URL}/api/v1/security/login", json={
        "username": SUPERSET_USER,
        "password": SUPERSET_PASS,
        "provider": "db"
    })

    if login_resp.status_code != 200:
        return None

    access_token = login_resp.json()["access_token"]
    session.headers.update({
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json"
    })

    csrf_resp = session.get(f"{SUPERSET_URL}/api/v1/security/csrf_token/")
    if csrf_resp.status_code == 200:
        csrf_token = csrf_resp.json()["result"]
        session.headers["X-CSRFToken"] = csrf_token
        session.headers["Referer"] = SUPERSET_URL

    st.session_state.superset_session = session
    return session


def get_superset_db_id(session):
    resp = session.get(f"{SUPERSET_URL}/api/v1/database/")
    if resp.status_code == 200:
        for db in resp.json().get("result", []):
            if db["database_name"] == "Chinook":
                return db["id"]
    return None


def _run_sql(session, db_id, sql):
    resp = session.post(f"{SUPERSET_URL}/api/v1/sqllab/execute/", json={
        "database_id": db_id, "sql": sql, "runAsync": False, "schema": "main"
    })
    if resp.status_code == 200:
        data = resp.json()
        columns = [c["column_name"] for c in data.get("columns", [])]
        return [dict(zip(columns, [row.get(c) for c in columns])) for row in data.get("data", [])]
    return []


@st.cache_data(ttl=300, show_spinner="Şema yükleniyor...")
def get_schema_from_superset(_session, db_id, allowed_tables=None):
    session = _session
    tables_resp = session.get(f"{SUPERSET_URL}/api/v1/database/{db_id}/tables/?q=(schema_name:main)")
    if tables_resp.status_code != 200:
        return [], "Şema alınamadı"

    all_tables = [t["value"] for t in tables_resp.json().get("result", [])]

    if allowed_tables and allowed_tables != "*":
        tables = [t for t in all_tables if t in allowed_tables]
    else:
        tables = all_tables

    schema_parts = []
    for table in tables:
        cols = _run_sql(session, db_id, f"PRAGMA table_info([{table}])")
        if cols:
            col_defs = ", ".join(f"{c['name']} ({c['type']})" for c in cols)
            schema_parts.append(f"Table: {table}\n  Columns: {col_defs}")

        fks = _run_sql(session, db_id, f"PRAGMA foreign_key_list([{table}])")
        for fk in fks:
            ref_table = fk.get("table", "")
            if allowed_tables == "*" or ref_table in (allowed_tables or []):
                schema_parts.append(f"  FK: {table}.{fk.get('from','')} -> {ref_table}.{fk.get('to','')}")

    return tables, "\n".join(schema_parts)


def run_query_superset(session, db_id, sql):
    payload = {
        "database_id": db_id,
        "sql": sql,
        "runAsync": False,
        "schema": "main",
    }
    resp = session.post(f"{SUPERSET_URL}/api/v1/sqllab/execute/", json=payload)

    if resp.status_code != 200:
        return None, None, f"Superset API hatası: {resp.status_code} - {resp.text}"

    data = resp.json()

    if data.get("status") == "error":
        return None, None, data.get("error", "Bilinmeyen hata")

    columns = [col["column_name"] for col in data.get("columns", [])]
    rows = data.get("data", [])
    row_tuples = [tuple(row.get(c, None) for c in columns) for row in rows]

    return columns, row_tuples, None


# --- Yardımcı Fonksiyonlar ---

def safe_generate(model, prompt, max_retries=3):
    for attempt in range(max_retries):
        try:
            return model.generate_content(prompt)
        except Exception as e:
            if "429" in str(e) and attempt < max_retries - 1:
                wait = 20 * (attempt + 1)
                st.warning(f"Kota aşıldı, {wait}s bekleniyor... (deneme {attempt + 2}/{max_retries})")
                time.sleep(wait)
            else:
                raise e


def validate_sql(sql, allowed_tables):
    sql_upper = sql.upper().strip()

    for keyword in BLOCKED_KEYWORDS:
        if keyword in sql_upper:
            return False, f"Yasaklı komut tespit edildi: {keyword}"

    if not sql_upper.startswith("SELECT"):
        return False, "Sadece SELECT sorguları çalıştırılabilir."

    if allowed_tables != "*":
        found_tables = re.findall(r'\bFROM\s+(\w+)|\bJOIN\s+(\w+)', sql_upper)
        for match in found_tables:
            table = (match[0] or match[1]).strip()
            if table and table not in [t.upper() for t in allowed_tables]:
                return False, f"Bu tabloya erişim yetkiniz yok: {table}"

    return True, "OK"


def apply_row_filters(sql, row_filters):
    if not row_filters:
        return sql

    for table, condition in row_filters.items():
        pattern = re.compile(
            rf'(FROM\s+{table}|JOIN\s+{table})(\s+AS\s+\w+|\s+\w+)?\s*(WHERE)?',
            re.IGNORECASE
        )
        match = pattern.search(sql)
        if match:
            alias = ""
            if match.group(2):
                alias = match.group(2).strip().split()[-1] + "."
            filter_condition = condition.replace(table + ".", alias) if alias else condition

            if match.group(3):
                sql = sql[:match.end()] + f" {filter_condition} AND" + sql[match.end():]
            else:
                insert_pos = match.end(2) if match.group(2) else match.end(1)
                remaining = sql[insert_pos:]
                if remaining.strip().upper().startswith("WHERE"):
                    sql = sql[:insert_pos] + remaining.replace("WHERE", f"WHERE {filter_condition} AND", 1)
                else:
                    sql = sql[:insert_pos] + f" WHERE {filter_condition}" + remaining

    return sql


def generate_sql(model, schema, question):
    prompt = f"""You are a SQL expert. Given the following SQLite database schema, 
write a SQL query that answers the user's question.

RULES:
- Return ONLY the SQL query, nothing else.
- Do NOT wrap the query in markdown code blocks or backticks.
- Use only the tables and columns from the schema below.
- Always use proper JOINs when data from multiple tables is needed.
- ONLY write SELECT queries. Never write INSERT, UPDATE, DELETE, DROP, or any other modifying query.

DATABASE SCHEMA:
{schema}

USER QUESTION: {question}

SQL QUERY:"""

    response = safe_generate(model, prompt)
    sql = response.text.strip()
    sql = sql.replace("```sql", "").replace("```", "").strip()
    return sql


def format_answer(model, question, columns, rows):
    if not rows:
        return "Sorgu sonucu boş döndü. Farklı bir soru deneyin."

    max_rows = min(len(rows), 20)
    sample = rows[:max_rows]
    data_str = f"Columns: {columns}\nRows ({len(rows)} total):\n"
    for row in sample:
        data_str += f"  {row}\n"

    prompt = f"""Based on the following SQL query result, give a brief and clear answer 
to the user's question in Turkish. Be concise.

USER QUESTION: {question}

QUERY RESULT:
{data_str}

ANSWER (in Turkish):"""

    response = safe_generate(model, prompt)
    return response.text.strip()


def suggest_chart(model, question, columns, rows):
    if not rows or len(columns) < 2:
        return None

    sample = rows[:5]
    data_str = f"Columns: {columns}\nSample rows: {sample}"

    prompt = f"""Given this SQL query result, suggest the best chart type to visualize it.

USER QUESTION: {question}
DATA: {data_str}

Reply with ONLY a JSON object, nothing else:
{{"chart_type": "bar" or "line" or "pie" or "none", "x": "column_name_for_x_axis", "y": "column_name_for_y_axis", "title": "chart title in Turkish"}}

Use "none" if the data is not suitable for visualization (e.g. single value, too many text columns).
"""

    try:
        response = safe_generate(model, prompt)
        text = response.text.strip().replace("```json", "").replace("```", "").strip()
        return json.loads(text)
    except Exception:
        return None


def render_chart(df, chart_info):
    if not chart_info or chart_info.get("chart_type") == "none":
        return

    ct = chart_info["chart_type"]
    x = chart_info.get("x", df.columns[0])
    y = chart_info.get("y", df.columns[1])
    title = chart_info.get("title", "")

    if x not in df.columns or y not in df.columns:
        return

    try:
        if ct == "bar":
            fig = px.bar(df, x=x, y=y, title=title)
        elif ct == "line":
            fig = px.line(df, x=x, y=y, title=title)
        elif ct == "pie":
            fig = px.pie(df, names=x, values=y, title=title)
        else:
            return
        st.plotly_chart(fig, use_container_width=True)
    except Exception:
        pass


# --- Streamlit UI ---

st.set_page_config(page_title="SQL Chatbot + Superset", page_icon="💬", layout="wide")

if "messages" not in st.session_state:
    st.session_state.messages = []
if "superset_session" not in st.session_state:
    st.session_state.superset_session = None

# --- Sidebar: Tüm ayarlar burada ---
role_labels = {k: v["label"] for k, v in ROLES.items()}

with st.sidebar:
    st.header("🔐 Giriş & Ayarlar")

    selected_role = st.selectbox("Rol", list(ROLES.keys()), format_func=lambda x: role_labels[x])
    role = ROLES[selected_role]

    api_key = st.text_input("Gemini API Key", type="password")
    selected_model = st.selectbox("Model", MODELS, index=1)

    st.divider()
    st.caption(f"**Rol:** {role['label']}")
    st.caption(role["description"])

    superset_session = get_superset_session()
    superset_connected = superset_session is not None
    db_id = get_superset_db_id(superset_session) if superset_connected else None

    if superset_connected and db_id:
        st.success("🟢 Superset bağlı")
    else:
        st.error("🔴 Superset bağlantısı yok")

    st.divider()
    st.header("📊 Erişilebilir Tablolar")

    if superset_connected and db_id:
        try:
            at = tuple(role["allowed_tables"]) if isinstance(role["allowed_tables"], list) else role["allowed_tables"]
            allowed_tables, schema = get_schema_from_superset(superset_session, db_id, at)
        except Exception as e:
            allowed_tables, schema = [], f"Şema hatası: {e}"
    else:
        allowed_tables, schema = [], "Superset bağlantısı yok"

    for t in allowed_tables:
        filter_info = f" 🔒 {role['row_filters'][t]}" if t in role.get("row_filters", {}) else ""
        st.text(f"  ✅ {t}{filter_info}")

    with st.expander("Şema Detayı"):
        st.code(schema, language="text")

    if st.button("🗑️ Sohbeti Temizle", use_container_width=True):
        st.session_state.messages = []
        st.rerun()

    st.divider()
    st.markdown("**Demo Şifreleri (Kullanılmıyor)**")
    st.caption("Rol seçimi soldaki dropdown'dan yapılır")

# --- Ana Sayfa ---
st.title("💬 SQL Chatbot + Superset")
st.caption(f"Rol: **{role['label']}** | Sorgu: **Superset API** üzerinden")

if not superset_connected or not db_id:
    st.error("Superset'e bağlanılamadı. Superset'in çalıştığından emin olun (localhost:8088)")
    st.stop()

if not api_key:
    st.info("👈 Sol panelden Gemini API Key girin ve rol seçin.")
    st.stop()

genai.configure(api_key=api_key)
model = genai.GenerativeModel(selected_model)

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

if question := st.chat_input("Sorunuzu yazın... (ör: En çok satan 5 şarkı hangisi?)"):
    st.session_state.messages.append({"role": "user", "content": question})
    with st.chat_message("user"):
        st.markdown(question)

    with st.chat_message("assistant"):
        with st.spinner("SQL oluşturuluyor..."):
            sql = generate_sql(model, schema, question)

        is_valid, validation_msg = validate_sql(sql, role["allowed_tables"])

        if not is_valid:
            st.error(f"⛔ Erişim Engellendi: {validation_msg}")
            response_text = f"⛔ **Erişim Engellendi:** {validation_msg}\n\n**Üretilen SQL:**\n```sql\n{sql}\n```"
        else:
            filtered_sql = apply_row_filters(sql, role.get("row_filters", {}))

            st.markdown("**Oluşturulan SQL:**")
            st.code(filtered_sql, language="sql")

            with st.spinner("Sorgu Superset üzerinden çalıştırılıyor..."):
                columns, rows, error = run_query_superset(superset_session, db_id, filtered_sql)

            if error:
                st.error(f"SQL Hatası: {error}")
                response_text = f"**SQL:**\n```sql\n{filtered_sql}\n```\n\n❌ Hata: {error}"
            else:
                df = pd.DataFrame(rows, columns=columns)
                st.dataframe(df, use_container_width=True)

                with st.spinner("Grafik oluşturuluyor..."):
                    chart_info = suggest_chart(model, question, columns, rows)
                    render_chart(df, chart_info)

                with st.spinner("Cevap hazırlanıyor..."):
                    answer = format_answer(model, question, columns, rows)

                st.markdown("**Cevap:**")
                st.markdown(answer)
                response_text = f"**SQL:**\n```sql\n{filtered_sql}\n```\n\n**Sonuç:** {len(rows)} satır\n\n**Cevap:** {answer}"

        st.session_state.messages.append({"role": "assistant", "content": response_text})
