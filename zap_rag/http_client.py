"""OpenAI-compatible embeddings + chat for MCP retrieval."""

from __future__ import annotations

import json
from typing import Any

import httpx

from .config import ZapRagConfig


class OpenAiCompatibleClient:
    def __init__(self, cfg: ZapRagConfig) -> None:
        self.cfg = cfg
        self._client = httpx.Client(timeout=cfg.timeout_seconds)

    def close(self) -> None:
        self._client.close()

    def embed(self, texts: list[str]) -> list[list[float]]:
        url = f"{self.cfg.embedding_base_url}/embeddings"
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.cfg.embedding_api_key}",
        }
        body = {"model": self.cfg.embedding_model, "input": texts}
        r = self._client.post(url, headers=headers, json=body)
        r.raise_for_status()
        data = r.json()
        items = data.get("data") or []
        # sort by index if present
        items = sorted(items, key=lambda x: x.get("index", 0))
        out: list[list[float]] = []
        for it in items:
            emb = it.get("embedding")
            if not emb:
                raise RuntimeError("embedding response missing vector")
            out.append([float(x) for x in emb])
        if len(out) != len(texts):
            raise RuntimeError(f"expected {len(texts)} embeddings, got {len(out)}")
        return out

    def chat(self, system: str, user: str) -> str:
        url = f"{self.cfg.chat_base_url}/chat/completions"
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.cfg.chat_api_key}",
        }
        body: dict[str, Any] = {
            "model": self.cfg.chat_model,
            "temperature": 0,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }
        r = self._client.post(url, headers=headers, json=body)
        r.raise_for_status()
        data = r.json()
        choices = data.get("choices") or []
        if not choices:
            return ""
        msg = choices[0].get("message") or {}
        return str(msg.get("content") or "")
