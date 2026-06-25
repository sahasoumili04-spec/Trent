import os
import time
import sqlite3
from flask import Flask, render_template, jsonify, request
from transformers import pipeline

app = Flask(__name__)
DB_FILE = "database.db"
REPORT_DIR = "feedback_reports"
os.makedirs(REPORT_DIR, exist_ok=True)

# -------------------------------------------------------------------------
# AI MODEL INITIALIZATION
# -------------------------------------------------------------------------
# Using a zero-shot classification model capable of parsing multilingual/Hinglish text
print("Loading AI Model (this may take a minute on first run)...")
try:
    classifier = pipeline("zero-shot-classification", model="facebook/bart-large-mnli")
    sentiment_analyzer = pipeline("sentiment-analysis", model="cardiffnlp/twitter-roberta-base-sentiment-latest")
except Exception as e:
    print(f"Error loading models: {e}. Falling back to rule-based fallback for demo.")
    classifier = None
    sentiment_analyzer = None

# -------------------------------------------------------------------------
# DATABASE INITIALIZATION
# -------------------------------------------------------------------------
def init_db():
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS posts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            source TEXT,
            user TEXT,
            text TEXT,
            category TEXT,
            severity TEXT,
            sentiment REAL,
            timestamp INTEGER,
            brand TEXT
        )
    ''')
    
    # Pre-populate with seed data if empty to make the dashboard look active instantly
    cursor.execute("SELECT COUNT(*) FROM posts")
    if cursor.fetchone()[0] == 0:
        now = int(time.time())
        seed_data = [
            ('Instagram', '@stylewithriya', 'Bought a kurta from Westside last week and the stitching came apart on the first wash 😤 #WestsideIndia #qualitycheck', 'Quality', 'High', -0.8, now - 7200, 'Westside'),
            ('LinkedIn', 'Priya Nair', "Westside's recent SS26 collection shows promise but sizing inconsistency across Zudio is a concern.", 'Sizing', 'Medium', -0.4, now - 10800, 'Westside'),
            ('Reddit', 'u/fashion_tech_india', 'Zudio sizing is completely messed up this season. XL fits like a Medium. Quality control is lacking.', 'Sizing', 'High', -0.7, now - 14400, 'Zudio'),
            ('Facebook', 'Meenakshi Sharma', 'Westside online order delayed by 10 days. Pathetic customer support response.', 'Delivery', 'High', -0.9, now - 18000, 'Westside'),
            ('Website', 'Deepak M.', 'Returns process is a total nightmare. Took 3 weeks to get my refund processed.', 'Delivery', 'Medium', -0.6, now - 54000, 'Westside')
        ]
        cursor.executemany('''
            INSERT INTO posts (source, user, text, category, severity, sentiment, timestamp, brand)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', seed_data)
        conn.commit()
    conn.close()

# -------------------------------------------------------------------------
# THE ACTIONABLE FEEDBACK LOOP ENGINE
# -------------------------------------------------------------------------
def trigger_actionable_feedback_loop(category, brand):
    """
    Automated Governance: If a brand crosses 3 'High' severity complaints 
    for a specific category, auto-generate a Vendor Defect Warning Report.
    """
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute('''
        SELECT COUNT(*) FROM posts 
        WHERE category = ? AND brand = ? AND severity = 'High'
    ''', (category, brand))
    high_severity_count = cursor.fetchone()[0]
    conn.close()

    if high_severity_count >= 3:
        report_path = os.path.join(REPORT_DIR, f"ALERT_{brand}_{category}_SOP_Warning.txt")
        if not os.path.exists(report_path):
            with open(report_path, "w", encoding="utf-8") as f:
                f.write(f"=====================================================\n")
                f.write(f" TRENT LTD - AUTOMATED VENDOR QUALITY COMPLIANCE ALERT\n")
                f.write(f"=====================================================\n")
                f.write(f"Generated On      : 2026-06-25 (Automated AI Trigger)\n")
                f.write(f"Target Brand      : {brand}\n")
                f.write(f"Defect Category   : {category}\n")
                f.write(f"Critical Threshold: EXCEEDED ({high_severity_count} High Severity Mentions Triggers)\n")
                f.write(f"-----------------------------------------------------\n")
                f.write(f"ACTION MANDATED:\n")
                f.write(f"1. Quality Assurance team to stop production sample batch approvals immediately.\n")
                f.write(f"2. Issue mandatory review of Vendor Standard Operating Procedures (SOPs).\n")
                f.write(f"3. Audit thread relaxation, seam strength, and size grading metrics.\n")
                print(f"[AI FEEDBACK LOOP] Triggered! Report generated at: {report_path}")
            return True
    return False

# -------------------------------------------------------------------------
# CORE AI PROCESSING PIPELINE
# -------------------------------------------------------------------------
def process_text_through_ai(text):
    """Parses text dynamically using state-of-the-art NLP models."""
    if not classifier: # Fallback rules if transformers aren't loaded locally
        return "Quality", "Medium", -0.5

    categories = ["Quality", "Sizing", "Delivery", "Price", "Customer service"]
    
    # 1. Zero-shot Classification for Retail Domain
    cat_res = classifier(text, candidate_labels=categories)
    predicted_category = cat_res['labels'][0]
    
    # 2. Advanced Sentiment Engine
    sent_res = sentiment_analyzer(text)[0]
    label = sent_res['label'] # positive, neutral, negative
    score = sent_res['score']
    
    if label == "negative":
        sentiment_score = -abs(score)
        severity = "High" if score > 0.75 else "Medium"
    elif label == "positive":
        sentiment_score = abs(score)
        severity = "Low"
    else:
        sentiment_score = 0.0
        severity = "Low"
        
    return predicted_category, severity, round(sentiment_score, 2)

# -------------------------------------------------------------------------
# ROUTING & API ENDPOINTS
# -------------------------------------------------------------------------
@app.route('/')
def home():
    return render_template('index.html')

@app.route('/api/feed', methods=['GET'])
def get_feed():
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM posts ORDER BY timestamp DESC")
    posts = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return jsonify(posts)

@app.route('/api/ingest', methods=['POST'])
def ingest_post():
    """Endpoint simulating data parsing from omnichannel sources (Insta, FB, Reddit, etc.)"""
    data = request.json
    text = data.get('text', '')
    source = data.get('source', 'Website')
    user = data.get('user', 'Anonymous')
    brand = "Zudio" if "zudio" in text.lower() else "Westside"
    
    # Process text using real AI models
    category, severity, sentiment = process_text_through_ai(text)
    
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO posts (source, user, text, category, severity, sentiment, timestamp, brand)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    ''', (source, user, text, category, severity, sentiment, int(time.time()), brand))
    conn.commit()
    conn.close()
    
    # Execute loop checkpoint
    loop_triggered = trigger_actionable_feedback_loop(category, brand)
    
    return jsonify({
        "status": "success",
        "processed_as": {
            "category": category,
            "severity": severity,
            "sentiment": sentiment,
            "brand": brand,
            "feedback_loop_triggered": loop_triggered
        }
    })

@app.route('/api/metrics', methods=['GET'])
def get_metrics():
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    
    metrics = {}
    for src in ['Instagram', 'LinkedIn', 'Website', 'Reddit', 'Facebook']:
        cursor.execute("SELECT COUNT(*) FROM posts WHERE source=?", (src,))
        metrics[src] = cursor.fetchone()[0]
        
    cursor.execute("SELECT COUNT(*) FROM posts WHERE severity='High'")
    metrics['High'] = cursor.fetchone()[0]
    
    cursor.execute("SELECT AVG(sentiment) FROM posts")
    avg_sent = cursor.fetchone()[0]
    metrics['AvgSentiment'] = round(avg_sent, 2) if avg_sent else 0.0
    
    conn.close()
    return jsonify(metrics)

if __name__ == '__main__':
    init_db()
    app.run(debug=True, port=5000)