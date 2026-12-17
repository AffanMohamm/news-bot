from flask import Flask, jsonify

app = Flask(__name__)

@app.route("/")
def home():
    return jsonify({"status": "ok", "message": "NewsExportImport Flask app is live"})

@app.route("/health")
def health():
    return jsonify({"status": "healthy"})
