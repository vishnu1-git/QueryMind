import os
import sqlite3
from datetime import datetime, timedelta

def seed_ecommerce_db(db_path: str = "shared_data/ecommerce_sales.db"):
    os.makedirs(os.path.dirname(os.path.abspath(db_path)), exist_ok=True)
    
    # Connect to database (creates it if it doesn't exist)
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # Enable foreign keys
    cursor.execute("PRAGMA foreign_keys = ON;")
    
    # Create tables
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS customers (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT UNIQUE NOT NULL,
        city TEXT NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """)
    
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS products (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        price REAL NOT NULL,
        category TEXT NOT NULL,
        stock INTEGER NOT NULL
    );
    """)
    
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS orders (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        customer_id INTEGER NOT NULL,
        order_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        total_amount REAL NOT NULL,
        FOREIGN KEY(customer_id) REFERENCES customers(id) ON DELETE CASCADE
    );
    """)
    
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS order_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        order_id INTEGER NOT NULL,
        product_id INTEGER NOT NULL,
        quantity INTEGER NOT NULL,
        price REAL NOT NULL,
        FOREIGN KEY(order_id) REFERENCES orders(id) ON DELETE CASCADE,
        FOREIGN KEY(product_id) REFERENCES products(id) ON DELETE RESTRICT
    );
    """)
    
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS reviews (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        product_id INTEGER NOT NULL,
        customer_id INTEGER NOT NULL,
        rating INTEGER CHECK(rating >= 1 AND rating <= 5),
        comment TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(product_id) REFERENCES products(id) ON DELETE CASCADE,
        FOREIGN KEY(customer_id) REFERENCES customers(id) ON DELETE CASCADE
    );
    """)
    
    # Insert Customers (only if empty)
    cursor.execute("SELECT COUNT(*) FROM customers;")
    if cursor.fetchone()[0] == 0:
        customers_data = [
            ("Alice Smith", "alice@gmail.com", "New York"),
            ("Bob Jones", "bob@yahoo.com", "San Francisco"),
            ("Charlie Brown", "charlie@gmail.com", "Chicago"),
            ("David Miller", "david@outlook.com", "Seattle"),
            ("Eve Davis", "eve@gmail.com", "Boston"),
            ("Frank Wilson", "frank@gmail.com", "Austin"),
            ("Grace Taylor", "grace@gmail.com", "Denver"),
            ("Henry Anderson", "henry@gmail.com", "Miami"),
            ("Ivy Thomas", "ivy@gmail.com", "Los Angeles"),
            ("Jack White", "jack@gmail.com", "New York"),
        ]
        cursor.executemany(
            "INSERT INTO customers (name, email, city) VALUES (?, ?, ?);",
            customers_data
        )
        
    # Insert Products (only if empty)
    cursor.execute("SELECT COUNT(*) FROM products;")
    if cursor.fetchone()[0] == 0:
        products_data = [
            ("MacBook Pro 14", 1999.99, "Electronics", 15),
            ("iPhone 15 Pro", 999.99, "Electronics", 30),
            ("Noise Cancelling Headphones", 299.99, "Electronics", 50),
            ("Ergonomic Office Chair", 349.99, "Furniture", 20),
            ("Standing Desk", 499.99, "Furniture", 12),
            ("Leather Journal", 24.99, "Stationery", 100),
            ("Mechanical Keyboard", 129.99, "Electronics", 40),
            ("Stainless Steel Water Bottle", 34.99, "Kitchen", 80),
        ]
        cursor.executemany(
            "INSERT INTO products (name, price, category, stock) VALUES (?, ?, ?, ?);",
            products_data
        )
        
    # Insert Orders and Order Items (only if empty)
    cursor.execute("SELECT COUNT(*) FROM orders;")
    if cursor.fetchone()[0] == 0:
        # We need product prices for calculating orders
        cursor.execute("SELECT id, price FROM products;")
        products = {row[0]: row[1] for row in cursor.fetchall()}
        
        # We need customer IDs
        cursor.execute("SELECT id FROM customers;")
        customer_ids = [row[0] for row in cursor.fetchall()]
        
        # Seed 12 orders across different dates
        base_date = datetime.now() - timedelta(days=30)
        orders_items_data = [
            # order_idx, customer_idx, days_offset, items: [(product_id, quantity)]
            (1, 1, 1, [(1, 1), (3, 1)]),          # Alice bought MacBook & Headphones
            (2, 2, 3, [(2, 1), (8, 2)]),          # Bob bought iPhone & 2 Water Bottles
            (3, 3, 5, [(4, 1)]),                  # Charlie bought Office Chair
            (4, 4, 7, [(5, 1), (7, 1)]),          # David bought Standing Desk & Keyboard
            (5, 5, 9, [(6, 3), (8, 1)]),          # Eve bought 3 Journals & Water Bottle
            (6, 1, 12, [(7, 1)]),                 # Alice bought Keyboard
            (7, 6, 14, [(2, 1)]),                 # Frank bought iPhone
            (8, 7, 17, [(1, 1), (5, 1)]),         # Grace bought MacBook & Standing Desk
            (9, 8, 20, [(3, 2)]),                 # Henry bought 2 Headphones
            (10, 9, 22, [(6, 1), (8, 1)]),        # Ivy bought Journal & Water Bottle
            (11, 10, 25, [(4, 1), (7, 1)]),       # Jack bought Office Chair & Keyboard
            (12, 2, 28, [(3, 1)]),                # Bob bought Headphones
        ]
        
        for o_id, cust_idx, offset, items in orders_items_data:
            order_date = (base_date + timedelta(days=offset)).strftime("%Y-%m-%d %H:%M:%S")
            customer_id = customer_ids[cust_idx - 1]
            
            # Calculate total
            total = sum(products[pid] * qty for pid, qty in items)
            
            cursor.execute(
                "INSERT INTO orders (customer_id, order_date, total_amount) VALUES (?, ?, ?);",
                (customer_id, order_date, total)
            )
            order_db_id = cursor.lastrowid
            
            for pid, qty in items:
                cursor.execute(
                    "INSERT INTO order_items (order_id, product_id, quantity, price) VALUES (?, ?, ?, ?);",
                    (order_db_id, pid, qty, products[pid])
                )
                
    # Insert Reviews (only if empty)
    cursor.execute("SELECT COUNT(*) FROM reviews;")
    if cursor.fetchone()[0] == 0:
        reviews_data = [
            (1, 1, 5, "Absolutely amazing laptop! Extremely fast and great screen."),
            (2, 2, 4, "Great phone, but battery life could be slightly better."),
            (3, 1, 5, "Superb sound quality and active noise cancellation is top notch."),
            (4, 3, 4, "Very comfortable chair, helps with my back pain during long hours."),
            (5, 4, 5, "Perfect standing desk. Quiet motors and very sturdy."),
            (7, 5, 3, "Decent keyboard, but keys are a bit too loud for office work."),
            (1, 7, 5, "Love the screen and build quality."),
            (8, 2, 4, "Stays cold all day long. Highly recommend."),
            (3, 8, 2, "Broke after a week of use. Sound only comes from one side now."),
            (6, 4, 5, "Excellent paper quality, binding is very premium."),
        ]
        # We need customer IDs and product IDs
        cursor.execute("SELECT id FROM customers;")
        cust_ids = [row[0] for row in cursor.fetchall()]
        cursor.execute("SELECT id FROM products;")
        prod_ids = [row[0] for row in cursor.fetchall()]
        
        inserted_reviews = []
        for p_idx, c_idx, rating, comment in reviews_data:
            if p_idx <= len(prod_ids) and c_idx <= len(cust_ids):
                inserted_reviews.append((prod_ids[p_idx - 1], cust_ids[c_idx - 1], rating, comment))
                
        cursor.executemany(
            "INSERT INTO reviews (product_id, customer_id, rating, comment) VALUES (?, ?, ?, ?);",
            inserted_reviews
        )
        
    conn.commit()
    conn.close()

if __name__ == "__main__":
    seed_ecommerce_db()
