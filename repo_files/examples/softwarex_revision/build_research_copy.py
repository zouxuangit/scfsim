"""Extract the tagged archive and add two overridable draw points."""
import argparse
import difflib
import hashlib
from pathlib import Path
import zipfile

ARCHIVE_SHA256 = "df100f7b3f63908c10af3ad357d56db4d7e637d2f125b17f36a25feba79b3edf"
REPLACEMENTS = (
    (
        "    def _place_orders(self, t: int) -> Dict[str, float]:\n",
        "    def _draw_demand(self, t: int, sigma: float) -> float:\n"
        "        return float(self.rng.normal(0.0, sigma))\n\n"
        "    def _draw_liquidity(self, t: int, name: str) -> float:\n"
        "        return float(self.rng.random())\n\n"
        "    def _place_orders(self, t: int) -> Dict[str, float]:\n",
    ),
    (
        "np.exp(self.rng.normal(0.0, sc.demand_sigma))",
        "np.exp(self._draw_demand(t, sc.demand_sigma))",
    ),
    (
        "self.rng.random() < shk.liquidity_shock_prob",
        "self._draw_liquidity(t, firm.name) < shk.liquidity_shock_prob",
    ),
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_zip", type=Path)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--diff", type=Path)
    args = parser.parse_args()
    if hashlib.sha256(args.source_zip.read_bytes()).hexdigest() != ARCHIVE_SHA256:
        raise ValueError("Unexpected GitHub archive SHA-256")
    args.directory.mkdir(exist_ok=False, parents=True)
    with zipfile.ZipFile(args.source_zip) as archive:
        archive.extractall(args.directory)
    engine = args.directory / "scfsim-0.17.0" / "scfsim" / "simulation.py"
    before = engine.read_text(encoding="utf-8")
    after = before
    for old, new in REPLACEMENTS:
        if after.count(old) != 1:
            raise ValueError(f"Ambiguous patch context {old!r}")
        after = after.replace(old, new)
    engine.write_text(after, encoding="utf-8")
    if args.diff:
        delta = difflib.unified_diff(
            before.splitlines(keepends=True), after.splitlines(keepends=True),
            "a/scfsim/simulation.py", "b/scfsim/simulation.py",
        )
        args.diff.write_text("".join(delta), encoding="utf-8")


if __name__ == "__main__":
    main()
