# app.py
from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3
from datetime import datetime
from functools import wraps

app = Flask(__name__)
app.secret_key = 'your-secret-key-change-this-in-production'

# Database initialization
def init_db():
    conn = sqlite3.connect('chicken_orders.db')
    c = conn.cursor()
    
    # Users table
    c.execute('''CREATE TABLE IF NOT EXISTS users
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  username TEXT UNIQUE NOT NULL,
                  password TEXT NOT NULL,
                  full_name TEXT NOT NULL,
                  phone TEXT NOT NULL,
                  address TEXT NOT NULL,
                  is_admin INTEGER DEFAULT 0,
                  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''')
    
    # Products table (chicken types)
    c.execute('''CREATE TABLE IF NOT EXISTS products
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  name TEXT NOT NULL,
                  type TEXT NOT NULL,
                  description TEXT,
                  price_per_kg REAL NOT NULL,
                  image_url TEXT,
                  available INTEGER DEFAULT 1,
                  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''')
    
    # Orders table
    c.execute('''CREATE TABLE IF NOT EXISTS orders
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  user_id INTEGER NOT NULL,
                  total_price REAL NOT NULL,
                  status TEXT DEFAULT 'pending',
                  delivery_address TEXT NOT NULL,
                  phone TEXT NOT NULL,
                  notes TEXT,
                  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                  FOREIGN KEY (user_id) REFERENCES users(id))''')
    
    # Order items table (with weight)
    c.execute('''CREATE TABLE IF NOT EXISTS order_items
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  order_id INTEGER NOT NULL,
                  product_id INTEGER NOT NULL,
                  weight REAL NOT NULL,
                  price_per_kg REAL NOT NULL,
                  total_price REAL NOT NULL,
                  FOREIGN KEY (order_id) REFERENCES orders(id),
                  FOREIGN KEY (product_id) REFERENCES products(id))''')
    
    # Create default admin user if not exists
    c.execute("SELECT * FROM users WHERE username='admin'")
    if not c.fetchone():
        admin_password = generate_password_hash('admin123')
        c.execute("INSERT INTO users (username, password, full_name, phone, address, is_admin) VALUES (?, ?, ?, ?, ?, ?)",
                  ('admin', admin_password, 'المدير', '01000000000', 'مكتب الإدارة', 1))
    
    # Add sample products if table is empty
    c.execute("SELECT COUNT(*) FROM products")
    if c.fetchone()[0] == 0:
        products = [
            ('دجاج بلدي طازج', 'بلدي', 'دجاج بلدي طازج عالي الجودة', 85.00, 'https://via.placeholder.com/300x200?text=دجاج+بلدي'),
            ('دجاج ساسو', 'ساسو', 'دجاج ساسو طازج للشوي والقلي', 120.00, 'https://via.placeholder.com/300x200?text=دجاج+ساسو'),
            ('فراخ بيضاء', 'بيضاء', 'فراخ بيضاء طازجة مناسبة لجميع الطبخات', 95.00, 'https://via.placeholder.com/300x200?text=فراخ+بيضاء'),
            ('دجاج رومي', 'رومي', 'دجاج رومي كبير الحجم', 80.00, 'https://via.placeholder.com/300x200?text=دجاج+رومي'),
            ('دجاج أورجانيك', 'أورجانيك', 'دجاج عضوي ممتاز معتمد', 140.00, 'https://via.placeholder.com/300x200?text=دجاج+أورجانيك'),
        ]
        c.executemany("INSERT INTO products (name, type, description, price_per_kg, image_url) VALUES (?, ?, ?, ?, ?)", products)
    
    conn.commit()
    conn.close()

# Login required decorator
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('الرجاء تسجيل الدخول أولاً', 'warning')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

# Admin required decorator
def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session or not session.get('is_admin'):
            flash('ليس لديك صلاحية للوصول لهذه الصفحة', 'danger')
            return redirect(url_for('index'))
        return f(*args, **kwargs)
    return decorated_function

# Home page
@app.route('/')
def index():
    conn = sqlite3.connect('chicken_orders.db')
    c = conn.cursor()
    c.execute("SELECT * FROM products WHERE available=1")
    products = c.fetchall()
    conn.close()
    
    return render_template('home.html', products=products)

# Register
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        full_name = request.form['full_name']
        phone = request.form['phone']
        address = request.form['address']
        
        conn = sqlite3.connect('chicken_orders.db')
        c = conn.cursor()
        
        c.execute("SELECT * FROM users WHERE username=?", (username,))
        if c.fetchone():
            flash('اسم المستخدم موجود بالفعل', 'danger')
            conn.close()
            return redirect(url_for('register'))
        
        hashed_password = generate_password_hash(password)
        c.execute("INSERT INTO users (username, password, full_name, phone, address) VALUES (?, ?, ?, ?, ?)",
                  (username, hashed_password, full_name, phone, address))
        conn.commit()
        conn.close()
        
        flash('تم التسجيل بنجاح! يمكنك تسجيل الدخول الآن', 'success')
        return redirect(url_for('login'))
    
    return render_template('register.html')

# Login
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        conn = sqlite3.connect('chicken_orders.db')
        c = conn.cursor()
        c.execute("SELECT * FROM users WHERE username=?", (username,))
        user = c.fetchone()
        conn.close()
        
        if user and check_password_hash(user[2], password):
            session['user_id'] = user[0]
            session['username'] = user[1]
            session['is_admin'] = user[6]
            flash(f'أهلاً {user[3]}!', 'success')
            
            if user[6]:  # is_admin
                return redirect(url_for('admin_dashboard'))
            return redirect(url_for('index'))
        else:
            flash('اسم المستخدم أو كلمة المرور غير صحيحة', 'danger')
    
    return render_template('login.html')

# Logout
@app.route('/logout')
def logout():
    session.clear()
    flash('تم تسجيل الخروج بنجاح', 'info')
    return redirect(url_for('index'))

# Add to cart with weight
@app.route('/add_to_cart/<int:product_id>', methods=['POST'])
@login_required
def add_to_cart(product_id):
    weight = float(request.form.get('weight', 1))
    
    if 'cart' not in session:
        session['cart'] = {}
    
    cart = session['cart']
    product_id_str = str(product_id)
    
    # Store weight for each product
    if product_id_str in cart:
        cart[product_id_str] += weight
    else:
        cart[product_id_str] = weight
    
    session['cart'] = cart
    flash(f'تم إضافة {weight} كجم للسلة', 'success')
    return redirect(url_for('index'))

# View cart
@app.route('/cart')
@login_required
def cart():
    if 'cart' not in session or not session['cart']:
        return render_template('cart.html', cart_items=[], total=0)
    
    conn = sqlite3.connect('chicken_orders.db')
    c = conn.cursor()
    
    cart_items = []
    total = 0
    
    for product_id, weight in session['cart'].items():
        c.execute("SELECT * FROM products WHERE id=?", (product_id,))
        product = c.fetchone()
        if product:
            subtotal = product[4] * weight  # price_per_kg * weight
            cart_items.append({
                'id': product[0],
                'name': product[1],
                'type': product[2],
                'price_per_kg': product[4],
                'weight': weight,
                'subtotal': subtotal
            })
            total += subtotal
    
    conn.close()
    return render_template('cart.html', cart_items=cart_items, total=total)

# Remove from cart
@app.route('/remove_from_cart/<int:product_id>')
@login_required
def remove_from_cart(product_id):
    if 'cart' in session:
        cart = session['cart']
        product_id_str = str(product_id)
        if product_id_str in cart:
            del cart[product_id_str]
            session['cart'] = cart
            flash('تم الحذف من السلة', 'info')
    return redirect(url_for('cart'))

# Checkout
@app.route('/checkout', methods=['GET', 'POST'])
@login_required
def checkout():
    if 'cart' not in session or not session['cart']:
        flash('السلة فارغة', 'warning')
        return redirect(url_for('index'))
    
    if request.method == 'POST':
        conn = sqlite3.connect('chicken_orders.db')
        c = conn.cursor()
        
        # Get user info
        c.execute("SELECT * FROM users WHERE id=?", (session['user_id'],))
        user = c.fetchone()
        
        delivery_address = request.form.get('address', user[5])
        phone = request.form.get('phone', user[4])
        notes = request.form.get('notes', '')
        
        # Calculate total
        total = 0
        for product_id, weight in session['cart'].items():
            c.execute("SELECT price_per_kg FROM products WHERE id=?", (product_id,))
            product = c.fetchone()
            if product:
                total += product[0] * weight
        
        # Create order
        c.execute("INSERT INTO orders (user_id, total_price, delivery_address, phone, notes) VALUES (?, ?, ?, ?, ?)",
                  (session['user_id'], total, delivery_address, phone, notes))
        order_id = c.lastrowid
        
        # Add order items
        for product_id, weight in session['cart'].items():
            c.execute("SELECT price_per_kg FROM products WHERE id=?", (product_id,))
            product = c.fetchone()
            if product:
                item_total = product[0] * weight
                c.execute("INSERT INTO order_items (order_id, product_id, weight, price_per_kg, total_price) VALUES (?, ?, ?, ?, ?)",
                          (order_id, product_id, weight, product[0], item_total))
        
        conn.commit()
        conn.close()
        
        session['cart'] = {}
        flash(f'تم تقديم الطلب بنجاح! رقم الطلب: {order_id}', 'success')
        return redirect(url_for('my_orders'))
    
    # Get user info for form
    conn = sqlite3.connect('chicken_orders.db')
    c = conn.cursor()
    c.execute("SELECT * FROM users WHERE id=?", (session['user_id'],))
    user = c.fetchone()
    conn.close()
    
    return render_template('checkout.html', user=user)

# My orders
@app.route('/my_orders')
@login_required
def my_orders():
    conn = sqlite3.connect('chicken_orders.db')
    c = conn.cursor()
    c.execute("SELECT * FROM orders WHERE user_id=? ORDER BY created_at DESC", (session['user_id'],))
    orders = c.fetchall()
    conn.close()
    
    return render_template('my_orders.html', orders=orders)

# Admin Dashboard
@app.route('/admin')
@admin_required
def admin_dashboard():
    conn = sqlite3.connect('chicken_orders.db')
    c = conn.cursor()
    
    c.execute("SELECT COUNT(*) FROM users WHERE is_admin=0")
    users_count = c.fetchone()[0]
    
    c.execute("SELECT COUNT(*) FROM products")
    products_count = c.fetchone()[0]
    
    c.execute("SELECT COUNT(*) FROM orders")
    orders_count = c.fetchone()[0]
    
    c.execute("SELECT SUM(total_price) FROM orders WHERE status != 'cancelled'")
    total_revenue = c.fetchone()[0] or 0
    
    conn.close()
    
    return render_template('admin_dashboard.html', 
                          users_count=users_count,
                          products_count=products_count,
                          orders_count=orders_count,
                          total_revenue=total_revenue)

# Admin - Manage Products
@app.route('/admin/products')
@admin_required
def admin_products():
    conn = sqlite3.connect('chicken_orders.db')
    c = conn.cursor()
    c.execute("SELECT * FROM products ORDER BY id DESC")
    products = c.fetchall()
    conn.close()
    
    return render_template('admin_products.html', products=products)

# Admin - Add Product
@app.route('/admin/products/add', methods=['GET', 'POST'])
@admin_required
def admin_add_product():
    if request.method == 'POST':
        name = request.form['name']
        chicken_type = request.form['type']
        description = request.form['description']
        price_per_kg = float(request.form['price_per_kg'])
        image_url = request.form['image_url']
        
        conn = sqlite3.connect('chicken_orders.db')
        c = conn.cursor()
        c.execute("INSERT INTO products (name, type, description, price_per_kg, image_url) VALUES (?, ?, ?, ?, ?)",
                  (name, chicken_type, description, price_per_kg, image_url))
        conn.commit()
        conn.close()
        
        flash('تم إضافة المنتج بنجاح', 'success')
        return redirect(url_for('admin_products'))
    
    return render_template('admin_add_product.html')

# Admin - Edit Product
@app.route('/admin/products/edit/<int:product_id>', methods=['GET', 'POST'])
@admin_required
def admin_edit_product(product_id):
    conn = sqlite3.connect('chicken_orders.db')
    c = conn.cursor()
    
    if request.method == 'POST':
        name = request.form['name']
        chicken_type = request.form['type']
        description = request.form['description']
        price_per_kg = float(request.form['price_per_kg'])
        image_url = request.form['image_url']
        available = 1 if request.form.get('available') else 0
        
        c.execute("UPDATE products SET name=?, type=?, description=?, price_per_kg=?, image_url=?, available=? WHERE id=?",
                  (name, chicken_type, description, price_per_kg, image_url, available, product_id))
        conn.commit()
        conn.close()
        
        flash('تم تحديث المنتج بنجاح', 'success')
        return redirect(url_for('admin_products'))
    
    c.execute("SELECT * FROM products WHERE id=?", (product_id,))
    product = c.fetchone()
    conn.close()
    
    return render_template('admin_edit_product.html', product=product)

# Admin - Delete Product
@app.route('/admin/products/delete/<int:product_id>')
@admin_required
def admin_delete_product(product_id):
    conn = sqlite3.connect('chicken_orders.db')
    c = conn.cursor()
    c.execute("DELETE FROM products WHERE id=?", (product_id,))
    conn.commit()
    conn.close()
    
    flash('تم حذف المنتج', 'info')
    return redirect(url_for('admin_products'))

# Admin - Manage Orders
@app.route('/admin/orders')
@admin_required
def admin_orders():
    conn = sqlite3.connect('chicken_orders.db')
    c = conn.cursor()
    c.execute("""SELECT o.*, u.full_name, u.phone 
                 FROM orders o 
                 JOIN users u ON o.user_id = u.id 
                 ORDER BY o.created_at DESC""")
    orders = c.fetchall()
    conn.close()
    
    return render_template('admin_orders.html', orders=orders)

# Admin - View Order Details
@app.route('/admin/orders/<int:order_id>')
@admin_required
def admin_order_details(order_id):
    conn = sqlite3.connect('chicken_orders.db')
    c = conn.cursor()
    
    c.execute("""SELECT o.*, u.full_name, u.phone, u.address 
                 FROM orders o 
                 JOIN users u ON o.user_id = u.id 
                 WHERE o.id=?""", (order_id,))
    order = c.fetchone()
    
    c.execute("""SELECT oi.*, p.name, p.type 
                 FROM order_items oi 
                 JOIN products p ON oi.product_id = p.id 
                 WHERE oi.order_id=?""", (order_id,))
    items = c.fetchall()
    
    conn.close()
    
    return render_template('admin_order_details.html', order=order, items=items)

# Admin - Update Order Status
@app.route('/admin/orders/update/<int:order_id>/<status>')
@admin_required
def admin_update_order(order_id, status):
    conn = sqlite3.connect('chicken_orders.db')
    c = conn.cursor()
    c.execute("UPDATE orders SET status=? WHERE id=?", (status, order_id))
    conn.commit()
    conn.close()
    
    flash('تم تحديث حالة الطلب', 'success')
    return redirect(url_for('admin_orders'))

# Admin - Manage Users
@app.route('/admin/users')
@admin_required
def admin_users():
    conn = sqlite3.connect('chicken_orders.db')
    c = conn.cursor()
    c.execute("SELECT * FROM users WHERE is_admin=0 ORDER BY created_at DESC")
    users = c.fetchall()
    conn.close()
    
    return render_template('admin_users.html', users=users)

# Admin - Delete User
@app.route('/admin/users/delete/<int:user_id>')
@admin_required
def admin_delete_user(user_id):
    conn = sqlite3.connect('chicken_orders.db')
    c = conn.cursor()
    c.execute("DELETE FROM users WHERE id=? AND is_admin=0", (user_id,))
    conn.commit()
    conn.close()
    
    flash('تم حذف المستخدم', 'info')
    return redirect(url_for('admin_users'))

if __name__ == '__main__':
    init_db()
import os

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
