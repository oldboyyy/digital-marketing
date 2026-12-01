"""Wrap the MVP fragment in a full HTML document so it opens straight from disk."""
from pathlib import Path
p = Path(__file__).resolve().parents[1] / "mvp"
body = (p / "birge.html").read_text()
(p / "index.html").write_text('<!doctype html><html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"><style>[hidden]{display:none!important}</style></head><body>' + body + '</body></html>')
