"""Load named solver definitions from Mar Reguant's published notebooks at run time."""
import ast
import hashlib
import json
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "raw" / "course"
COURSE = "https://mreguant.github.io/em-course/materials/"
PINS = json.loads(Path(__file__).with_name("course_solver_hashes.json").read_text(encoding="utf-8"))


def network_changes(source):
    """Permit one tax per zone and preserve zero-based dispatch output indexing."""
    edits = [
        ("tax: float = 17.0", "tax=17.0"),
        ('    p0 = d["a"] / d["b"]',
         '    tax_by_zone = np.broadcast_to(np.asarray(tax, dtype=float), (R,))\n    p0 = d["a"] / d["b"]'),
        ('d["er"][r, i] * tax for', 'd["er"][r, i] * tax_by_zone[r] for'),
        ("q[r - 1, i - 1] = value", "q[r, i] = value"),
        ("# CA = region 0 (swing node)", "# England and Wales = region 0 (reference node)"),
    ]
    for old, new in edits:
        if source.count(old) != 1:
            raise ValueError(f"Unable to apply network edit: {old}")
        source = source.replace(old, new)
    return source


def load_solvers(practical, namespace):
    """Check every selected solver cell against its reference hash before loading."""
    cells = PINS[str(practical)]
    day = 2 if practical < 5 else 3
    url = COURSE + f"day{day}/practicum{practical}.ipynb"
    path = CACHE / f"practicum{practical}.ipynb"

    if path.exists():
        body = path.read_bytes()
    else:
        response = requests.get(url, timeout=60)
        response.raise_for_status()
        body = response.content

    book = json.loads(body)
    definitions = []
    for index, spec in cells.items():
        cell = book["cells"][int(index)]
        source = "".join(cell["source"]).strip()
        digest = hashlib.sha256(source.encode("utf-8")).hexdigest()
        if cell["cell_type"] != "code" or digest != spec["sha256"]:
            raise ValueError(
                f"Practical {practical}, cell {index} differs from the version used in the analysis. "
                f"See {url} and compare with the saved outputs."
            )
        tree = ast.parse(source)
        if len(tree.body) != 1 or not isinstance(tree.body[0], ast.FunctionDef) or tree.body[0].name != spec["name"]:
            raise ValueError(f"Unexpected function in Practical {practical}, cell {index}")
        if practical == 6:
            source = network_changes(source)
        definitions.append(compile(source, f"{url}#cell-{index}", "exec"))

    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(body)
    for definition in definitions:
        exec(definition, namespace)
