"""Sample target service for OpenCode implementation demos."""

from __future__ import annotations

from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI(title="Sample Service", version="0.1.0")

_ITEMS: list[dict[str, str | int]] = [
    {"id": 1, "name": "alpha"},
    {"id": 2, "name": "beta"},
]


class ItemCreate(BaseModel):
    name: str


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/items")
def list_items() -> dict[str, list[dict[str, str | int]]]:
    return {"items": _ITEMS}


@app.post("/items", status_code=201)
def create_item(payload: ItemCreate) -> dict[str, str | int]:
    new_item = {"id": len(_ITEMS) + 1, "name": payload.name}
    _ITEMS.append(new_item)
    return new_item
