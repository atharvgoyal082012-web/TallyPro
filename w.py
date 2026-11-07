
import streamlit as st
import sqlite3
import hashlib
from datetime import date

# ============================================================
# CONFIGURATION
# ============================================================

st.set_page_config(
    page_title="Tally Party Management",
    page_icon="💰",
    layout="wide"
)

DB_NAME = "tally.db"

DEFAULT_USERNAME = "Anoorup"
DEFAULT_PASSWORD = "Anoorup@83"


# ============================================================
# DATABASE
# ============================================================

def get_connection():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn


def init_database():
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS parties (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL,
            amount REAL NOT NULL DEFAULT 0,
            amount_words TEXT,
            add_date TEXT NOT NULL
    )
    """)

    # Automatically add phone_number to an existing database
    columns = [
        row["name"]
        for row in cursor.execute(
            "PRAGMA table_info(parties)"
        ).fetchall()
    ]

    if "phone_number" not in columns:
        cursor.execute("""
            ALTER TABLE parties
            ADD COLUMN phone_number TEXT DEFAULT ''
        """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            party_id INTEGER NOT NULL,
            transaction_type TEXT NOT NULL,
            amount REAL NOT NULL,
            transaction_date TEXT NOT NULL,
            description TEXT,
            FOREIGN KEY (party_id) REFERENCES parties(id)
        )
    """)

    password_hash = hashlib.sha256(
        DEFAULT_PASSWORD.encode()
    ).hexdigest()

    cursor.execute("""
        INSERT OR IGNORE INTO users
        (username, password_hash)
        VALUES (?, ?)
    """, (DEFAULT_USERNAME, password_hash))

    conn.commit()
    conn.close()


# ============================================================
# PASSWORD
# ============================================================

def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()


def check_login(username, password):
    conn = get_connection()

    user = conn.execute("""
        SELECT id FROM users
        WHERE username = ? AND password_hash = ?
    """, (
        username,
        hash_password(password)
    )).fetchone()

    conn.close()
    return user is not None


# ============================================================
# PARTY FUNCTIONS
# ============================================================

def add_party(name, phone_number, add_date):
    conn = get_connection()

    try:
        conn.execute("""
            INSERT INTO parties
            (name, phone_number, add_date)
            VALUES (?, ?, ?)
        """, (
            name,
            phone_number,
            add_date
        ))

        conn.commit()
        return True, "Party successfully added."

    except sqlite3.IntegrityError:
        return False, "Party already exists."

    finally:
        conn.close()


def get_parties():
    conn = get_connection()

    parties = conn.execute("""
        SELECT * FROM parties
        ORDER BY name
    """).fetchall()

    conn.close()
    return parties


def get_party_by_name(name):
    conn = get_connection()

    party = conn.execute("""
        SELECT * FROM parties
        WHERE name = ?
    """, (name,)).fetchone()

    conn.close()
    return party


def search_parties(search_text):
    conn = get_connection()

    parties = conn.execute("""
        SELECT * FROM parties
        WHERE name LIKE ?
           OR phone_number LIKE ?
        ORDER BY name
    """, (
        f"%{search_text}%",
        f"%{search_text}%"
    )).fetchall()

    conn.close()
    return parties


def update_party(party_id, name, phone_number, add_date):
    conn = get_connection()

    try:
        conn.execute("""
            UPDATE parties
            SET name = ?,
                phone_number = ?,
                add_date = ?
            WHERE id = ?
        """, (
            name,
            phone_number,
            add_date,
            party_id
        ))

        conn.commit()
        return True, "Party successfully updated."

    except sqlite3.IntegrityError:
        return False, "Another party already has this name."

    finally:
        conn.close()


def delete_party(party_id):
    conn = get_connection()

    conn.execute("""
        DELETE FROM transactions
        WHERE party_id = ?
    """, (party_id,))

    conn.execute("""
        DELETE FROM parties
        WHERE id = ?
    """, (party_id,))

    conn.commit()
    conn.close()


# ============================================================
# TRANSACTIONS
# ============================================================

def add_transaction(
    party_id,
    transaction_type,
    amount,
    transaction_date,
    description
):
    conn = get_connection()

    conn.execute("""
        INSERT INTO transactions
        (
            party_id,
            transaction_type,
            amount,
            transaction_date,
            description
        )
        VALUES (?, ?, ?, ?, ?)
    """, (
        party_id,
        transaction_type,
        amount,
        transaction_date,
        description
    ))

    conn.commit()
    conn.close()


def get_transactions(party_id):
    conn = get_connection()

    transactions = conn.execute("""
        SELECT * FROM transactions
        WHERE party_id = ?
        ORDER BY transaction_date DESC, id DESC
    """, (party_id,)).fetchall()

    conn.close()
    return transactions


def get_party_balance(party_id):
    conn = get_connection()

    result = conn.execute("""
        SELECT
            COALESCE(SUM(
                CASE WHEN transaction_type = 'Credit'
                THEN amount ELSE 0 END
            ), 0) AS total_credit,

            COALESCE(SUM(
                CASE WHEN transaction_type = 'Debit'
                THEN amount ELSE 0 END
            ), 0) AS total_debit

        FROM transactions
        WHERE party_id = ?
    """, (party_id,)).fetchone()

    conn.close()

    credit = result["total_credit"]
    debit = result["total_debit"]

    return credit, debit, credit - debit


def get_total_balance():
    conn = get_connection()

    result = conn.execute("""
        SELECT
            COALESCE(SUM(
                CASE WHEN transaction_type = 'Credit'
                THEN amount ELSE 0 END
            ), 0) AS total_credit,

            COALESCE(SUM(
                CASE WHEN transaction_type = 'Debit'
                THEN amount ELSE 0 END
            ), 0) AS total_debit

        FROM transactions
    """).fetchone()

    conn.close()

    credit = result["total_credit"]
    debit = result["total_debit"]

    return credit, debit, credit - debit


# ============================================================
# INITIALIZE
# ============================================================

init_database()


# ============================================================
# SESSION STATE
# ============================================================

if "logged_in" not in st.session_state:
    st.session_state.logged_in = False

if "username" not in st.session_state:
    st.session_state.username = ""


# ============================================================
# LOGIN
# ============================================================

if not st.session_state.logged_in:

    st.title("💰 Tally Party Management System")
    st.subheader("🔐 Login")

    with st.form("login_form"):

        username = st.text_input("Username")
        password = st.text_input("Password", type="password")

        login_button = st.form_submit_button(
            "Login",
            use_container_width=True
        )

        if login_button:

            if not username or not password:
                st.error("Enter username and password.")

            elif check_login(username, password):

                st.session_state.logged_in = True
                st.session_state.username = username

                st.success("Login successful!")
                st.rerun()

            else:
                st.error("Invalid username or password.")

    st.info(
        "Default Username: Anoorup | "
        "Default Password: Anoorup@83"
    )

    st.stop()


# ============================================================
# SIDEBAR
# ============================================================

st.sidebar.title("💰 Tally System")

st.sidebar.write(
    f"Logged in as: **{st.session_state.username}**"
)

if st.sidebar.button("Logout", use_container_width=True):

    st.session_state.logged_in = False
    st.session_state.username = ""

    st.rerun()


# ============================================================
# HEADER
# ============================================================

st.title("💰 Tally Party Management System")

st.caption(
    "Party Management • Phone Directory • Credit • Debit • Ledger"
)


# ============================================================
# DASHBOARD SUMMARY
# ============================================================

total_parties = len(get_parties())

total_credit, total_debit, net_balance = get_total_balance()

col1, col2, col3, col4 = st.columns(4)

col1.metric("👥 Total Parties", total_parties)
col2.metric("📈 Total Credit", f"₹ {total_credit:,.2f}")
col3.metric("📉 Total Debit", f"₹ {total_debit:,.2f}")
col4.metric("💰 Net Balance", f"₹ {net_balance:,.2f}")

st.divider()


# ============================================================
# NAVIGATION
# ============================================================

menu = st.radio(
    "Select Operation",
    [
        "Dashboard",
        "Add Party",
        "View Parties",
        "Search Party",
        "Update Party",
        "Delete Party",
        "Credit / Debit",
        "Party Ledger"
    ],
    horizontal=True
)


# ============================================================
# DASHBOARD
# ============================================================

if menu == "Dashboard":

    st.header("📊 Dashboard")

    parties = get_parties()

    if not parties:
        st.info("No parties found.")

    else:

        rows = []

        for party in parties:

            credit, debit, balance = get_party_balance(
                party["id"]
            )

            rows.append({
                "Party": party["name"],
                "Phone Number": party["phone_number"],
                "Credit": credit,
                "Debit": debit,
                "Balance": balance,
                "Date": party["add_date"]
            })

        st.dataframe(
            rows,
            use_container_width=True,
            hide_index=True
        )


# ============================================================
# ADD PARTY
# ============================================================

elif menu == "Add Party":

    st.header("➕ Add Party")

    with st.form("add_party_form"):

        name = st.text_input("Party Name")

        phone_number = st.text_input(
            "Phone Number",
            max_chars=15,
            placeholder="Enter mobile number"
        )

        add_date = st.date_input(
            "Date",
            value=date.today()
        )

        submit = st.form_submit_button(
            "Add Party",
            use_container_width=True
        )

        if submit:

            name = name.strip()
            phone_number = phone_number.strip()

            if not name:
                st.error("Party name is required.")

            elif not phone_number:
                st.error("Phone number is required.")

            elif not phone_number.replace("+", "").isdigit():
                st.error("Enter a valid phone number.")

            else:

                success, message = add_party(
                    name,
                    phone_number,
                    str(add_date)
                )

                if success:
                    st.success(message)
                    st.rerun()

                else:
                    st.error(message)


# ============================================================
# VIEW PARTIES
# ============================================================

elif menu == "View Parties":

    st.header("📋 All Parties")

    parties = get_parties()

    if not parties:
        st.info("No parties found.")

    else:

        data = []

        for party in parties:

            credit, debit, balance = get_party_balance(
                party["id"]
            )

            data.append({
                "ID": party["id"],
                "Name": party["name"],
                "Phone Number": party["phone_number"],
                "Date": party["add_date"],
                "Credit": credit,
                "Debit": debit,
                "Balance": balance
            })

        st.dataframe(
            data,
            use_container_width=True,
            hide_index=True
        )


# ============================================================
# SEARCH PARTY
# ============================================================

elif menu == "Search Party":

    st.header("🔎 Search Party")

    search_text = st.text_input(
        "Search by Party Name or Phone Number",
        placeholder="Enter name or mobile number"
    )

    if search_text.strip():

        results = search_parties(search_text.strip())

        if results:

            st.success(f"{len(results)} party found.")

            for party in results:

                with st.expander(
                    f"👤 {party['name']} | 📱 {party['phone_number']}"
                ):

                    credit, debit, balance = get_party_balance(
                        party["id"]
                    )

                    col1, col2, col3 = st.columns(3)

                    col1.metric("Credit", f"₹ {credit:,.2f}")
                    col2.metric("Debit", f"₹ {debit:,.2f}")
                    col3.metric("Balance", f"₹ {balance:,.2f}")

                    st.write(
                        f"**Phone:** {party['phone_number']}"
                    )

                    st.write(
                        f"**Added Date:** {party['add_date']}"
                    )

        else:
            st.error("No matching party found.")


# ============================================================
# UPDATE PARTY
# ============================================================

elif menu == "Update Party":

    st.header("✏️ Update Party")

    parties = get_parties()

    if not parties:
        st.info("No parties available.")

    else:

        party_names = [party["name"] for party in parties]

        selected_name = st.selectbox(
            "Select Party",
            party_names
        )

        party = get_party_by_name(selected_name)

        with st.form("update_party_form"):

            new_name = st.text_input(
                "Party Name",
                value=party["name"]
            )

            new_phone = st.text_input(
                "Phone Number",
                value=party["phone_number"] or "",
                max_chars=15
            )

            try:
                default_date = date.fromisoformat(
                    party["add_date"]
                )
            except ValueError:
                default_date = date.today()

            new_date = st.date_input(
                "Date",
                value=default_date
            )

            update_button = st.form_submit_button(
                "Update Party",
                use_container_width=True
            )

            if update_button:

                new_name = new_name.strip()
                new_phone = new_phone.strip()

                if not new_name:
                    st.error("Party name is required.")

                elif not new_phone:
                    st.error("Phone number is required.")

                elif not new_phone.replace("+", "").isdigit():
                    st.error("Enter a valid phone number.")

                else:

                    success, message = update_party(
                        party["id"],
                        new_name,
                        new_phone,
                        str(new_date)
                    )

                    if success:
                        st.success(message)
                        st.rerun()

                    else:
                        st.error(message)


# ============================================================
# DELETE PARTY
# ============================================================

elif menu == "Delete Party":

    st.header("🗑️ Delete Party")

    parties = get_parties()

    if not parties:
        st.info("No parties available.")

    else:

        party_names = [party["name"] for party in parties]

        selected_name = st.selectbox(
            "Select Party to Delete",
            party_names
        )

        party = get_party_by_name(selected_name)

        st.warning(
            f"You are about to delete {party['name']} "
            f"({party['phone_number']}) and all its transactions."
        )

        confirm = st.checkbox(
            "I understand this cannot be undone."
        )

        if st.button("Delete Party", type="primary"):

            if not confirm:
                st.error("Please confirm deletion first.")

            else:

                delete_party(party["id"])

                st.success("Party successfully deleted.")
                st.rerun()


# ============================================================
# CREDIT / DEBIT
# ============================================================

elif menu == "Credit / Debit":

    st.header("💳 Credit / Debit Entry")

    parties = get_parties()

    if not parties:
        st.info("Add a party first.")

    else:

        party_names = [party["name"] for party in parties]

        selected_name = st.selectbox(
            "Select Party",
            party_names
        )

        party = get_party_by_name(selected_name)

        st.write(f"📱 Phone: {party['phone_number']}")

        credit, debit, balance = get_party_balance(
            party["id"]
        )

        col1, col2, col3 = st.columns(3)

        col1.metric("Credit", f"₹ {credit:,.2f}")
        col2.metric("Debit", f"₹ {debit:,.2f}")
        col3.metric("Balance", f"₹ {balance:,.2f}")

        st.divider()

        with st.form("transaction_form"):

            transaction_type = st.selectbox(
                "Transaction Type",
                ["Credit", "Debit"]
            )

            transaction_amount = st.number_input(
                "Amount",
                min_value=0.01,
                step=1.0
            )

            transaction_date = st.date_input(
                "Transaction Date",
                value=date.today()
            )

            description = st.text_input("Description")

            save_transaction = st.form_submit_button(
                "Save Transaction",
                use_container_width=True
            )

            if save_transaction:

                if transaction_amount <= 0:
                    st.error("Amount must be greater than zero.")

                else:

                    add_transaction(
                        party["id"],
                        transaction_type,
                        transaction_amount,
                        str(transaction_date),
                        description
                    )

                    st.success(
                        f"{transaction_type} successfully added."
                    )

                    st.rerun()


# ============================================================
# PARTY LEDGER
# ============================================================

elif menu == "Party Ledger":

    st.header("📖 Party Ledger")

    parties = get_parties()

    if not parties:
        st.info("No parties available.")

    else:

        party_names = [party["name"] for party in parties]

        selected_name = st.selectbox(
            "Select Party",
            party_names
        )

        party = get_party_by_name(selected_name)

        st.write(f"👤 **Party:** {party['name']}")
        st.write(f"📱 **Phone:** {party['phone_number']}")

        credit, debit, balance = get_party_balance(
            party["id"]
        )

        col1, col2, col3 = st.columns(3)

        col1.metric("Total Credit", f"₹ {credit:,.2f}")
        col2.metric("Total Debit", f"₹ {debit:,.2f}")
        col3.metric("Net Balance", f"₹ {balance:,.2f}")

        st.divider()

        transactions = get_transactions(party["id"])

        if not transactions:

            st.info("No credit/debit transactions found.")

        else:

            ledger = []
            running_balance = 0

            chronological = list(reversed(transactions))

            for transaction in chronological:

                if transaction["transaction_type"] == "Credit":
                    running_balance += transaction["amount"]
                else:
                    running_balance -= transaction["amount"]

                ledger.append({
                    "Date": transaction["transaction_date"],
                    "Type": transaction["transaction_type"],
                    "Amount": transaction["amount"],
                    "Description": transaction["description"],
                    "Balance": running_balance
                })

            ledger.reverse()

            st.dataframe(
                ledger,
                use_container_width=True,
                hide_index=True
            )

            st.download_button(
                "📥 Download Ledger CSV",
                data=__import__("pandas").DataFrame(ledger).to_csv(
                    index=False
                ),
                file_name=f"{party['name']}_ledger.csv",
                mime="text/csv"
            )
