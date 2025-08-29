from flask import Flask, render_template, request, jsonify, redirect, url_for
import sqlite3
import qrcode
import io
import base64
from datetime import datetime
import os

app = Flask(__name__)

# Initialize database
def init_db():
    conn = sqlite3.connect('attendance.db')
    c = conn.cursor()
    
    c.execute('''CREATE TABLE IF NOT EXISTS classes
                 (id INTEGER PRIMARY KEY, class_name TEXT, teacher_name TEXT, 
                  qr_code TEXT, created_at TIMESTAMP)''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS attendance
                 (id INTEGER PRIMARY KEY, class_id INTEGER, student_name TEXT, 
                  student_id TEXT, timestamp TIMESTAMP,
                  FOREIGN KEY (class_id) REFERENCES classes (id))''')
    
    conn.commit()
    conn.close()

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/teacher')
def teacher_dashboard():
    return render_template('teacher.html')

@app.route('/student')
def student_dashboard():
    return render_template('student.html')

@app.route('/generate_qr', methods=['POST'])
def generate_qr():
    class_name = request.form['class_name']
    teacher_name = request.form['teacher_name']
    
    # Create unique class ID
    conn = sqlite3.connect('attendance.db')
    c = conn.cursor()
    c.execute("INSERT INTO classes (class_name, teacher_name, created_at) VALUES (?, ?, ?)",
              (class_name, teacher_name, datetime.now()))
    class_id = c.lastrowid
    
    # Generate QR code data
    qr_data = f"class_id:{class_id}"
    
    # Create QR code
    qr = qrcode.QRCode(version=1, box_size=10, border=5)
    qr.add_data(qr_data)
    qr.make(fit=True)
    
    img = qr.make_image(fill_color="black", back_color="white")
    
    # Convert to base64
    buffer = io.BytesIO()
    img.save(buffer, format='PNG')
    qr_code_b64 = base64.b64encode(buffer.getvalue()).decode()
    
    # Update database with QR code
    c.execute("UPDATE classes SET qr_code = ? WHERE id = ?", (qr_code_b64, class_id))
    conn.commit()
    conn.close()
    
    return jsonify({
        'success': True,
        'qr_code': qr_code_b64,
        'class_id': class_id,
        'class_name': class_name
    })

@app.route('/mark_attendance', methods=['POST'])
def mark_attendance():
    data = request.json
    qr_data = data['qr_data']
    student_name = data['student_name']
    student_id = data['student_id']
    
    # Extract class_id from QR data
    if qr_data.startswith('class_id:'):
        class_id = int(qr_data.split(':')[1])
        
        conn = sqlite3.connect('attendance.db')
        c = conn.cursor()
        
        # Check if already marked
        c.execute("SELECT * FROM attendance WHERE class_id = ? AND student_id = ?", 
                  (class_id, student_id))
        if c.fetchone():
            conn.close()
            return jsonify({'success': False, 'message': 'Attendance already marked'})
        
        # Mark attendance
        c.execute("INSERT INTO attendance (class_id, student_name, student_id, timestamp) VALUES (?, ?, ?, ?)",
                  (class_id, student_name, student_id, datetime.now()))
        conn.commit()
        conn.close()
        
        return jsonify({'success': True, 'message': 'Attendance marked successfully'})
    
    return jsonify({'success': False, 'message': 'Invalid QR code'})

@app.route('/attendance_records')
def attendance_records():
    conn = sqlite3.connect('attendance.db')
    c = conn.cursor()
    c.execute('''SELECT c.class_name, c.teacher_name, a.student_name, a.student_id, a.timestamp
                 FROM attendance a JOIN classes c ON a.class_id = c.id
                 ORDER BY a.timestamp DESC''')
    records = c.fetchall()
    conn.close()
    
    return render_template('records.html', records=records)

if __name__ == '__main__':
    init_db()
    app.run(debug=True)
