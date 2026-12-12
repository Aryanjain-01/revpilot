"""Build the standalone demo into a new, empty directory."""
import json
import os
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile, ZIP_DEFLATED

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from agents.demo_analysis import run_demo_analysis
from backend.app.main import overview
from tools.financial_dashboard import dashboard
from tools.home_intelligence import briefing

dest = Path(sys.argv[1]).resolve()
if dest.exists() and any(dest.iterdir()):
    raise SystemExit("Choose an empty output directory.")
subprocess.run(["npm", "run", "build", "--", "--base=./", "--outDir", str(dest)],
               cwd=root / "frontend", env={**os.environ, "VITE_HOSTED_DEMO": "true"}, check=True)
(dest / ".nojekyll").touch()
summary = overview()
(dest / "overview.json").write_text(json.dumps({**summary, "mode": "demo"}))
years = {int(row["month"][:4]) - (int(row["month"][5:]) < 4) for row in summary["monthly"]}
for year in sorted(years):
    for quarter in range(5):
        (dest / f"intelligence-{year}-{quarter}.json").write_text(briefing("retail-demo", year, quarter).model_dump_json())
        (dest / f"dashboard-{year}-{quarter}.json").write_text(dashboard(year, quarter).model_dump_json())
(dest / "dashboard-years.json").write_text(json.dumps(sorted(years)))
questions = [
    "What was total revenue?",
    "How did revenue change between September and October 2023?",
    "Which products had the most stockout days?",
]
(dest / "examples.json").write_text(json.dumps({q: run_demo_analysis(q) for q in questions}))
with ZipFile(dest / "analysis.zip", "w", ZIP_DEFLATED) as archive:
    for path in ["agents/demo_analysis.py", "agents/__init__.py", "tools/__init__.py",
                 "tools/data_loader.py", "tools/currency.py", *["tools/" + name + "_tools.py" for name in
                 ("product", "returns", "customer", "sales", "inventory")],
                 *["data/raw/" + name + ".csv" for name in ("sales","returns","products","customers","inventory")]]:
        archive.write(root / path, path)
