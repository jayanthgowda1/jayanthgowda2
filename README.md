# Inventory and Stock Management System - Flask Mini Project

## Features
- Admin login system
- Product CRUD
- Category management
- Supplier management
- Stock IN / Stock OUT transactions
- Low-stock alert system
- Search products by name, SKU, category, supplier
- Dashboard cards and charts
- SQLite SQL database
- Attractive responsive UI

## Login
Username: `admin`  
Password: `admin123`

## How to Run
```bash
cd inventory_stock_management
python -m venv venv
venv\Scripts\activate   # Windows
# source venv/bin/activate  # Mac/Linux
pip install -r requirements.txt
python app.py
```

Open:
```text
http://127.0.0.1:5000/login
```

## Project Structure
```text
inventory_stock_management/
├── app.py
├── database.sql
├── requirements.txt
├── inventory.db  # auto-created after first run
├── templates/
│   ├── base.html
│   ├── login.html
│   ├── dashboard.html
│   ├── products.html
│   ├── categories.html
│   ├── suppliers.html
│   └── transactions.html
└── static/
    ├── css/style.css
    └── js/app.js
```
