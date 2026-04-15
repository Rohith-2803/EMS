from flask import Flask, render_template, request, redirect, url_for, session, flash
from itsdangerous import URLSafeTimedSerializer, SignatureExpired, BadSignature
import smtplib
from email.message import EmailMessage
import sqlite3

app = Flask(__name__)
app.secret_key = "super_secret_key_fallback"

DATABASE = 'ems.db'

def get_db_connection():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn

# Database is initialized via external init_db.py

# Initialize itsdangerous serializer
serializer = URLSafeTimedSerializer(app.secret_key)

@app.route('/')
def home():
    if 'admin_username' in session:
        return redirect(url_for('dashboard'))
    return render_template('login.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        conn = get_db_connection()
        admin = conn.execute('SELECT * FROM admins WHERE username = ? AND password_hash = ?', (username, password)).fetchone()
        conn.close()
        
        if admin:
            session['admin_username'] = username
            flash('Login successful!', 'success')
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid username or password', 'danger')
            
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        email = request.form['email']
        password = request.form['password']
        confirm_password = request.form['confirm_password']
        
        if password != confirm_password:
            flash('Passwords do not match!', 'danger')
            return redirect(url_for('register'))
            
        conn = get_db_connection()
        try:
            conn.execute('INSERT INTO admins (username, email, password_hash) VALUES (?, ?, ?)', (username, email, password))
            conn.commit()
            flash('Registration successful! Please login.', 'success')
            return redirect(url_for('login'))
        except sqlite3.IntegrityError:
            flash('Username or email already exists.', 'danger')
        finally:
            conn.close()
        
    return render_template('register.html')

@app.route('/forgot_password', methods=['GET', 'POST'])
def forgot_password():
    if request.method == 'POST':
        email = request.form['email']
        
        conn = get_db_connection()
        admin = conn.execute('SELECT * FROM admins WHERE email = ?', (email,)).fetchone()
        conn.close()
        
        if admin:
            admin_username = admin['username']
            # Generate a time-limited token
            token = serializer.dumps(email, salt='password-reset-salt')
            reset_link = url_for('reset_password', token=token, _external=True)
            
            # Send reset email
            sender_email = "rohith252002@gmail.com"
            sender_password = "ydgv piyi ntlc tjpq"
            
            msg = EmailMessage()
            msg['Subject'] = 'EMS - Password Reset Request'
            msg['From'] = sender_email
            msg['To'] = email
            msg.set_content(
                f"Hello {admin_username},\n\n"
                f"You requested a password reset. Click the link below to reset your password:\n\n"
                f"{reset_link}\n\n"
                f"This link will expire in 15 minutes.\n\n"
                f"If you did not request this, please ignore this email."
            )
            
            try:
                with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
                    server.login(sender_email, sender_password)
                    server.send_message(msg)
                flash('A password reset link has been sent to your email.', 'success')
            except Exception as e:
                print("Failed to send reset email:", e)
                flash('Failed to send reset email. Please try again later.', 'danger')
        else:
            # Don't reveal whether the email exists (security best practice)
            flash('If an account with that email exists, a reset link has been sent.', 'info')
        
        return redirect(url_for('forgot_password'))
        
    return render_template('forgot_password.html')

@app.route('/reset_password/<token>', methods=['GET', 'POST'])
def reset_password(token):
    try:
        # Token expires after 900 seconds (15 minutes)
        email = serializer.loads(token, salt='password-reset-salt', max_age=900)
    except SignatureExpired:
        flash('The reset link has expired. Please request a new one.', 'danger')
        return redirect(url_for('forgot_password'))
    except BadSignature:
        flash('Invalid reset link.', 'danger')
        return redirect(url_for('forgot_password'))
    
    if request.method == 'POST':
        password = request.form['password']
        confirm_password = request.form['confirm_password']
        
        if password != confirm_password:
            flash('Passwords do not match!', 'danger')
            return redirect(url_for('reset_password', token=token))
        
        conn = get_db_connection()
        cursor = conn.execute('UPDATE admins SET password_hash = ? WHERE email = ?', (password, email))
        conn.commit()
        
        if cursor.rowcount > 0:
            conn.close()
            flash('Your password has been reset successfully! Please login.', 'success')
            return redirect(url_for('login'))
        
        conn.close()
        flash('Account not found.', 'danger')
        return redirect(url_for('forgot_password'))
    
    return render_template('reset_password.html', token=token)

@app.route('/about')
def about():
    return render_template('about.html')

@app.route('/contact', methods=['GET', 'POST'])
def contact():
    if request.method == 'POST':
        name = request.form.get('name')
        phone = request.form.get('phone')
        user_email = request.form.get('email')
        reason = request.form.get('reason')

        # --- Email Configuration ---
        # Provide your SMTP credentials below
        developer_email = "rohith252002@gmail.com" # Where to send the email
        sender_email = "rohith252002@gmail.com"     # Your sending email address
        sender_password = "ydgv piyi ntlc tjpq"     # App password for the sending email
        
        msg = EmailMessage()
        msg['Subject'] = f"EMS Support: New Query from {name}"
        msg['From'] = sender_email
        msg['To'] = developer_email
        msg['Reply-To'] = user_email
        msg.set_content(f"Name: {name}\nPhone: {phone}\nEmail: {user_email}\nReason:\n{reason}")

        try:
            # Setup assuming Gmail SMTP (update host/port if using a different provider)
            with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
                server.login(sender_email, sender_password)
                server.send_message(msg)
            flash('Your message has been submitted to the developer!', 'success')
        except Exception as e:
            print("Failed to send email:", e)
            flash('Message was received but failed to email the developer (check SMTP config).', 'danger')

        return redirect(url_for('home'))
        
    return render_template('contact.html')

@app.route('/dashboard')
def dashboard():
    if 'admin_username' not in session:
        flash('Please login to access the dashboard', 'danger')
        return redirect(url_for('login'))
        
    conn = get_db_connection()
    employees = conn.execute('SELECT * FROM employees').fetchall()
    conn.close()
    return render_template('dashboard.html', employees=employees)

@app.route('/add_employee', methods=['GET', 'POST'])
def add_employee():
    if 'admin_username' not in session:
        return redirect(url_for('login'))
        
    if request.method == 'POST':
        ename = request.form['ename']
        email = request.form['email']
        phone = request.form['phone']
        department = request.form['department']
        salary = request.form['salary']
            
        conn = get_db_connection()
        try:
            conn.execute('INSERT INTO employees (ename, email, phone, department, salary) VALUES (?, ?, ?, ?, ?)',
                         (ename, email, phone, department, salary))
            conn.commit()
            flash('Employee added successfully', 'success')
            return redirect(url_for('dashboard'))
        except sqlite3.IntegrityError:
            flash('Email already exists.', 'danger')
        finally:
            conn.close()
        
    return render_template('add_employee.html')

@app.route('/update_employee/<int:id>', methods=['GET', 'POST'])
def update_employee(id):
    if 'admin_username' not in session:
        return redirect(url_for('login'))
        
    conn = get_db_connection()
    employee = conn.execute('SELECT * FROM employees WHERE id = ?', (id,)).fetchone()
    
    if not employee:
        conn.close()
        return redirect(url_for('dashboard'))
    
    if request.method == 'POST':
        ename = request.form['ename']
        email = request.form['email']
        phone = request.form['phone']
        department = request.form['department']
        salary = request.form['salary']
        
        conn.execute('UPDATE employees SET ename = ?, email = ?, phone = ?, department = ?, salary = ? WHERE id = ?',
                     (ename, email, phone, department, salary, id))
        conn.commit()
        conn.close()
        
        flash('Employee updated successfully', 'success')
        return redirect(url_for('dashboard'))
        
    conn.close()
    return render_template('update_employee.html', employee=employee)

@app.route('/delete_employee/<int:id>')
def delete_employee(id):
    if 'admin_username' not in session:
        return redirect(url_for('login'))
        
    conn = get_db_connection()
    conn.execute('DELETE FROM employees WHERE id = ?', (id,))
    conn.commit()
    conn.close()
    flash('Employee deleted successfully', 'success')
    return redirect(url_for('dashboard'))

@app.route('/view_employee/<int:id>')
def view_employee(id):
    if 'admin_username' not in session:
        return redirect(url_for('login'))
        
    conn = get_db_connection()
    employee = conn.execute('SELECT * FROM employees WHERE id = ?', (id,)).fetchone()
    conn.close()
    
    if not employee:
        flash('Employee not found', 'danger')
        return redirect(url_for('dashboard'))
        
    return render_template('view_employee.html', employee=employee)

@app.route('/logout')
def logout():
    session.clear()
    flash('You have been logged out', 'info')
    return redirect(url_for('login'))

if __name__ == '__main__':
    app.run(debug=True, port=5000)
