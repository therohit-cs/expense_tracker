from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, timedelta
from functools import wraps
import pymysql
import os

app = Flask(__name__)
app.secret_key = 'your-super-secret-key-change-this-123456'
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(days=7)

# MySQL Configuration - UPDATE THESE!
DB_CONFIG = {
    'host': 'localhost',
    'user': 'root',        # Change this
    'password': '',        # Change this
    'database': 'expense_tracker',
    'cursorclass': pymysql.cursors.DictCursor
}

def get_db():
    """Get database connection"""
    return pymysql.connect(**DB_CONFIG)

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please login to access this page', 'danger')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

@app.route('/')
def index():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    return render_template('index.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        email = request.form['email']
        password = request.form['password']
        confirm_password = request.form['confirm_password']
        
        if password != confirm_password:
            flash('Passwords do not match', 'danger')
            return redirect(url_for('register'))
        
        conn = get_db()
        cur = conn.cursor()
        
        # Check if user exists
        cur.execute("SELECT * FROM users WHERE username = %s OR email = %s", (username, email))
        if cur.fetchone():
            flash('Username or email already exists', 'danger')
            cur.close()
            conn.close()
            return redirect(url_for('register'))
        
        # Create user
        password_hash = generate_password_hash(password)
        cur.execute(
            "INSERT INTO users (username, email, password_hash) VALUES (%s, %s, %s)",
            (username, email, password_hash)
        )
        conn.commit()
        
        # Get user ID
        cur.execute("SELECT id FROM users WHERE username = %s", (username,))
        user = cur.fetchone()
        
        # Add default categories
        default_categories = [
            ('Salary', 'income', '#2ecc71', 'fa-briefcase'),
            ('Food & Dining', 'expense', '#e74c3c', 'fa-utensils'),
            ('Transportation', 'expense', '#3498db', 'fa-car'),
            ('Shopping', 'expense', '#9b59b6', 'fa-shopping-cart'),
            ('Entertainment', 'expense', '#f1c40f', 'fa-film'),
            ('Bills', 'expense', '#e67e22', 'fa-bolt'),
            ('Healthcare', 'expense', '#1abc9c', 'fa-heartbeat'),
            ('Education', 'expense', '#34495e', 'fa-graduation-cap'),
            ('Other', 'expense', '#95a5a6', 'fa-ellipsis-h')
        ]
        
        for name, type_, color, icon in default_categories:
            cur.execute(
                """INSERT INTO categories (user_id, name, type, color, icon, is_default) 
                   VALUES (%s, %s, %s, %s, %s, %s)""",
                (user['id'], name, type_, color, icon, True)
            )
        
        conn.commit()
        cur.close()
        conn.close()
        
        flash('Registration successful! Please login.', 'success')
        return redirect(url_for('login'))
    
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        conn = get_db()
        cur = conn.cursor()
        cur.execute("SELECT * FROM users WHERE username = %s", (username,))
        user = cur.fetchone()
        cur.close()
        conn.close()
        
        if user and check_password_hash(user['password_hash'], password):
            session['user_id'] = user['id']
            session['username'] = user['username']
            session['currency'] = user.get('currency', 'USD')
            session['theme'] = user.get('theme', 'light')
            session.permanent = True
            flash('Login successful!', 'success')
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid username or password', 'danger')
    
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    flash('You have been logged out', 'info')
    return redirect(url_for('index'))

@app.route('/dashboard')
@login_required
def dashboard():
    conn = get_db()
    cur = conn.cursor()
    
    # Get totals
    cur.execute(
        """SELECT COALESCE(SUM(amount), 0) as total FROM transactions 
           WHERE user_id = %s AND type = 'income'""",
        (session['user_id'],)
    )
    total_income = cur.fetchone()['total']
    
    cur.execute(
        """SELECT COALESCE(SUM(amount), 0) as total FROM transactions 
           WHERE user_id = %s AND type = 'expense'""",
        (session['user_id'],)
    )
    total_expense = cur.fetchone()['total']
    
    # Get recent transactions
    cur.execute(
        """SELECT t.*, c.name as category_name, c.color, c.icon 
           FROM transactions t
           JOIN categories c ON t.category_id = c.id
           WHERE t.user_id = %s
           ORDER BY t.transaction_date DESC
           LIMIT 5""",
        (session['user_id'],)
    )
    recent_transactions = cur.fetchall()
    
    # Get budgets
    cur.execute(
        """SELECT b.*, c.name as category_name, c.color, c.icon,
           COALESCE((SELECT SUM(amount) FROM transactions 
                    WHERE category_id = b.category_id AND type = 'expense'), 0) as spent
           FROM budgets b
           JOIN categories c ON b.category_id = c.id
           WHERE b.user_id = %s""",
        (session['user_id'],)
    )
    budgets = cur.fetchall()
    
    # Get goals
    cur.execute(
        """SELECT *, (current_amount / target_amount * 100) as progress 
           FROM savings_goals 
           WHERE user_id = %s""",
        (session['user_id'],)
    )
    goals = cur.fetchall()
    
    cur.close()
    conn.close()
    
    return render_template('dashboard.html',
                         total_income=total_income,
                         total_expense=total_expense,
                         balance=total_income - total_expense,
                         recent_transactions=recent_transactions,
                         budgets=budgets,
                         goals=goals)

@app.route('/transactions')
@login_required
def transactions():
    conn = get_db()
    cur = conn.cursor()
    
    cur.execute(
        """SELECT t.*, c.name as category_name, c.color, c.icon 
           FROM transactions t
           JOIN categories c ON t.category_id = c.id
           WHERE t.user_id = %s
           ORDER BY t.transaction_date DESC""",
        (session['user_id'],)
    )
    transactions = cur.fetchall()
    
    cur.close()
    conn.close()
    
    return render_template('transactions.html', transactions=transactions)

@app.route('/add_transaction', methods=['GET', 'POST'])
@login_required
def add_transaction():
    if request.method == 'POST':
        category_id = request.form['category_id']
        amount = request.form['amount']
        type = request.form['type']
        description = request.form['description']
        date = request.form['date']
        
        conn = get_db()
        cur = conn.cursor()
        cur.execute(
            """INSERT INTO transactions (user_id, category_id, amount, type, description, transaction_date)
               VALUES (%s, %s, %s, %s, %s, %s)""",
            (session['user_id'], category_id, amount, type, description, date)
        )
        conn.commit()
        cur.close()
        conn.close()
        
        flash('Transaction added successfully!', 'success')
        return redirect(url_for('transactions'))
    
    # Get categories for dropdown
    conn = get_db()
    cur = conn.cursor()
    cur.execute(
        "SELECT * FROM categories WHERE user_id = %s ORDER BY type, name",
        (session['user_id'],)
    )
    categories = cur.fetchall()
    cur.close()
    conn.close()
    
    return render_template('add_transaction.html', 
                         categories=categories,
                         today=datetime.now().strftime('%Y-%m-%d'))

@app.route('/delete_transaction/<int:id>')
@login_required
def delete_transaction(id):
    conn = get_db()
    cur = conn.cursor()
    cur.execute(
        "DELETE FROM transactions WHERE id = %s AND user_id = %s",
        (id, session['user_id'])
    )
    conn.commit()
    cur.close()
    conn.close()
    
    flash('Transaction deleted successfully!', 'success')
    return redirect(url_for('transactions'))

@app.route('/budgets')
@login_required
def budgets():
    conn = get_db()
    cur = conn.cursor()
    
    cur.execute(
        """SELECT b.*, c.name as category_name, c.color, c.icon,
           COALESCE((SELECT SUM(amount) FROM transactions 
                    WHERE category_id = b.category_id AND type = 'expense'), 0) as spent
           FROM budgets b
           JOIN categories c ON b.category_id = c.id
           WHERE b.user_id = %s""",
        (session['user_id'],)
    )
    budgets = cur.fetchall()
    
    cur.close()
    conn.close()
    
    return render_template('budgets.html', budgets=budgets)

@app.route('/add_budget', methods=['GET', 'POST'])
@login_required
def add_budget():
    if request.method == 'POST':
        category_id = request.form['category_id']
        amount = request.form['amount']
        month = request.form['month']
        year = request.form['year']
        
        conn = get_db()
        cur = conn.cursor()
        
        # Check if budget exists
        cur.execute(
            """SELECT id FROM budgets 
               WHERE user_id = %s AND category_id = %s AND month = %s AND year = %s""",
            (session['user_id'], category_id, month, year)
        )
        
        if cur.fetchone():
            cur.execute(
                """UPDATE budgets SET amount = %s
                   WHERE user_id = %s AND category_id = %s AND month = %s AND year = %s""",
                (amount, session['user_id'], category_id, month, year)
            )
        else:
            cur.execute(
                """INSERT INTO budgets (user_id, category_id, amount, month, year)
                   VALUES (%s, %s, %s, %s, %s)""",
                (session['user_id'], category_id, amount, month, year)
            )
        
        conn.commit()
        cur.close()
        conn.close()
        
        flash('Budget saved successfully!', 'success')
        return redirect(url_for('budgets'))
    
    # Get expense categories
    conn = get_db()
    cur = conn.cursor()
    cur.execute(
        "SELECT * FROM categories WHERE user_id = %s AND type = 'expense' ORDER BY name",
        (session['user_id'],)
    )
    categories = cur.fetchall()
    cur.close()
    conn.close()
    
    return render_template('add_budget.html',
                         categories=categories,
                         current_month=datetime.now().month,
                         current_year=datetime.now().year)

@app.route('/goals')
@login_required
def goals():
    conn = get_db()
    cur = conn.cursor()
    
    cur.execute(
        """SELECT *, 
           (current_amount / target_amount * 100) as progress,
           DATEDIFF(deadline, CURDATE()) as days_left
           FROM savings_goals 
           WHERE user_id = %s""",
        (session['user_id'],)
    )
    goals = cur.fetchall()
    
    cur.close()
    conn.close()
    
    return render_template('goals.html', goals=goals)

@app.route('/add_goal', methods=['GET', 'POST'])
@login_required
def add_goal():
    if request.method == 'POST':
        name = request.form['name']
        target = request.form['target_amount']
        current = request.form.get('current_amount', 0)
        deadline = request.form.get('deadline')
        description = request.form.get('description', '')
        
        conn = get_db()
        cur = conn.cursor()
        cur.execute(
            """INSERT INTO savings_goals (user_id, name, target_amount, current_amount, deadline, description)
               VALUES (%s, %s, %s, %s, %s, %s)""",
            (session['user_id'], name, target, current, deadline, description)
        )
        conn.commit()
        cur.close()
        conn.close()
        
        flash('Goal created successfully!', 'success')
        return redirect(url_for('goals'))
    
    return render_template('add_goal.html')

@app.route('/categories')
@login_required
def categories():
    conn = get_db()
    cur = conn.cursor()
    
    cur.execute(
        """SELECT c.*, COUNT(t.id) as transaction_count
           FROM categories c
           LEFT JOIN transactions t ON c.id = t.category_id
           WHERE c.user_id = %s
           GROUP BY c.id
           ORDER BY c.type, c.name""",
        (session['user_id'],)
    )
    categories = cur.fetchall()
    
    cur.close()
    conn.close()
    
    return render_template('categories.html', categories=categories)

@app.route('/add_category', methods=['GET', 'POST'])
@login_required
def add_category():
    if request.method == 'POST':
        name = request.form['name']
        type = request.form['type']
        color = request.form.get('color', '#3498db')
        icon = request.form.get('icon', 'fa-tag')
        
        conn = get_db()
        cur = conn.cursor()
        
        # Check if exists
        cur.execute(
            "SELECT id FROM categories WHERE user_id = %s AND name = %s AND type = %s",
            (session['user_id'], name, type)
        )
        
        if cur.fetchone():
            flash('Category already exists', 'danger')
            cur.close()
            conn.close()
            return redirect(url_for('add_category'))
        
        cur.execute(
            """INSERT INTO categories (user_id, name, type, color, icon)
               VALUES (%s, %s, %s, %s, %s)""",
            (session['user_id'], name, type, color, icon)
        )
        conn.commit()
        cur.close()
        conn.close()
        
        flash('Category added successfully!', 'success')
        return redirect(url_for('categories'))
    
    return render_template('add_category.html')

@app.route('/reports')
@login_required
def reports():
    return render_template('reports.html')

@app.route('/settings')
@login_required
def settings():
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT * FROM users WHERE id = %s", (session['user_id'],))
    user = cur.fetchone()
    cur.close()
    conn.close()
    
    currencies = ['USD', 'EUR', 'GBP', 'JPY', 'CAD', 'AUD', 'INR']
    return render_template('settings.html', user=user, currencies=currencies)

@app.errorhandler(404)
def page_not_found(e):
    return render_template('404.html'), 404

@app.errorhandler(500)
def internal_server_error(e):
    return render_template('500.html'), 500

if __name__ == '__main__':
    app.run(debug=True, host='127.0.0.1', port=5000)