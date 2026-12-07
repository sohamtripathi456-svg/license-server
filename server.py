from flask import Flask, request, jsonify
from flask_cors import CORS
import sqlite3
import uuid
import os

app = Flask(__name__)
# Allows your admin website and C# launcher to talk to this server
CORS(app) 

# Get the directory where the script is running
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, 'licenses.db')

# Setup Database
def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS keys
                 (key TEXT PRIMARY KEY, product TEXT, hwid TEXT, status TEXT)''')
    conn.commit()
    conn.close()

init_db()

# 1. Generate a new key (Called by your admin website)
@app.route('/api/generate', methods=['POST'])
def generate_key():
    data = request.json
    product = data.get('product', 'Movie')
    # Generates a key like MOVIE-A1B2C3D4
    new_key = f"{product.upper()[:10]}-{str(uuid.uuid4())[:8].upper()}"
    
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("INSERT INTO keys (key, product, hwid, status) VALUES (?, ?, ?, ?)", 
              (new_key, product, None, 'active'))
    conn.commit()
    conn.close()
    return jsonify({"key": new_key, "status": "success"})

# 2. Validate Key and Bind HWID (Called by the Buyer's C# Launcher)
@app.route('/api/validate', methods=['POST'])
def validate_key():
    data = request.json
    user_key = data.get('key')
    user_hwid = data.get('hwid')
    
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT hwid, status FROM keys WHERE key = ?", (user_key,))
    row = c.fetchone()
    
    if not row:
        conn.close()
        return jsonify({"error": "Invalid Key"}), 404
        
    saved_hwid, status = row
    
    if status != 'active':
        conn.close()
        return jsonify({"error": "Key Revoked"}), 403
        
    # First time use: Bind the HWID to the key
    if saved_hwid is None:
        c.execute("UPDATE keys SET hwid = ? WHERE key = ?", (user_hwid, user_key))
        conn.commit()
        conn.close()
        return jsonify({"message": "Key Activated & Bound to PC", "status": "success"})
        
    # Already bound to this PC: Allow access
    if saved_hwid == user_hwid:
        conn.close()
        return jsonify({"message": "Welcome back", "status": "success"})
        
    # Bound to a DIFFERENT PC: Block access
    conn.close()
    return jsonify({"error": "Key is already in use on another PC!"}), 403

# 3. Admin: Get all keys (For your admin.html dashboard)
@app.route('/api/admin/keys', methods=['GET'])
def get_keys():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT key, product, hwid, status FROM keys")
    rows = c.fetchall()
    conn.close()
    return jsonify([{"key": r[0], "product": r[1], "hwid": r[2], "status": r[3]} for r in rows])

# 4. Admin: Reset HWID (If a buyer gets a new PC)
@app.route('/api/admin/reset', methods=['POST'])
def reset_hwid():
    data = request.json
    user_key = data.get('key')
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("UPDATE keys SET hwid = NULL WHERE key = ?", (user_key,))
    conn.commit()
    conn.close()
    return jsonify({"status": "success", "message": "HWID Reset Successful"})

if __name__ == '__main__':
    # Render uses port 10000 by default, but this keeps it flexible
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port)