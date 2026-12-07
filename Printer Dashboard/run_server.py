from flask import Flask, jsonify, render_template, request
from log_parser import parse_topaccess_csv
from printer_monitor import scan_all_printers

app = Flask(__name__)


@app.route("/")
def index():
    return render_template("dashboard.html")


@app.route("/log-analyzer")
def log_analyzer():
    return render_template("log_analyzer.html")


@app.route("/api/status")
def api_status():
    return jsonify(scan_all_printers())


@app.route("/api/parse-log", methods=["POST"])
def api_parse_log():
    uploaded = request.files.get("file")
    if not uploaded or not uploaded.filename:
        return jsonify({"error": "Please select a CSV file."}), 400

    raw = uploaded.read()
    if not raw:
        return jsonify({"error": "Uploaded CSV file is empty."}), 400

    return jsonify(parse_topaccess_csv(raw))


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)
