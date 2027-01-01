"""Tally Party Management - Streamlit + SQLite (Aqua-inspired edition).

Single file, no extra folders needed.
Run with:  python3 -m streamlit run tally_party_management.py
"""

print("1. Tally app started", flush=True)  # shows in the terminal

import hashlib
import hmac
import inspect
import io
import os
import re
import sqlite3
import sys
from contextlib import contextmanager
from datetime import date
from html import escape

import streamlit as st

# ============================================================
# WINDOWS FIX
# ============================================================

def quiet_windows_disconnects():
    """Hide the harmless WinError 10054 printed when a browser tab drops the connection."""
    from asyncio import proactor_events

    transport = proactor_events._ProactorBasePipeTransport
    if getattr(transport, "_quiet", False):  # already done on an earlier run
        return
    original = transport._call_connection_lost

    def call_connection_lost(self, exc):
        try:
            original(self, exc)
        except ConnectionResetError:
            pass

    transport._call_connection_lost = call_connection_lost
    transport._quiet = True


if sys.platform == "win32":
    quiet_windows_disconnects()


# ============================================================
# CONFIGURATION
# ============================================================

st.set_page_config(page_title="Tally Party Management", page_icon="💰", layout="wide")


# newer Streamlit uses width="stretch", older versions use use_container_width
WIDE = ({"width": "stretch"} if "width" in inspect.signature(st.button).parameters
        else {"use_container_width": True})

DB_NAME = "tally.db"
DEFAULT_USERNAME = "Anoorup"
DEFAULT_PASSWORD = "Anoorup@83"  # login set up on first run of this version
HASH_ROUNDS = 200_000
PHONE_PATTERN = re.compile(r"\+?\d{6,15}")


# ============================================================
# NAVY DIAMOND THEME
# ============================================================

THEME_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=Plus+Jakarta+Sans:wght@500;600;700;800&display=swap');

:root {
  --ink:#12354b;
  --muted:#5c7888;
  --line:rgba(30,105,135,.16);
  --panel:rgba(255,255,255,.94);
  --navy:#062b3b;
  --teal:#0d7897;
}

/* AquaAI-inspired pale blue background */
.stApp {
  color:var(--ink);
  background:
    radial-gradient(circle at 92% 8%, rgba(72,190,218,.20), transparent 24%),
    radial-gradient(circle at 8% 85%, rgba(80,190,210,.15), transparent 28%),
    linear-gradient(135deg,#e8faff 0%,#d9f1fa 48%,#effaff 100%);
  background-attachment:fixed;
}
header[data-testid="stHeader"] { background:rgba(240,251,255,.75); }
.block-container { max-width:1440px; padding-top:2rem; padding-bottom:3rem; }
html, body, .stApp, input, textarea, button { font-family:'Inter',sans-serif; }
.stApp h1, .stApp h2, .stApp h3 {
  font-family:'Plus Jakarta Sans',sans-serif;
  color:#103e55;
  letter-spacing:-.025em;
}
.stApp p, .stApp label, .stApp [data-testid="stMarkdownContainer"] { color:var(--ink); }

/* Large blue-to-cyan hero */
.hero {
  position:relative;
  overflow:hidden;
  padding:34px 38px;
  margin:0 0 24px;
  border-radius:27px;
  border:1px solid rgba(255,255,255,.32);
  background:linear-gradient(108deg,#07506c 0%,#087da0 42%,#22b9ce 100%);
  box-shadow:0 18px 38px -22px rgba(0,91,125,.55);
}
.hero::before {
  content:"";
  position:absolute;
  width:240px;height:240px;
  right:-55px;top:-125px;
  border-radius:50%;
  background:rgba(255,255,255,.10);
}
.hero::after {
  content:"";
  position:absolute;
  width:120px;height:120px;
  right:145px;bottom:-85px;
  border-radius:50%;
  background:rgba(255,255,255,.08);
}
.hero h1 {
  position:relative;z-index:1;
  margin:0;padding:0;
  color:#fff!important;
  font-size:clamp(2rem,4vw,3.2rem);
  font-weight:800;
  line-height:1.15;
  text-shadow:0 2px 12px rgba(0,30,50,.16);
}
.hero p {
  position:relative;z-index:1;
  margin:10px 0 0;
  padding:0;
  color:#e5fbff!important;
  font-size:1rem;
  font-weight:500;
}
.hero h1,.hero p { padding-right:90px!important; }

/* Dashboard summary cards */
.cards {
  display:grid;
  grid-template-columns:repeat(auto-fit,minmax(185px,1fr));
  gap:17px;
  margin:8px 0 24px;
}
.card {
  position:relative;
  min-height:142px;
  overflow:hidden;
  padding:22px 21px;
  border:1px solid rgba(255,255,255,.45);
  border-radius:21px;
  background:linear-gradient(140deg,var(--card1),var(--card2));
  box-shadow:0 14px 28px -17px rgba(16,70,90,.48);
  transition:transform .25s ease,box-shadow .25s ease;
  animation:cardFloat 4.8s ease-in-out infinite;
  will-change:transform;
}
@keyframes cardFloat {
  0%,100% { transform:translateY(0); }
  50% { transform:translateY(-10px); }
}
.card:nth-child(2) { animation-delay:-1.2s; }
.card:nth-child(3) { animation-delay:-2.4s; }
.card:nth-child(4) { animation-delay:-3.6s; }
.card:nth-child(5) { animation-delay:-.7s; }
.card::after {
  content:"";
  position:absolute;
  width:105px;height:105px;
  right:-22px;bottom:-38px;
  border-radius:50%;
  background:rgba(255,255,255,.16);
}
.card:hover { animation-play-state:paused;transform:translateY(-13px) scale(1.025);box-shadow:0 22px 36px -16px rgba(16,70,90,.58); }
.card span {
  position:relative;z-index:1;
  display:block;
  color:rgba(255,255,255,.92);
  font-size:.83rem;
  font-weight:700;
  letter-spacing:.01em;
}
.card strong {
  position:relative;z-index:1;
  display:block;
  margin-top:25px;
  color:#fff;
  font-family:'Plus Jakarta Sans',sans-serif;
  font-size:clamp(1.15rem,1.8vw,1.65rem);
  font-weight:800;
  font-variant-numeric:lining-nums;
  overflow-wrap:anywhere;
}
.card:nth-child(1) { --card1:#087d9c;--card2:#39b9ce; }
.card:nth-child(2) { --card1:#15966d;--card2:#42c99a; }
.card:nth-child(3) { --card1:#7650b5;--card2:#a17ad9; }
.card:nth-child(4) { --card1:#d47b19;--card2:#f0aa43; }
.card:nth-child(5) { --card1:#bd4654;--card2:#e2767e; }

/* Forms, expanders and tables */
[data-testid="stForm"], [data-testid="stExpander"] details {
  background:rgba(255,255,255,.88);
  border:1px solid rgba(30,105,135,.15);
  border-radius:20px;
  box-shadow:0 12px 28px -22px rgba(20,75,95,.45);
}
[data-testid="stDataFrame"] {
  border:1px solid rgba(30,105,135,.18);
  border-radius:16px;
  overflow:hidden;
  box-shadow:0 12px 25px -20px rgba(20,75,95,.45);
}
.stButton button,.stDownloadButton button,.stFormSubmitButton button {
  min-height:45px;
  border-radius:13px;
  border:1px solid rgba(15,112,145,.18);
  font-weight:700;
  transition:.2s ease;
}
.stButton button[kind="primary"],.stFormSubmitButton button,
button[kind="primary"] {
  color:#fff!important;
  background:linear-gradient(110deg,#087b9b,#19b7c8)!important;
  border:0!important;
  box-shadow:0 7px 18px -10px rgba(0,115,145,.75);
}
.stButton button:hover,.stDownloadButton button:hover,.stFormSubmitButton button:hover {
  transform:translateY(-2px);
  filter:brightness(1.04);
}

/* Sidebar: deep navy-teal like the reference */
[data-testid="stSidebar"] {
  background:
    radial-gradient(circle at 50% 0%,rgba(25,153,177,.22),transparent 32%),
    linear-gradient(180deg,#062d3d 0%,#041f2d 100%);
  border-right:1px solid rgba(255,255,255,.12);
  box-shadow:5px 0 25px rgba(0,48,67,.12);
}
[data-testid="stSidebar"] * { color:#edfaff; }
[data-testid="stSidebar"] h1,[data-testid="stSidebar"] h2,[data-testid="stSidebar"] h3 {
  color:#fff!important;
}
[data-testid="stSidebar"] div[data-testid="stRadio"],
[data-testid="stSidebar"] div[role="radiogroup"],
[data-testid="stSidebar"] div[role="radiogroup"] > * { width:100%; }
[data-testid="stSidebar"] div[role="radiogroup"] { gap:9px; }
[data-testid="stSidebar"] div[role="radiogroup"] label {
  width:100%;min-height:52px;margin:0;padding:11px 15px;
  align-items:center;cursor:pointer;
  border-radius:14px;
  border:1px solid rgba(255,255,255,.10);
  background:rgba(255,255,255,.075);
  transition:.2s;
}
[data-testid="stSidebar"] div[role="radiogroup"] label p {
  color:#e9f8fc!important;font-size:.98rem;font-weight:650;
}
[data-testid="stSidebar"] div[role="radiogroup"] label:hover {
  background:rgba(48,185,205,.18);transform:translateX(3px);
}
[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) {
  background:linear-gradient(110deg,#087b9b,#18afc1);
  border-color:rgba(170,245,255,.65);
  box-shadow:0 7px 18px -12px rgba(0,220,240,.8),inset 3px 0 0 #9df4f5;
}
[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) p { color:#fff!important; }
[data-testid="stSidebar"] div[role="radiogroup"] label > div:first-child:not(:has(p)) { display:none; }
[data-testid="stSidebar"] div[role="radiogroup"] label > div > div:first-child:not(:has(p)) { display:none; }
[data-testid="stSidebar"] .stButton button {
  min-height:48px;
  color:#fff!important;
  background:rgba(255,255,255,.08);
  border-color:rgba(255,255,255,.12);
}
[data-testid="stSidebar"] .stButton button:hover {
  background:#a83e50;border-color:#a83e50;
}
[data-testid="stSidebar"] :is([data-testid="stElementContainer"],.element-container,.stElementContainer,.stRadio,[role="radiogroup"]) {
  width:100%!important;
}

/* Inputs and readable labels */
.stApp [data-testid="stWidgetLabel"],
.stApp [data-testid="stWidgetLabel"] p,
.stApp [data-testid="stMarkdownContainer"] p,
.stApp [data-testid="stCheckbox"] label {
  color:#163e53!important;
}
.stApp :is([data-baseweb="input"],[data-baseweb="base-input"],[data-baseweb="select"] > div,
[data-testid="stNumberInputContainer"],[data-testid="stTextInputRootElement"],
[data-testid="stDateInput"] [role="group"]) {
  background:#fff!important;
  border-color:rgba(20,105,135,.22)!important;
  border-radius:10px!important;
}
.stApp input,.stApp textarea,.stApp [data-baseweb="select"] * {
  color:#12354b!important;
  -webkit-text-fill-color:#12354b;
}
.stApp input::placeholder,.stApp textarea::placeholder {
  color:#7893a1!important;
  -webkit-text-fill-color:#7893a1;
}
.stApp [data-testid="stAlertContainer"] {
  border-radius:13px;
  border:1px solid rgba(20,105,135,.16);
}
@media (max-width:767px) {
  .block-container { padding-top:1rem; }
  .hero { padding:25px 22px;border-radius:20px; }
  .hero h1,.hero p { padding-right:0!important; }
  .cards { grid-template-columns:repeat(2,minmax(0,1fr));gap:11px; }
  .card { min-height:125px;padding:16px;border-radius:17px; }
  .card strong { margin-top:19px; }
}
@media (prefers-reduced-motion:reduce) {
  *,*::before,*::after { transition:none!important; }
  .card { animation:none!important; }
}
</style>
"""

# Optional night mode layered over the Aqua-inspired light theme.
DAY_CSS = """
<style>
.stApp {
  color:#edf7ff;
  background:
    radial-gradient(circle at 85% 8%,rgba(25,155,190,.18),transparent 25%),
    linear-gradient(145deg,#071b32 0%,#092b43 55%,#061629 100%);
}
header[data-testid="stHeader"] { background:rgba(5,25,42,.55); }
.stApp h1,.stApp h2,.stApp h3,.stApp p,
.stApp [data-testid="stMarkdownContainer"] p,
.stApp [data-testid="stWidgetLabel"],
.stApp [data-testid="stWidgetLabel"] p { color:#eaf7ff!important; }
.hero { background:linear-gradient(108deg,#063b55,#086f91 48%,#159eaf); }
[data-testid="stForm"],[data-testid="stExpander"] details {
  background:rgba(8,37,57,.92);border-color:rgba(120,205,230,.22);
}
.stApp :is([data-baseweb="input"],[data-baseweb="base-input"],[data-baseweb="select"] > div,
[data-testid="stNumberInputContainer"],[data-testid="stTextInputRootElement"],
[data-testid="stDateInput"] [role="group"]) {
  background:#0c3048!important;border-color:rgba(120,205,230,.28)!important;
}
.stApp input,.stApp textarea,.stApp [data-baseweb="select"] * {
  color:#f2fbff!important;-webkit-text-fill-color:#f2fbff;
}
.stApp input::placeholder,.stApp textarea::placeholder {
  color:#a8c7d5!important;-webkit-text-fill-color:#a8c7d5;
}
.stApp [data-testid="stAlertContainer"] { background:#0c3048; }
.stDownloadButton button { background:#eafaff;color:#12354b; }
</style>
"""


def theme_switch():
    st.toggle("🌙 Night mode", key="day_mode")


# ============================================================
# DATABASE
# ============================================================

@contextmanager
def db():
    """Open a connection, commit on success, roll back on error, always close."""
    conn = sqlite3.connect(DB_NAME, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        with conn:
            yield conn
    finally:
        conn.close()


def query(sql, params=()):
    with db() as conn:
        return conn.execute(sql, params).fetchall()


def execute(sql, params=()):
    with db() as conn:
        conn.execute(sql, params)


def hash_password(password, salt=None):
    salt = salt or os.urandom(16).hex()
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), HASH_ROUNDS)
    return f"pbkdf2${salt}${digest.hex()}"


@st.cache_resource  # runs once per server process, not on every click
def init_database():
    with db() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS parties (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT UNIQUE NOT NULL,
                amount REAL NOT NULL DEFAULT 0,
                amount_words TEXT,
                add_date TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                party_id INTEGER NOT NULL,
                transaction_type TEXT NOT NULL,
                amount REAL NOT NULL,
                transaction_date TEXT NOT NULL,
                description TEXT,
                FOREIGN KEY (party_id) REFERENCES parties(id)
            );
            CREATE INDEX IF NOT EXISTS idx_txn_party_date
                ON transactions (party_id, transaction_date, id);
        """)
        columns = {row["name"] for row in conn.execute("PRAGMA table_info(parties)")}
        if "phone_number" not in columns:  # upgrade older databases
            conn.execute("ALTER TABLE parties ADD COLUMN phone_number TEXT DEFAULT ''")
        # Runs once per database: make sure the default login works, even on an older tally.db.
        # A password changed later in Account Settings is kept.
        if conn.execute("PRAGMA user_version").fetchone()[0] < 5:
            conn.execute(
                "INSERT INTO users (username, password_hash) VALUES (?, ?) "
                "ON CONFLICT(username) DO UPDATE SET password_hash = excluded.password_hash",
                (DEFAULT_USERNAME, hash_password(DEFAULT_PASSWORD)),
            )
            conn.execute("PRAGMA user_version = 5")


def check_login(username, password):
    rows = query("SELECT id, password_hash FROM users WHERE username = ?", (username,))
    if not rows:
        return False
    user_id, stored = rows[0]["id"], rows[0]["password_hash"]

    if stored.startswith("pbkdf2$"):
        return hmac.compare_digest(stored, hash_password(password, stored.split("$")[1]))

    # Old unsalted SHA-256 hash: verify it, then upgrade it silently.
    if hmac.compare_digest(stored, hashlib.sha256(password.encode()).hexdigest()):
        execute("UPDATE users SET password_hash = ? WHERE id = ?", (hash_password(password), user_id))
        return True
    return False


def get_parties():
    """All parties with credit, debit and balance, fetched in ONE query."""
    return [dict(row) for row in query("""
        SELECT p.id, p.name, COALESCE(p.phone_number, '') AS phone_number, p.add_date,
               COALESCE(SUM(CASE WHEN t.transaction_type = 'Credit' THEN t.amount END), 0) AS credit,
               COALESCE(SUM(CASE WHEN t.transaction_type = 'Debit'  THEN t.amount END), 0) AS debit
        FROM parties p
        LEFT JOIN transactions t ON t.party_id = p.id
        GROUP BY p.id
        ORDER BY p.name
    """)]


def get_ledger(party_id):
    """Newest first; SQLite calculates the running balance."""
    return [dict(row) for row in query("""
        SELECT id AS "ID", transaction_date AS "Date", transaction_type AS "Type", amount AS "Amount",
               COALESCE(description, '') AS "Description",
               ROUND(SUM(CASE WHEN transaction_type = 'Credit' THEN amount ELSE -amount END)
                     OVER (ORDER BY transaction_date, id), 2) AS "Balance"
        FROM transactions
        WHERE party_id = ?
        ORDER BY transaction_date DESC, id DESC
    """, (party_id,))]


def delete_party(party_id):
    with db() as conn:  # both deletes succeed or neither does
        conn.execute("DELETE FROM transactions WHERE party_id = ?", (party_id,))
        conn.execute("DELETE FROM parties WHERE id = ?", (party_id,))


# ============================================================
# HELPERS
# ============================================================

def inr(value):
    """Indian digit grouping: 1234567.5 -> ₹ 12,34,567.50"""
    value = round(value, 2) or 0.0
    whole, paise = f"{abs(value):.2f}".split(".")
    head, tail = whole[:-3], whole[-3:]
    if head:
        tail = re.sub(r"(?<=\d)(?=(\d\d)+$)", ",", head) + "," + tail
    return f"{'-' if value < 0 else ''}₹\u00a0{tail}.{paise}"


def cards(*items):
    body = "".join(
        f'<div class="card"><span>{escape(label)}</span><strong>{escape(str(value))}</strong></div>'
        for label, value in items
    )
    st.markdown(f'<div class="cards">{body}</div>', unsafe_allow_html=True)


def hero(subtitle):
    st.markdown(
        f'<div class="hero"><h1>Tally Party Management</h1><p>{escape(subtitle)}</p></div>',
        unsafe_allow_html=True,
    )


def table(rows):
    money = st.column_config.NumberColumn(format="₹ %.2f")
    st.dataframe(rows, hide_index=True, **WIDE,
                 column_config={k: money for k in ("Credit", "Debit", "Balance", "Amount")})


def party_rows(parties):
    # S.No. counts 1, 2, 3 in the order parties were added, with no gaps after deletions.
    return [{
        "S.No.": number, "Party": p["name"], "Phone Number": p["phone_number"], "Date": show_date(p["add_date"]),
        "Credit": p["credit"], "Debit": p["debit"], "Balance": round(p["credit"] - p["debit"], 2),
    } for number, p in enumerate(sorted(parties, key=lambda p: p["id"]), start=1)]


def balance_cards(p):
    cards(("Credit", inr(p["credit"])), ("Debit", inr(p["debit"])),
          ("Balance", inr(p["credit"] - p["debit"])))


def pick_party(parties, label="Select Party"):
    by_id = {p["id"]: p for p in parties}
    chosen = st.selectbox(label, list(by_id), format_func=lambda i: by_id[i]["name"], key="party_id")
    return by_id[chosen]


def flash(message):
    """Keep a success message visible after the page reruns."""
    st.session_state.flash = message
    st.rerun()


def validate_party(name, phone):
    if not name:
        return "Party name is required."
    if phone and not PHONE_PATTERN.fullmatch(phone):
        return "Enter a valid phone number (6-15 digits, optional + at the start)."
    return None


def show_date(value):
    """2026-08-13 -> 13/08/2026"""
    return "/".join(reversed(value.split("-")))


MONEY_COLUMNS = {"Credit", "Debit", "Balance", "Amount"}


@st.cache_data(ttl=600, max_entries=20, show_spinner=False)
def make_pdf(title, details, rows, widths, wide=False):
    """A4 black-on-white PDF that prints clearly. The heading row repeats on every page."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    styles = getSampleStyleSheet()
    cell = styles["BodyText"]

    def money(value):  # the built-in PDF font has no rupee sign, so write Rs.
        return inr(value).replace("₹", "Rs.")

    def text(value):
        return Paragraph(escape(str(value or "")), cell)

    headings = list(rows[0])
    data = [headings] + [
        [money(row[h]) if h in MONEY_COLUMNS else text(row[h]) for h in headings] for row in rows
    ]
    grid = Table(data, colWidths=widths, repeatRows=1)
    style = [
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0a1c55")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#9aa9c7")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#eef3fc")]),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]
    style += [("ALIGN", (i, 0), (i, -1), "RIGHT") for i, h in enumerate(headings) if h in MONEY_COLUMNS]
    grid.setStyle(TableStyle(style))

    story = [Paragraph(escape(title), styles["Title"])]
    story += [Paragraph(escape(line.replace("₹", "Rs.")), styles["Normal"]) for line in details]
    story += [Spacer(1, 12), grid]
    buffer = io.BytesIO()
    SimpleDocTemplate(buffer, pagesize=landscape(A4) if wide else A4, title=title,
                      leftMargin=36, rightMargin=36, topMargin=36, bottomMargin=36).build(story)
    return buffer.getvalue()


def two_sides(ledger):
    """Credit entries for the left side and debit entries for the right, oldest first."""
    return [[(show_date(r["Date"]), r["Amount"], r["Description"] or "")
             for r in reversed(ledger) if r["Type"] == kind] for kind in ("Credit", "Debit")]


def net_balance(party):
    """The balance goes on one side only: whichever total is bigger."""
    net = round(party["credit"] - party["debit"], 2)
    return (net if net > 0 else None), (-net if net < 0 else None)


@st.cache_data(ttl=600, max_entries=20, show_spinner=False)
def ledger_pdf(party, ledger):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    styles = getSampleStyleSheet()
    name_style = styles["Title"].clone("party", fontSize=24, leading=30)
    centre = styles["Normal"].clone("centre", alignment=1)
    note = styles["BodyText"].clone("note", fontSize=9, leading=11)

    def money(value):
        return "" if value is None else inr(value).replace("₹", "Rs.")

    def cells(entry):
        if entry is None:
            return ["", "", ""]
        return [entry[0], money(entry[1]), Paragraph(escape(entry[2]), note)]

    credit, debit = two_sides(ledger)
    count = max(len(credit), len(debit))
    headings = ["Date", "Amount", "Notes / Description"]
    data = [["CREDIT", "", "", "", "DEBIT", "", ""], headings + [""] + headings]
    for i in range(count):
        data.append(cells(credit[i] if i < len(credit) else None) + [""]
                    + cells(debit[i] if i < len(debit) else None))
    left, right = net_balance(party)
    data.append(["Total", money(party["credit"]), "", "", "Total", money(party["debit"]), ""])
    data.append(["Balance" if left else "", money(left), "", "",
                 "Balance" if right else "", money(right), ""])

    grid = Table(data, colWidths=[60, 80, 116, 11, 60, 80, 116], repeatRows=2)
    navy, line = colors.HexColor("#0a1c55"), colors.HexColor("#9aa9c7")
    style = [
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("FONTNAME", (0, 0), (-1, 1), "Helvetica-Bold"),
        ("FONTNAME", (0, -2), (-1, -1), "Helvetica-Bold"),
    ]
    for first, last in ((0, 2), (4, 6)):  # draw each side as its own box
        style += [
            ("SPAN", (first, 0), (last, 0)),
            ("ALIGN", (first, 0), (last, 0), "CENTER"),
            ("BACKGROUND", (first, 0), (last, 0), navy),
            ("TEXTCOLOR", (first, 0), (last, 0), colors.white),
            ("BACKGROUND", (first, 1), (last, 1), colors.HexColor("#dce6fa")),
            ("BACKGROUND", (first, -2), (last, -1), colors.HexColor("#eef3fc")),
            ("ALIGN", (first + 1, 1), (first + 1, -1), "RIGHT"),
            ("GRID", (first, 0), (last, -1), 0.5, line),
        ]
    grid.setStyle(TableStyle(style))

    story = [Paragraph(escape(party["name"]), name_style),
             Paragraph(f"Phone: {escape(party['phone_number'] or '-')}  |  Printed on: {date.today():%d/%m/%Y}",
                       centre),
             Spacer(1, 14), grid]
    buffer = io.BytesIO()
    SimpleDocTemplate(buffer, pagesize=A4, title=party["name"],
                      leftMargin=36, rightMargin=36, topMargin=36, bottomMargin=36).build(story)
    return buffer.getvalue()


@st.cache_data(ttl=600, max_entries=20, show_spinner=False)
def ledger_excel(party, ledger):
    """Same layout as the PDF, as an Excel sheet (a CSV file cannot hold bold or centred text)."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    book = Workbook()
    sheet = book.active
    sheet.title = "Ledger"
    thin = Side(style="thin", color="9AA9C7")

    def put(row, column, value, bold=False, align="left", fill=None, color="000000", size=11,
            border=True):
        cell = sheet.cell(row, column, value)
        if isinstance(value, str):
            cell.data_type = "s"  # typed text is never run as a formula
        cell.font = Font(bold=bold, color=color, size=size)
        cell.alignment = Alignment(horizontal=align, vertical="center", wrap_text=True)
        if isinstance(value, float):
            cell.number_format = "#,##0.00"
        if fill:
            cell.fill = PatternFill("solid", fgColor=fill)
        if border:
            cell.border = Border(left=thin, right=thin, top=thin, bottom=thin)

    sheet.merge_cells("A1:G1")
    put(1, 1, party["name"], bold=True, align="center", size=22, border=False)
    sheet.row_dimensions[1].height = 36
    sheet.merge_cells("A2:G2")
    put(2, 1, f"Phone: {party['phone_number'] or '-'}", align="center", border=False)

    credit, debit = two_sides(ledger)
    count = max(len(credit), len(debit))
    total_row = 6 + count
    for column, title, entries, total, balance in zip(
            (1, 5), ("CREDIT", "DEBIT"), (credit, debit),
            (party["credit"], party["debit"]), net_balance(party)):
        sheet.merge_cells(start_row=4, end_row=4, start_column=column, end_column=column + 2)
        for offset in range(3):
            put(4, column + offset, title if offset == 0 else None, bold=True, align="center",
                fill="0A1C55", color="FFFFFF", size=13)
        for offset, heading in enumerate(("Date", "Amount", "Notes / Description")):
            put(5, column + offset, heading, bold=True, fill="DCE6FA")
        for i in range(count):
            entry = entries[i] if i < len(entries) else (None, None, None)
            put(6 + i, column, entry[0])
            put(6 + i, column + 1, None if entry[1] is None else float(entry[1]), align="right")
            put(6 + i, column + 2, entry[2])
        put(total_row, column, "Total", bold=True, fill="EEF3FC")
        put(total_row, column + 1, float(total), bold=True, align="right", fill="EEF3FC")
        put(total_row, column + 2, None, fill="EEF3FC")
        put(total_row + 1, column, "Balance" if balance else None, bold=True, fill="EEF3FC")
        put(total_row + 1, column + 1, None if balance is None else float(balance), bold=True,
            align="right", fill="EEF3FC")
        put(total_row + 1, column + 2, None, fill="EEF3FC")

    for letter, width in zip("ABCDEFG", (13, 16, 30, 3, 13, 16, 30)):
        sheet.column_dimensions[letter].width = width
    sheet.page_setup.orientation = "landscape"  # print both sides on one page width
    sheet.page_setup.fitToWidth = 1
    sheet.page_setup.fitToHeight = 0
    sheet.sheet_properties.pageSetUpPr.fitToPage = True
    buffer = io.BytesIO()
    book.save(buffer)
    return buffer.getvalue()


# ============================================================
# PAGES
# ============================================================

def page_dashboard(parties):
    st.header("Dashboard")
    if parties:
        table(party_rows(parties))
    else:
        st.info("No parties found.")


def page_add(parties):
    st.header("Add Party")
    with st.form("add_party_form"):
        name = st.text_input("Party Name").strip()
        phone = st.text_input("Phone Number (optional)", max_chars=16, placeholder="Enter mobile number").strip()
        add_date = st.date_input("Date", value=date.today(), format="DD/MM/YYYY")
        submitted = st.form_submit_button("Add Party", **WIDE)

    if submitted:
        if error := validate_party(name, phone):
            st.error(error)
            return
        try:
            execute("INSERT INTO parties (name, phone_number, add_date) VALUES (?, ?, ?)",
                    (name, phone, add_date.isoformat()))
        except sqlite3.IntegrityError:
            st.error("Party already exists.")
        else:
            flash("Party successfully added.")


def page_view(parties):
    st.header("All Parties")
    if parties:
        rows = party_rows(parties)
        table(rows)
        st.download_button("📄 Download All Parties PDF",
                           data=make_pdf("All Parties", [f"Printed on: {date.today():%d/%m/%Y}"], rows,
                                         [35, 190, 90, 70, 125, 125, 125], wide=True),
                           file_name="all_parties.pdf", mime="application/pdf")
    else:
        st.info("No parties found.")


def page_search(parties):
    st.header("Search Party")
    labels = {p["name"] + (f"  •  {p['phone_number']}" if p["phone_number"] else ""): p
              for p in parties}
    # Matching parties are suggested while you type a name or number.
    choice = st.selectbox("Search by Party Name or Phone Number", list(labels), index=None,
                          placeholder="Start typing a name or mobile number")
    if choice is None:
        return
    p = labels[choice]
    st.subheader(f"👤 {p['name']}")
    st.write(f"📱 {p['phone_number'] or '-'}  |  Added: {show_date(p['add_date'])}")
    balance_cards(p)


def page_update(parties):
    st.header("Update Party")
    p = pick_party(parties)
    try:
        current_date = date.fromisoformat(p["add_date"])
    except ValueError:
        current_date = date.today()

    with st.form(f"update_form_{p['id']}"):
        name = st.text_input("Party Name", value=p["name"]).strip()
        phone = st.text_input("Phone Number (optional)", value=p["phone_number"], max_chars=16).strip()
        new_date = st.date_input("Date", value=current_date, format="DD/MM/YYYY")
        submitted = st.form_submit_button("Update Party", **WIDE)

    if submitted:
        if error := validate_party(name, phone):
            st.error(error)
            return
        try:
            execute("UPDATE parties SET name = ?, phone_number = ?, add_date = ? WHERE id = ?",
                    (name, phone, new_date.isoformat(), p["id"]))
        except sqlite3.IntegrityError:
            st.error("Another party already has this name.")
        else:
            flash("Party successfully updated.")


def page_delete(parties):
    st.header("Delete Party")
    p = pick_party(parties, "Select Party to Delete")
    st.warning(f"You are about to delete {p['name']} and all its transactions.")
    confirmed = st.checkbox("I understand this cannot be undone.", key=f"confirm_{p['id']}")
    if st.button("Delete Party", type="primary"):
        if not confirmed:
            st.error("Please confirm deletion first.")
            return
        delete_party(p["id"])
        del st.session_state["party_id"]
        flash("Party successfully deleted.")


def page_transaction(parties):
    st.header("Credit / Debit Entry")
    p = pick_party(parties)
    st.write(f"📱 Phone: {p['phone_number'] or '-'}")
    balance_cards(p)

    with st.form("transaction_form", clear_on_submit=True):
        kind = st.selectbox("Transaction Type", ["Credit", "Debit"])
        amount = st.number_input("Amount", min_value=0.01, value=None, step=1.0, format="%.2f")
        txn_date = st.date_input("Transaction Date", value=date.today(), format="DD/MM/YYYY")
        description = st.text_input("Description").strip()
        submitted = st.form_submit_button("Save Transaction", **WIDE)

    if submitted:
        if amount is None:
            st.error("Enter an amount.")
            return
        execute("""INSERT INTO transactions
                   (party_id, transaction_type, amount, transaction_date, description)
                   VALUES (?, ?, ?, ?, ?)""",
                (p["id"], kind, round(amount, 2), txn_date.isoformat(), description))
        flash(f"{kind} of {inr(amount)} added for {p['name']}.")


def page_ledger(parties):
    st.header("Party Ledger")
    p = pick_party(parties)
    st.write(f"📱 Phone: {p['phone_number'] or '-'}")
    balance_cards(p)

    ledger = get_ledger(p["id"])
    if not ledger:
        st.info("No credit/debit transactions found.")
        return

    # Keep the transaction ID internally for safe editing/deletion, but don't show it in the ledger.
    display_rows = [{k: v for k, v in row.items() if k != "ID"} for row in ledger]
    table([{**row, "Date": show_date(row["Date"])} for row in display_rows])

    st.divider()
    st.subheader("✏️ Edit or Delete a Ledger Entry")
    transaction_labels = {
        row["ID"]: f"{show_date(row['Date'])}  |  {row['Type']}  |  {inr(row['Amount'])}  |  {row['Description'] or 'No description'}"
        for row in ledger
    }
    selected_id = st.selectbox(
        "Choose the transaction to manage",
        options=list(transaction_labels),
        format_func=lambda transaction_id: transaction_labels[transaction_id],
        key=f"ledger_manage_{p['id']}"
    )
    selected = next(row for row in ledger if row["ID"] == selected_id)

    left, right = st.columns(2)
    with left:
        st.markdown("#### Edit transaction")
        try:
            selected_date = date.fromisoformat(selected["Date"])
        except (TypeError, ValueError):
            selected_date = date.today()
        with st.form(f"edit_transaction_{p['id']}_{selected_id}"):
            edited_type = st.selectbox(
                "Transaction Type", ["Credit", "Debit"],
                index=0 if selected["Type"] == "Credit" else 1,
                key=f"edit_type_{p['id']}_{selected_id}"
            )
            edited_amount = st.number_input(
                "Amount", min_value=0.01, value=max(0.01, float(selected["Amount"])),
                step=1.0, format="%.2f", key=f"edit_amount_{p['id']}_{selected_id}"
            )
            edited_date = st.date_input(
                "Transaction Date", value=selected_date, format="DD/MM/YYYY",
                key=f"edit_date_{p['id']}_{selected_id}"
            )
            edited_description = st.text_input(
                "Description", value=selected["Description"],
                key=f"edit_description_{p['id']}_{selected_id}"
            )
            save_edit = st.form_submit_button("💾 Save Changes", type="primary", **WIDE)

        if save_edit:
            if edited_amount <= 0:
                st.error("Amount must be greater than zero.")
            else:
                execute(
                    "UPDATE transactions SET transaction_type = ?, amount = ?, transaction_date = ?, description = ? WHERE id = ? AND party_id = ?",
                    (edited_type, round(edited_amount, 2), edited_date.isoformat(),
                     edited_description.strip(), selected_id, p["id"])
                )
                flash("Ledger transaction updated successfully.")

    with right:
        st.markdown("#### Delete transaction")
        st.warning("Deleting this entry will recalculate the party balance and running ledger balance.")
        confirm_delete = st.checkbox(
            "I confirm that I want to permanently delete this entry.",
            key=f"confirm_tx_delete_{p['id']}_{selected_id}"
        )
        if st.button("🗑️ Delete Selected Entry", type="primary", disabled=not confirm_delete,
                     key=f"delete_tx_{p['id']}_{selected_id}", **WIDE):
            execute("DELETE FROM transactions WHERE id = ? AND party_id = ?", (selected_id, p["id"]))
            st.session_state.pop(f"ledger_manage_{p['id']}", None)
            flash("Ledger transaction deleted successfully.")

    st.divider()
    safe_name = re.sub(r"[^\w\- ]", "_", p["name"])
    # Export functions expect ledger rows without the internal database ID.
    export_ledger = [{k: v for k, v in row.items() if k != "ID"} for row in ledger]
    st.download_button("📄 Download PDF (print / share)", data=ledger_pdf(p, export_ledger),
                       file_name=f"{safe_name}_ledger.pdf", mime="application/pdf", type="primary")
    st.download_button("📊 Download Excel", data=ledger_excel(p, export_ledger),
                       file_name=f"{safe_name}_ledger.xlsx",
                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


def page_account(parties):
    st.header("Account Settings")
    username = st.session_state.username

    st.subheader("Change Username")
    with st.form("username_form", clear_on_submit=True):
        new_name = st.text_input("New Username").strip()
        current = st.text_input("Current Password", type="password", key="username_pw")
        rename = st.form_submit_button("Change Username", **WIDE)

    if rename:
        if not check_login(username, current):
            st.error("Current password is incorrect.")
        elif len(new_name) < 3:
            st.error("Username must be at least 3 characters.")
        elif new_name == username:
            st.error("That is already your username.")
        else:
            try:
                execute("UPDATE users SET username = ? WHERE username = ?", (new_name, username))
            except sqlite3.IntegrityError:
                st.error("That username is already taken.")
            else:
                st.session_state.username = new_name
                flash("Username changed. Use it the next time you log in.")

    st.subheader("Change Password")
    with st.form("password_form", clear_on_submit=True):
        current = st.text_input("Current Password", type="password", key="password_pw")
        new = st.text_input("New Password (at least 8 characters)", type="password")
        repeat = st.text_input("Repeat New Password", type="password")
        submitted = st.form_submit_button("Change Password", **WIDE)

    if submitted:
        if not check_login(username, current):
            st.error("Current password is incorrect.")
        elif len(new) < 8:
            st.error("New password must be at least 8 characters.")
        elif new != repeat:
            st.error("New passwords do not match.")
        else:
            execute("UPDATE users SET password_hash = ? WHERE username = ?",
                    (hash_password(new), username))
            flash("Password changed.")


# name -> (page function, needs at least one party)
PAGES = {
    "Dashboard": (page_dashboard, False),
    "Add Party": (page_add, False),
    "View Parties": (page_view, False),
    "Search Party": (page_search, False),
    "Update Party": (page_update, True),
    "Delete Party": (page_delete, True),
    "Credit / Debit": (page_transaction, True),
    "Party Ledger": (page_ledger, True),
    "Account Settings": (page_account, False),
}

PAGE_ICONS = {"Dashboard": "📊", "Add Party": "➕", "View Parties": "📋", "Search Party": "🔎", "Update Party": "✏️",
              "Delete Party": "🗑️", "Credit / Debit": "💳", "Party Ledger": "📖", "Account Settings": "⚙️"}


# ============================================================
# APP
# ============================================================

def login_screen():
    _, middle, _ = st.columns([1, 1.6, 1])
    with middle:
        theme_switch()
        hero("Sign in to your ledger")
        st.caption("Version 5")
        with st.form("login_form"):
            username = st.text_input("Username").strip()
            password = st.text_input("Password", type="password")
            submitted = st.form_submit_button("Login", **WIDE)
        if submitted:
            if not username or not password:
                st.error("Enter username and password.")
            elif check_login(username, password):
                st.session_state.username = username
                st.rerun()
            else:
                st.error("Invalid username or password.")


def main():
    # re-saving the value keeps the choice when moving from login to the app
    st.session_state.day_mode = st.session_state.get("day_mode", False)
    day_css = DAY_CSS if st.session_state.day_mode else ""
    st.markdown(THEME_CSS + day_css, unsafe_allow_html=True)
    init_database()

    if not st.session_state.get("username"):
        login_screen()
        return

    with st.sidebar:
        st.title("💰 Tally Party Management")
        theme_switch()
        st.write("Logged in as:", st.session_state.username)
        choice = st.radio("Navigation", list(PAGES), key="nav", label_visibility="collapsed",
                          format_func=lambda name: f"{PAGE_ICONS[name]}  {name}")
        st.divider()
        if st.button("🚪 Logout", **WIDE):
            day = st.session_state.day_mode
            st.session_state.clear()
            st.session_state.day_mode = day  # keep the chosen theme after logout
            st.rerun()

    hero("Party Management • Phone Directory • Credit • Debit • Ledger")

    parties = get_parties()
    credit = sum(p["credit"] for p in parties)
    debit = sum(p["debit"] for p in parties)
    cards(("👥 Total Parties", len(parties)), ("📈 Total Credit", inr(credit)),
          ("📉 Total Debit", inr(debit)), ("💰 Net Balance", inr(credit - debit)))

    if message := st.session_state.pop("flash", None):
        st.success(message)

    page, needs_party = PAGES[choice]
    if needs_party and not parties:
        st.info("Add a party first.")
    else:
        page(parties)


main()
print("2. Page drawn successfully", flush=True)
