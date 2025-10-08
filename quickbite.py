from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
import sqlite3
from datetime import datetime
import os

app = Flask(__name__)
# IMPORTANT: Change this key in a production environment
app.secret_key = 'your-secret-key-here-change-in-production' 

# CONTEXT PROCESSOR: Makes 'now' (datetime object) available to ALL templates
@app.context_processor
def inject_global_vars():
    """Injects current UTC datetime object into all template contexts."""
    return {'now': datetime.utcnow()} 

# Database initialization
def init_db():
    conn = sqlite3.connect('quickbite.db')
    c = conn.cursor()
    
    # 1. Users table
    c.execute('''CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        email TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL,
        name TEXT NOT NULL,
        phone TEXT,
        role TEXT NOT NULL,
        department TEXT,
        canteen_store TEXT,
        approved INTEGER DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')
    
    # 2. Food categories table
    c.execute('''CREATE TABLE IF NOT EXISTS categories (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT UNIQUE NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')
    
    # 3. Food stores table
    c.execute('''CREATE TABLE IF NOT EXISTS food_stores (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT UNIQUE NOT NULL,
        description TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')
    
    # 4. Food items table
    c.execute('''CREATE TABLE IF NOT EXISTS food_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        description TEXT,
        price REAL NOT NULL,
        category_id INTEGER,
        store_id INTEGER,
        available INTEGER DEFAULT 1,
        image_url TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (category_id) REFERENCES categories(id),
        FOREIGN KEY (store_id) REFERENCES food_stores(id)
    )''')
    
    # 5. Orders table
    c.execute('''CREATE TABLE IF NOT EXISTS orders (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        food_item_id INTEGER NOT NULL,
        quantity INTEGER DEFAULT 1,
        total_price REAL NOT NULL,
        special_instructions TEXT,
        status TEXT DEFAULT 'Received',
        order_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(id),
        FOREIGN KEY (food_item_id) REFERENCES food_items(id)
    )''')
    
    # 6. Messages table
    c.execute('''CREATE TABLE IF NOT EXISTS messages (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        sender_id INTEGER NOT NULL,
        receiver_id INTEGER NOT NULL,
        message TEXT NOT NULL,
        sent_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (sender_id) REFERENCES users(id),
        FOREIGN KEY (receiver_id) REFERENCES users(id)
    )''')
    
    # 7. Gallery table
    c.execute('''CREATE TABLE IF NOT EXISTS gallery (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        store_id INTEGER NOT NULL,
        image_url TEXT NOT NULL,
        caption TEXT,
        uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (store_id) REFERENCES food_stores(id)
    )''')
    
    # Create default admin if not exists
    c.execute("SELECT * FROM users WHERE role='admin' LIMIT 1")
    if not c.fetchone():
        admin_password = generate_password_hash('admin123')
        c.execute("""INSERT INTO users (email, password, name, role, approved) 
                     VALUES (?, ?, ?, ?, ?)""",
                  ('admin@sjcet.ac.in', admin_password, 'System Admin', 'admin', 1))
    
    # Add default categories
    categories_list = ['North Indian', 'South Indian', 'Chinese', 'Continental', 'Snacks', 'Beverages']
    for cat in categories_list:
        c.execute("INSERT OR IGNORE INTO categories (name) VALUES (?)", (cat,))
    
    conn.commit()
    
    # =======================================================
    # START: INSERT DEFAULT STORE AND MENU ITEMS
    # =======================================================

    # 1. Add Default Store
    c.execute("INSERT OR IGNORE INTO food_stores (name, description) VALUES (?, ?)",
              ('QuickBite Cafe', 'The main canteen store serving all basic items.'))
    conn.commit()

    # 2. Get IDs for insertion
    try:
        store_info = c.execute("SELECT id, name FROM food_stores WHERE name='QuickBite Cafe'").fetchone()
        if store_info:
            store_id = store_info[0]
            store_name = store_info[1]
        else:
            raise Exception("Default store not found.")
    except Exception:
        # If the DB is newly created, this won't fail, but good to handle
        conn.close()
        return

    category_ids = {}
    for name in categories_list:
        result = c.execute("SELECT id FROM categories WHERE name=?", (name,)).fetchone()
        if result:
            category_ids[name] = result[0]

    # 3. Define Default Food Items
    default_food_items = [
        # Beverages
        ('Pepsi (Can)', 'Chilled Pepsi soda.', 40.00, category_ids.get('Beverages'), store_id, 'images/beverages/pepsi.png'),
        ('Coca-Cola (Can)', 'Chilled Coca-Cola soda.', 40.00, category_ids.get('Beverages'), store_id, 'images/beverages/cocacola.png'),
        ('Fanta (Bottle)', 'Orange flavored soda.', 45.00, category_ids.get('Beverages'), store_id, 'images/beverages/fanta.png'),
        ('Mountain Dew', 'Lemon-lime flavored soda.', 45.00, category_ids.get('Beverages'), store_id, 'images/beverages/mountaindew.png'),
        ('Hot Tea', 'Freshly brewed hot tea.', 15.00, category_ids.get('Beverages'), store_id, 'images/beverages/tea.png'),
        ('Coffee', 'Hot South Indian filter coffee.', 20.00, category_ids.get('Beverages'), store_id, 'images/beverages/coffee.png'),
        
        # Snacks
        ('Veg Samosa (2 pcs)', 'Crispy pastry filled with spiced potatoes.', 30.00, category_ids.get('Snacks'), store_id, 'images/snacks/samosa.png'),
        ('French Fries', 'Crispy golden fries with ketchup.', 60.00, category_ids.get('Snacks'), store_id, 'images/snacks/fries.png'),
        ('Chicken Puff', 'Flaky pastry with spicy chicken filling.', 45.00, category_ids.get('Snacks'), store_id, 'images/snacks/chicken_puff.png'),
        
        # Meals
        ('Masala Dosa', 'South Indian crepe with potato filling.', 70.00, category_ids.get('South Indian'), store_id, 'images/meals/masala_dosa.png'),
        ('Veg Thali', 'Full vegetarian meal platter.', 120.00, category_ids.get('South Indian'), store_id, 'images/meals/veg_thali.png'),
        ('Chicken Biryani', 'Aromatic rice dish with spiced chicken.', 150.00, category_ids.get('North Indian'), store_id, 'images/meals/chicken_biryani.png'),
    ]

    for name, desc, price, cat_id, s_id, img_url in default_food_items:
        c.execute("""
            INSERT OR IGNORE INTO food_items 
            (name, description, price, category_id, store_id, image_url) 
            VALUES (?, ?, ?, ?, ?, ?)
        """, (name, desc, price, cat_id, s_id, img_url))
    
    # Create a default STAFF user and link them to the default store
    c.execute("SELECT * FROM users WHERE email='staff@sjcet.ac.in' LIMIT 1")
    if not c.fetchone():
        staff_password = generate_password_hash('staff123')
        c.execute("""INSERT INTO users (email, password, name, role, canteen_store, approved) 
                     VALUES (?, ?, ?, ?, ?, ?)""",
                  ('staff@sjcet.ac.in', staff_password, 'Canteen Manager', 'staff', store_name, 1))
    
    # =======================================================
    # END: INSERT DEFAULT STORE AND MENU ITEMS
    # =======================================================

    conn.commit()
    conn.close()

# Database helper
def get_db():
    conn = sqlite3.connect('quickbite.db')
    conn.row_factory = sqlite3.Row
    return conn

# Login required decorator
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please login to access this page.', 'warning')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

# Role required decorator
def role_required(*roles):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if 'role' not in session or session['role'] not in roles:
                flash('You do not have permission to access this page.', 'danger')
                return redirect(url_for('index'))
            return f(*args, **kwargs)
        return decorated_function
    return decorator

# Routes
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        
        conn = get_db()
        user = conn.execute('SELECT * FROM users WHERE email = ?', (email,)).fetchone()
        conn.close()
        
        if user and check_password_hash(user['password'], password):
            if user['approved'] == 0:
                flash('Your account is pending approval from admin.', 'warning')
                return redirect(url_for('login'))
            
            session['user_id'] = user['id']
            session['name'] = user['name']
            session['role'] = user['role']
            session['email'] = user['email']
            
            if user['role'] == 'admin':
                return redirect(url_for('admin_dashboard'))
            elif user['role'] == 'staff':
                return redirect(url_for('staff_dashboard'))
            else:
                return redirect(url_for('user_dashboard'))
        else:
            flash('Invalid email or password.', 'danger')
    
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        name = request.form.get('name')
        phone = request.form.get('phone')
        role = request.form.get('role', 'user')
        department = request.form.get('department')
        canteen_store = request.form.get('canteen_store')
        
        conn = get_db()
        try:
            hashed_password = generate_password_hash(password)
            conn.execute("""INSERT INTO users (email, password, name, phone, role, department, canteen_store) 
                           VALUES (?, ?, ?, ?, ?, ?, ?)""",
                         (email, hashed_password, name, phone, role, department, canteen_store))
            conn.commit()
            flash('Registration successful! Please wait for admin approval.', 'success')
            return redirect(url_for('login'))
        except sqlite3.IntegrityError:
            flash('Email already exists!', 'danger')
        finally:
            conn.close()
    
    conn = get_db()
    stores = conn.execute('SELECT * FROM food_stores').fetchall()
    conn.close()
    
    return render_template('register.html', stores=stores)

@app.route('/logout')
def logout():
    session.clear()
    flash('You have been logged out successfully.', 'success')
    return redirect(url_for('index'))

# Admin Routes
@app.route('/admin/dashboard')
@login_required
@role_required('admin')
def admin_dashboard():
    conn = get_db()
    users_count = conn.execute('SELECT COUNT(*) as count FROM users WHERE role="user"').fetchone()['count']
    staff_count = conn.execute('SELECT COUNT(*) as count FROM users WHERE role="staff"').fetchone()['count']
    orders_count = conn.execute('SELECT COUNT(*) as count FROM orders').fetchone()['count']
    pending_users = conn.execute('SELECT COUNT(*) as count FROM users WHERE approved=0').fetchone()['count']
    conn.close()
    
    return render_template('admin_dashboard.html', 
                           users_count=users_count,
                           staff_count=staff_count,
                           orders_count=orders_count,
                           pending_users=pending_users)

@app.route('/admin/users')
@login_required
@role_required('admin')
def admin_users():
    conn = get_db()
    users = conn.execute('SELECT * FROM users WHERE role != "admin" ORDER BY created_at DESC').fetchall()
    conn.close()
    return render_template('admin_users.html', users=users)

@app.route('/admin/approve_user/<int:user_id>')
@login_required
@role_required('admin')
def approve_user(user_id):
    conn = get_db()
    conn.execute('UPDATE users SET approved = 1 WHERE id = ?', (user_id,))
    conn.commit()
    conn.close()
    flash('User approved successfully!', 'success')
    return redirect(url_for('admin_users'))

@app.route('/admin/delete_user/<int:user_id>')
@login_required
@role_required('admin')
def delete_user(user_id):
    conn = get_db()
    conn.execute('DELETE FROM users WHERE id = ?', (user_id,))
    conn.commit()
    conn.close()
    flash('User deleted successfully!', 'success')
    return redirect(url_for('admin_users'))

@app.route('/admin/food_stores', methods=['GET', 'POST'])
@login_required
@role_required('admin')
def admin_food_stores():
    if request.method == 'POST':
        name = request.form.get('name')
        description = request.form.get('description')
        
        conn = get_db()
        try:
            conn.execute('INSERT INTO food_stores (name, description) VALUES (?, ?)', 
                         (name, description))
            conn.commit()
            flash('Food store added successfully!', 'success')
        except sqlite3.IntegrityError:
            flash('Store name already exists!', 'danger')
        finally:
            conn.close()
    
    conn = get_db()
    stores = conn.execute('SELECT * FROM food_stores ORDER BY created_at DESC').fetchall()
    conn.close()
    return render_template('admin_food_stores.html', stores=stores)

@app.route('/admin/delete_store/<int:store_id>')
@login_required
@role_required('admin')
def delete_store(store_id):
    conn = get_db()
    conn.execute('DELETE FROM food_stores WHERE id = ?', (store_id,))
    conn.commit()
    conn.close()
    flash('Store deleted successfully!', 'success')
    return redirect(url_for('admin_food_stores'))

@app.route('/admin/categories', methods=['GET', 'POST'])
@login_required
@role_required('admin')
def admin_categories():
    if request.method == 'POST':
        name = request.form.get('name')
        conn = get_db()
        try:
            conn.execute('INSERT INTO categories (name) VALUES (?)', (name,))
            conn.commit()
            flash('Category added successfully!', 'success')
        except sqlite3.IntegrityError:
            flash('Category already exists!', 'danger')
        finally:
            conn.close()
    
    conn = get_db()
    categories = conn.execute('SELECT * FROM categories ORDER BY name').fetchall()
    conn.close()
    return render_template('admin_categories.html', categories=categories)

@app.route('/admin/food_items', methods=['GET', 'POST'])
@login_required
@role_required('admin')
def admin_food_items():
    if request.method == 'POST':
        name = request.form.get('name')
        description = request.form.get('description')
        price = request.form.get('price')
        category_id = request.form.get('category_id')
        store_id = request.form.get('store_id')
        
        conn = get_db()
        conn.execute("""INSERT INTO food_items (name, description, price, category_id, store_id) 
                         VALUES (?, ?, ?, ?, ?)""",
                       (name, description, price, category_id, store_id))
        conn.commit()
        conn.close()
        flash('Food item added successfully!', 'success')
        return redirect(url_for('admin_food_items'))
    
    conn = get_db()
    items = conn.execute('''SELECT fi.*, c.name as category_name, fs.name as store_name 
                           FROM food_items fi 
                           LEFT JOIN categories c ON fi.category_id = c.id 
                           LEFT JOIN food_stores fs ON fi.store_id = fs.id 
                           ORDER BY fi.created_at DESC''').fetchall()
    categories = conn.execute('SELECT * FROM categories').fetchall()
    stores = conn.execute('SELECT * FROM food_stores').fetchall()
    conn.close()
    return render_template('admin_food_items.html', items=items, categories=categories, stores=stores)

@app.route('/admin/delete_item/<int:item_id>')
@login_required
@role_required('admin')
def delete_item(item_id):
    conn = get_db()
    conn.execute('DELETE FROM food_items WHERE id = ?', (item_id,))
    conn.commit()
    conn.close()
    flash('Item deleted successfully!', 'success')
    return redirect(url_for('admin_food_items'))

# User Routes
@app.route('/user/dashboard')
@login_required
@role_required('user')
def user_dashboard():
    conn = get_db()
    recent_orders = conn.execute('''SELECT o.*, fi.name as item_name, fi.price 
                                   FROM orders o 
                                   JOIN food_items fi ON o.food_item_id = fi.id 
                                   WHERE o.user_id = ? 
                                   ORDER BY o.order_date DESC LIMIT 5''',
                                 (session['user_id'],)).fetchall()
    conn.close()
    return render_template('user_dashboard.html', recent_orders=recent_orders)

@app.route('/user/order_food')
@login_required
@role_required('user')
def order_food():
    category = request.args.get('category')
    store = request.args.get('store')
    
    conn = get_db()
    query = '''SELECT fi.*, c.name as category_name, fs.name as store_name 
               FROM food_items fi 
               LEFT JOIN categories c ON fi.category_id = c.id 
               LEFT JOIN food_stores fs ON fi.store_id = fs.id 
               WHERE fi.available = 1'''
    
    params = []
    if category:
        query += ' AND c.name = ?'
        params.append(category)
    if store:
        query += ' AND fs.name = ?'
        params.append(store)
    
    query += ' ORDER BY fi.name'
    
    items = conn.execute(query, params).fetchall()
    categories = conn.execute('SELECT DISTINCT name FROM categories').fetchall()
    stores = conn.execute('SELECT DISTINCT name FROM food_stores').fetchall()
    conn.close()
    
    return render_template('order_food.html', items=items, categories=categories, stores=stores)

@app.route('/user/place_order', methods=['POST'])
@login_required
@role_required('user')
def place_order():
    item_id = request.form.get('item_id')
    quantity = int(request.form.get('quantity', 1))
    instructions = request.form.get('instructions')
    
    conn = get_db()
    item = conn.execute('SELECT * FROM food_items WHERE id = ?', (item_id,)).fetchone()
    
    if item:
        total_price = item['price'] * quantity
        conn.execute("""INSERT INTO orders (user_id, food_item_id, quantity, total_price, special_instructions) 
                       VALUES (?, ?, ?, ?, ?)""",
                     (session['user_id'], item_id, quantity, total_price, instructions))
        conn.commit()
        flash('Order placed successfully!', 'success')
    else:
        flash('Item not found!', 'danger')
    
    conn.close()
    return redirect(url_for('order_food'))

@app.route('/user/order_history')
@login_required
@role_required('user')
def order_history():
    conn = get_db()
    orders = conn.execute('''SELECT o.*, fi.name as item_name, fi.price, fs.name as store_name 
                            FROM orders o 
                            JOIN food_items fi ON o.food_item_id = fi.id 
                            JOIN food_stores fs ON fi.store_id = fs.id 
                            WHERE o.user_id = ? 
                            ORDER BY o.order_date DESC''',
                          (session['user_id'],)).fetchall()
    conn.close()
    return render_template('order_history.html', orders=orders)

# Staff Routes
@app.route('/staff/dashboard')
@login_required
@role_required('staff')
def staff_dashboard():
    conn = get_db()
    user = conn.execute('SELECT * FROM users WHERE id = ?', (session['user_id'],)).fetchone()
    
    # Defensive check for canteen_store affiliation
    if not user or not user['canteen_store']:
        flash('Your staff account is not affiliated with a store.', 'danger')
        conn.close()
        return redirect(url_for('index'))

    pending_orders = conn.execute('''SELECT COUNT(*) as count FROM orders o 
                                   JOIN food_items fi ON o.food_item_id = fi.id 
                                   JOIN food_stores fs ON fi.store_id = fs.id 
                                   WHERE fs.name = ? AND o.status = "Received"''',
                                 (user['canteen_store'],)).fetchone()['count']
    
    total_orders = conn.execute('''SELECT COUNT(*) as count FROM orders o 
                                 JOIN food_items fi ON o.food_item_id = fi.id 
                                 JOIN food_stores fs ON fi.store_id = fs.id 
                                 WHERE fs.name = ?''',
                               (user['canteen_store'],)).fetchone()['count']
    
    conn.close()
    return render_template('staff_dashboard.html', pending_orders=pending_orders, total_orders=total_orders)

@app.route('/staff/orders')
@login_required
@role_required('staff')
def staff_orders():
    conn = get_db()
    user = conn.execute('SELECT * FROM users WHERE id = ?', (session['user_id'],)).fetchone()
    
    # Defensive check for canteen_store affiliation
    if not user or not user['canteen_store']:
        flash('Your staff account is not affiliated with a store.', 'danger')
        conn.close()
        return redirect(url_for('staff_dashboard'))
        
    orders = conn.execute('''SELECT o.*, fi.name as item_name, fi.price, u.name as user_name, u.phone, fs.name as store_name
                            FROM orders o 
                            JOIN food_items fi ON o.food_item_id = fi.id 
                            JOIN food_stores fs ON fi.store_id = fs.id 
                            JOIN users u ON o.user_id = u.id 
                            WHERE fs.name = ? 
                            ORDER BY o.order_date DESC''',
                          (user['canteen_store'],)).fetchall()
    conn.close()
    return render_template('staff_orders.html', orders=orders)

@app.route('/staff/update_order_status/<int:order_id>/<status>')
@login_required
@role_required('staff')
def update_order_status(order_id, status):
    conn = get_db()
    conn.execute('UPDATE orders SET status = ? WHERE id = ?', (status, order_id))
    conn.commit()
    conn.close()
    flash(f'Order status updated to {status}!', 'success')
    return redirect(url_for('staff_orders'))

@app.route('/staff/add_food', methods=['GET', 'POST'])
@login_required
@role_required('staff')
def staff_add_food():
    conn = get_db()
    user = conn.execute('SELECT * FROM users WHERE id = ?', (session['user_id'],)).fetchone()
    
    # Defensive check for store affiliation
    if not user or not user['canteen_store']:
        flash('Your staff account is not affiliated with a canteen store.', 'danger')
        conn.close()
        return redirect(url_for('staff_dashboard'))
        
    store = conn.execute('SELECT * FROM food_stores WHERE name = ?', (user['canteen_store'],)).fetchone()
    
    if not store:
        flash(f"Store '{user['canteen_store']}' not found in the database. Please contact admin.", 'danger')
        conn.close()
        return redirect(url_for('staff_dashboard'))
        
    if request.method == 'POST':
        name = request.form.get('name')
        description = request.form.get('description')
        price = request.form.get('price')
        category_id = request.form.get('category_id')
        
        conn.execute("""INSERT INTO food_items (name, description, price, category_id, store_id) 
                         VALUES (?, ?, ?, ?, ?)""",
                       (name, description, price, category_id, store['id']))
        conn.commit()
        conn.close()
        flash('Food item added successfully!', 'success')
        return redirect(url_for('staff_add_food'))
    
    # GET request logic
    categories = conn.execute('SELECT * FROM categories').fetchall()
    
    items = conn.execute('''SELECT fi.*, c.name as category_name 
                           FROM food_items fi 
                           LEFT JOIN categories c ON fi.category_id = c.id 
                           WHERE fi.store_id = ? 
                           ORDER BY fi.created_at DESC''',
                         (store['id'],)).fetchall()
    conn.close()
    
    return render_template('staff_add_food.html', categories=categories, items=items)

if __name__ == '__main__':
    # Initialize the database and insert default data/users
    init_db()
    app.run(debug=True)