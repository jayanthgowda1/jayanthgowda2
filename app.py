from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
import sqlite3
from datetime import datetime
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "inventory.db"

app = Flask(__name__)
app.secret_key = "change-this-secret-key-for-production"


def db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = db_connection()
    cur = conn.cursor()
    cur.executescript((BASE_DIR / "database.sql").read_text())

    admin = cur.execute("SELECT id FROM users WHERE username=?", ("admin",)).fetchone()
    if not admin:
        cur.execute(
            "INSERT INTO users(username, password_hash, role) VALUES(?,?,?)",
            ("admin", generate_password_hash("admin123"), "Admin"),
        )

    categories = ["Electronics", "Grocery", "Stationery", "Hardware"]
    for name in categories:
        cur.execute("INSERT OR IGNORE INTO categories(name) VALUES(?)", (name,))

    suppliers = [
        ("Global Traders", "9876543210", "global@example.com", "Bengaluru"),
        ("Fresh Mart Supply", "9123456780", "fresh@example.com", "Mysuru"),
        ("OfficePro", "9988776655", "office@example.com", "Mandya"),
    ]
    for supplier in suppliers:
        cur.execute("INSERT OR IGNORE INTO suppliers(name, phone, email, address) VALUES(?,?,?,?)", supplier)

    products = [
        ("USB Keyboard", "KB-1001", 1, 1, 25, 10, 500, 799),
        ("A4 Notebook", "NB-2001", 3, 3, 120, 30, 35, 55),
        ("LED Bulb 9W", "LB-3001", 4, 1, 8, 15, 80, 130),
        ("Rice Bag 10kg", "RB-4001", 2, 2, 40, 12, 480, 620),
    ]
    for p in products:
        cur.execute("""
            INSERT OR IGNORE INTO products
            (name, sku, category_id, supplier_id, quantity, reorder_level, cost_price, selling_price)
            VALUES(?,?,?,?,?,?,?,?)
        """, p)

    conn.commit()
    conn.close()


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            flash("Please login first", "warning")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        conn = db_connection()
        user = conn.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
        conn.close()
        if user and check_password_hash(user["password_hash"], password):
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            session["role"] = user["role"]
            flash("Welcome back!", "success")
            return redirect(url_for("dashboard"))
        flash("Invalid username or password", "danger")
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("Logged out successfully", "success")
    return redirect(url_for("login"))


@app.route("/")
@login_required
def dashboard():
    conn = db_connection()
    stats = {
        "products": conn.execute("SELECT COUNT(*) FROM products").fetchone()[0],
        "categories": conn.execute("SELECT COUNT(*) FROM categories").fetchone()[0],
        "suppliers": conn.execute("SELECT COUNT(*) FROM suppliers").fetchone()[0],
        "stock_value": conn.execute("SELECT COALESCE(SUM(quantity * cost_price),0) FROM products").fetchone()[0],
        "low_stock": conn.execute("SELECT COUNT(*) FROM products WHERE quantity <= reorder_level").fetchone()[0],
    }
    low_stock = conn.execute("""
        SELECT p.*, c.name AS category, s.name AS supplier
        FROM products p
        LEFT JOIN categories c ON p.category_id=c.id
        LEFT JOIN suppliers s ON p.supplier_id=s.id
        WHERE p.quantity <= p.reorder_level
        ORDER BY p.quantity ASC
        LIMIT 8
    """).fetchall()
    recent = conn.execute("""
        SELECT t.*, p.name AS product
        FROM transactions t
        JOIN products p ON t.product_id=p.id
        ORDER BY t.id DESC LIMIT 8
    """).fetchall()
    conn.close()
    return render_template("dashboard.html", stats=stats, low_stock=low_stock, recent=recent)


@app.route("/api/chart-data")
@login_required
def chart_data():
    conn = db_connection()
    categories = conn.execute("""
        SELECT c.name, COALESCE(SUM(p.quantity),0) AS qty
        FROM categories c
        LEFT JOIN products p ON p.category_id=c.id
        GROUP BY c.id, c.name
    """).fetchall()
    movement = conn.execute("""
        SELECT type, COUNT(*) as count
        FROM transactions
        GROUP BY type
    """).fetchall()
    conn.close()
    return jsonify({
        "categories": {"labels": [r["name"] for r in categories], "values": [r["qty"] for r in categories]},
        "movement": {"labels": [r["type"] for r in movement], "values": [r["count"] for r in movement]},
    })


@app.route("/products", methods=["GET", "POST"])
@login_required
def products():
    conn = db_connection()
    if request.method == "POST":
        data = request.form
        try:
            conn.execute("""
                INSERT INTO products(name, sku, category_id, supplier_id, quantity, reorder_level, cost_price, selling_price)
                VALUES(?,?,?,?,?,?,?,?)
            """, (
                data["name"].strip(), data["sku"].strip(), data["category_id"], data["supplier_id"],
                int(data["quantity"]), int(data["reorder_level"]), float(data["cost_price"]), float(data["selling_price"])
            ))
            conn.commit()
            flash("Product added successfully", "success")
        except sqlite3.IntegrityError:
            flash("SKU already exists. Use a unique SKU.", "danger")
        return redirect(url_for("products"))

    q = request.args.get("q", "").strip()
    if q:
        rows = conn.execute("""
            SELECT p.*, c.name AS category, s.name AS supplier
            FROM products p
            LEFT JOIN categories c ON p.category_id=c.id
            LEFT JOIN suppliers s ON p.supplier_id=s.id
            WHERE p.name LIKE ? OR p.sku LIKE ? OR c.name LIKE ? OR s.name LIKE ?
            ORDER BY p.id DESC
        """, tuple([f"%{q}%"] * 4)).fetchall()
    else:
        rows = conn.execute("""
            SELECT p.*, c.name AS category, s.name AS supplier
            FROM products p
            LEFT JOIN categories c ON p.category_id=c.id
            LEFT JOIN suppliers s ON p.supplier_id=s.id
            ORDER BY p.id DESC
        """).fetchall()
    categories = conn.execute("SELECT * FROM categories ORDER BY name").fetchall()
    suppliers = conn.execute("SELECT * FROM suppliers ORDER BY name").fetchall()
    conn.close()
    return render_template("products.html", products=rows, categories=categories, suppliers=suppliers, q=q)


@app.route("/products/<int:product_id>/delete", methods=["POST"])
@login_required
def delete_product(product_id):
    conn = db_connection()
    conn.execute("DELETE FROM products WHERE id=?", (product_id,))
    conn.commit()
    conn.close()
    flash("Product deleted", "success")
    return redirect(url_for("products"))


@app.route("/categories", methods=["GET", "POST"])
@login_required
def categories():
    conn = db_connection()
    if request.method == "POST":
        try:
            conn.execute("INSERT INTO categories(name) VALUES(?)", (request.form["name"].strip(),))
            conn.commit()
            flash("Category added", "success")
        except sqlite3.IntegrityError:
            flash("Category already exists", "warning")
        return redirect(url_for("categories"))
    rows = conn.execute("SELECT * FROM categories ORDER BY id DESC").fetchall()
    conn.close()
    return render_template("categories.html", categories=rows)


@app.route("/suppliers", methods=["GET", "POST"])
@login_required
def suppliers():
    conn = db_connection()
    if request.method == "POST":
        conn.execute("""
            INSERT INTO suppliers(name, phone, email, address)
            VALUES(?,?,?,?)
        """, (request.form["name"].strip(), request.form["phone"], request.form["email"], request.form["address"]))
        conn.commit()
        flash("Supplier added", "success")
        return redirect(url_for("suppliers"))
    rows = conn.execute("SELECT * FROM suppliers ORDER BY id DESC").fetchall()
    conn.close()
    return render_template("suppliers.html", suppliers=rows)


@app.route("/transactions", methods=["GET", "POST"])
@login_required
def transactions():
    conn = db_connection()
    if request.method == "POST":
        product_id = int(request.form["product_id"])
        tx_type = request.form["type"]
        qty = int(request.form["quantity"])
        note = request.form.get("note", "")

        product = conn.execute("SELECT * FROM products WHERE id=?", (product_id,)).fetchone()
        if not product:
            flash("Product not found", "danger")
        elif tx_type == "OUT" and product["quantity"] < qty:
            flash("Not enough stock available", "danger")
        else:
            new_qty = product["quantity"] + qty if tx_type == "IN" else product["quantity"] - qty
            conn.execute("UPDATE products SET quantity=? WHERE id=?", (new_qty, product_id))
            conn.execute("""
                INSERT INTO transactions(product_id, type, quantity, note, created_at)
                VALUES(?,?,?,?,?)
            """, (product_id, tx_type, qty, note, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
            conn.commit()
            flash("Stock transaction saved", "success")
        return redirect(url_for("transactions"))

    products_list = conn.execute("SELECT * FROM products ORDER BY name").fetchall()
    rows = conn.execute("""
        SELECT t.*, p.name AS product, p.sku
        FROM transactions t
        JOIN products p ON t.product_id=p.id
        ORDER BY t.id DESC
    """).fetchall()
    conn.close()
    return render_template("transactions.html", transactions=rows, products=products_list)


if __name__ == "__main__":
    init_db()
    app.run(debug=True)
