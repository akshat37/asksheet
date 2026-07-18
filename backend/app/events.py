"""NDJSON event contract shared by the streaming agent and the frontend.

Each event is a single JSON object on its own line. Event types:
  - log     {"type":"log","message":str}
  - code    {"type":"code","code":str}          # generated Python
  - result  {"type":"result","format":"plotly"|"image","data":...}
  - answer  {"type":"answer","text":str}         # plain Q&A, no chart generated
  - insight {"type":"insight","text":str}        # narrative insight after a chart
  - error   {"type":"error","message":str}
  - done    {"type":"done"}
"""
from __future__ import annotations

import json
from typing import Any


def _line(obj: dict[str, Any]) -> str:
    return json.dumps(obj, ensure_ascii=False) + "\n"


def log(message: str) -> str:
    return _line({"type": "log", "message": message})


def code(source: str) -> str:
    return _line({"type": "code", "code": source})


def result_plotly(figure_json: str) -> str:
    # figure_json is already a JSON string from fig.to_json(); embed as parsed.
    return _line({"type": "result", "format": "plotly", "data": json.loads(figure_json)})


def result_image(data_uri: str) -> str:
    return _line({"type": "result", "format": "image", "data": data_uri})


def answer(text: str) -> str:
    return _line({"type": "answer", "text": text})


def insight(text: str) -> str:
    return _line({"type": "insight", "text": text})


def error(message: str) -> str:
    return _line({"type": "error", "message": message})


def done() -> str:
    return _line({"type": "done"})
