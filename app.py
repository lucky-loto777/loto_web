import os
from flask import Flask, render_template, request, redirect, url_for, flash
from loto_core import run_analysis

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "loto-analyzer-secret")

DATA_DIR = os.path.join(os.path.dirname(__file__), "data")
os.makedirs(DATA_DIR, exist_ok=True)

def get_results():
    results = {}
    for lt in [6, 7]:
        fp = os.path.join(DATA_DIR, f"loto{lt}.csv")
        if os.path.exists(fp):
            try:
                results[lt] = run_analysis(fp, lt)
            except Exception as e:
                results[lt] = {"error": str(e)}
        else:
            results[lt] = {"error": None}  # ファイル未アップロード
    return results

@app.route("/")
def index():
    results = get_results()
    return render_template("index.html", results=results)

@app.route("/upload/<int:lt>", methods=["POST"])
def upload(lt):
    if lt not in [6, 7]:
        return redirect(url_for("index"))
    f = request.files.get("file")
    if not f or f.filename == "":
        flash(f"ファイルを選択してください")
        return redirect(url_for("index"))
    save_path = os.path.join(DATA_DIR, f"loto{lt}.csv")
    f.save(save_path)
    flash(f"ロト{lt}データをアップロードしました")
    return redirect(url_for("index"))

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)
