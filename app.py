import os
import io
import base64
import statistics
from datetime import datetime
from flask import Flask, request, redirect, render_template, url_for
from sqlalchemy import create_engine, MetaData, Table, Column, Integer, Float, DateTime
from sqlalchemy.sql import func
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

app = Flask(__name__)

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
default_sqlite = f"sqlite:///{os.path.join(BASE_DIR, 'data', 'scores.db')}"
DATABASE_URL = os.environ.get("DATABASE_URL", default_sqlite)

connect_args = {}
if DATABASE_URL.startswith("sqlite"):
    connect_args = {"check_same_thread": False}

engine = create_engine(DATABASE_URL, connect_args=connect_args, future=True)
metadata = MetaData()

scores = Table(
    "scores",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("score", Float, nullable=False),
    Column("created_at", DateTime, server_default=func.now())
)

metadata.create_all(engine)


def get_all_scores():
    with engine.connect() as conn:
        res = conn.execute(scores.select().order_by(scores.c.id))
        rows = res.fetchall()
        return [float(r["score"]) for r in rows]


@app.route("/", methods=["GET", "POST"])
def index():
    if request.method == "POST":
        raw = request.form.get("score", "").strip()
        try:
            value = float(raw)
        except Exception:
            return redirect(url_for("index"))
        with engine.begin() as conn:
            conn.execute(scores.insert().values(score=value))
        return redirect(url_for("index"))

    data = get_all_scores()
    n = len(data)
    stats = None
    plot_b64 = None

    if n > 0:
        mean = statistics.mean(data)
        median = statistics.median(data)
        q = statistics.quantiles(data, n=4)
        p25 = q[0]
        p50 = q[1]
        p75 = q[2]
        minimum = min(data)
        maximum = max(data)
        stddev = statistics.pstdev(data)

        stats = {
            "count": n,
            "mean": round(mean, 2),
            "median": round(median, 2),
            "p25": round(p25, 2),
            "p75": round(p75, 2),
            "min": round(minimum, 2),
            "max": round(maximum, 2),
            "stddev": round(stddev, 2)
        }

        fig, ax = plt.subplots(figsize=(6, 3.5))
        ax.hist(data, bins=20, edgecolor="black")
        ax.set_title("IRT スコア分布")
        ax.set_xlabel("Score")
        ax.set_ylabel("Frequency")
        fig.tight_layout()

        buf = io.BytesIO()
        fig.savefig(buf, format="png")
        plt.close(fig)
        buf.seek(0)
        plot_b64 = base64.b64encode(buf.read()).decode("ascii")

    return render_template("index.html", stats=stats, plot_b64=plot_b64)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    data_dir = os.path.join(BASE_DIR, "data")
    os.makedirs(data_dir, exist_ok=True)
    app.run(host="0.0.0.0", port=port, debug=True)
