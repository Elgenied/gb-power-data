"""Execute notebooks using the Python interpreter running this script."""
import asyncio
import json
import os
import sys
import tempfile
from pathlib import Path
import nbformat
from nbclient import NotebookClient

ROOT = Path(__file__).resolve().parents[1]
names = sys.argv[1:] or ["01_data.ipynb", "02_linear_regression.ipynb", "03_robustness_checks.ipynb",
                         "04_annual_and_nonlinear_effects.ipynb"]
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
with tempfile.TemporaryDirectory(prefix="gb-wind-kernel-") as directory:
    spec = Path(directory) / "kernels" / "gb-wind-run"
    spec.mkdir(parents=True)
    (spec / "kernel.json").write_text(json.dumps({
        "argv": [sys.executable, "-m", "ipykernel_launcher", "-f", "{connection_file}"],
        "display_name": "GB wind analysis", "language": "python"}), encoding="utf-8")
    previous = os.environ.get("JUPYTER_PATH")
    os.environ["JUPYTER_PATH"] = directory + (os.pathsep + previous if previous else "")
    for name in names:
        path = ROOT / "notebooks" / name
        notebook = nbformat.read(path, as_version=4)
        client = NotebookClient(notebook, timeout=1200, kernel_name="gb-wind-run",
                                resources={"metadata": {"path": str(ROOT)}})
        client.execute()
        notebook.metadata["kernelspec"] = {
            "display_name": "Python 3", "language": "python", "name": "python3"}
        for cell in notebook.cells:
            cell.metadata.pop("execution", None)
        nbformat.write(notebook, path)
        print(f"Executed {name}", flush=True)
