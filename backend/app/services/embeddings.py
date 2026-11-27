"""Embedding providers.

* ``local``  – deterministic feature-hashing embedder (no downloads, no API key). It combines word/bigram
  features with canonical-skill, skill-family and role-concept features, so related terms ("k8s" and
  "Kubernetes", "React" and "Vue") land close together. It is lexical-semantic, NOT a neural model.
* ``openai`` – any OpenAI-compatible /embeddings endpoint (true neural embeddings). Requires an API key.

Vectors are always L2-normalised and have ``settings.embedding_dim`` dimensions.
"""
import math
import re
import zlib
from functools import lru_cache

import httpx
import numpy as np

from ..config import settings
from .taxonomy import ROLES, extract_skills, family_of

STOP = set("""a an and are as at be by for from has have in is it its of on or that the this to was were will with we you your our
their they them he she not but if then so such than too very can could should would may might must about into over under more most
other some any all each per via etc using use used work working team role company job position candidate looking join make help
experience years year strong ability skills skill including include etc able within across new""".split())
TOKEN_RE = re.compile(r"[a-z][a-z0-9+#.\-]{1,}")


def _stem(t: str) -> str:
    t = t.strip(".-")
    if len(t) > 5 and t.endswith("ies"):
        return t[:-3] + "y"
    if len(t) > 6 and t.endswith("ing"):
        return t[:-3]
    if len(t) > 5 and t.endswith("ed"):
        return t[:-2]
    if len(t) > 4 and t.endswith("s") and not t.endswith("ss"):
        return t[:-1]
    return t


def tokenize(text: str) -> list[str]:
    return [_stem(t) for t in TOKEN_RE.findall(text.lower()) if t not in STOP]


def _h(feature: str, dim: int) -> tuple[int, float]:
    b = feature.encode()
    return zlib.crc32(b) % dim, 1.0 if (zlib.crc32(b, 0x9E3779B9) & 1) else -1.0


class LocalHashEmbedder:
    name = "local-hash-v1"

    def __init__(self, dim: int):
        self.dim = dim

    def features(self, text: str) -> dict[str, float]:
        feats: dict[str, float] = {}
        toks = tokenize(text)
        counts: dict[str, int] = {}
        for t in toks:
            counts[t] = counts.get(t, 0) + 1
        for t, c in counts.items():
            feats["w:" + t] = 1.0 + math.log(c)
        bg: dict[str, int] = {}
        for a, b in zip(toks, toks[1:]):
            bg[a + "_" + b] = bg.get(a + "_" + b, 0) + 1
        for k, c in bg.items():
            feats["b:" + k] = 0.6 * (1.0 + math.log(c))
        sk = extract_skills(text)
        for name, c in sk.items():
            feats["s:" + name] = feats.get("s:" + name, 0) + 3.0 * (1.0 + math.log(c))
            fam = family_of(name)
            if fam:
                feats["f:" + fam] = feats.get("f:" + fam, 0) + 1.6
        low = text.lower()
        for r in ROLES.values():
            if any(a in low for a in (r.name.lower(), *r.aliases)):
                feats["r:" + r.name] = feats.get("r:" + r.name, 0) + 2.5
                for s in r.core:  # role ontology: a "Data Scientist" title implies its core skills
                    feats["f:" + (family_of(s) or s)] = feats.get("f:" + (family_of(s) or s), 0) + 0.4
        return feats

    def embed_one(self, text: str) -> list[float]:
        v = np.zeros(self.dim, dtype=np.float64)
        for f, w in self.features(text).items():
            i, sgn = _h(f, self.dim)
            v[i] += sgn * w
        n = np.linalg.norm(v)
        if n > 0:
            v /= n
        return v.round(6).tolist()

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [self.embed_one(t) for t in texts]


class OpenAIEmbedder:
    def __init__(self, dim: int, client: httpx.Client | None = None):
        self.dim = dim
        self.name = f"openai:{settings.openai_embedding_model}:{dim}"
        self._client = client

    def embed(self, texts: list[str]) -> list[list[float]]:
        if not settings.openai_api_key and self._client is None:
            raise RuntimeError("OPENAI_API_KEY is not set but EMBEDDING_PROVIDER=openai.")
        client = self._client or httpx.Client(timeout=60)
        out: list[list[float]] = []
        for i in range(0, len(texts), 64):
            batch = [t[:8000] for t in texts[i:i + 64]]
            r = client.post(
                settings.openai_base_url.rstrip("/") + "/embeddings",
                headers={"Authorization": f"Bearer {settings.openai_api_key}"},
                json={"model": settings.openai_embedding_model, "input": batch, "dimensions": self.dim},
            )
            r.raise_for_status()
            data = sorted(r.json()["data"], key=lambda d: d["index"])
            for d in data:
                v = np.asarray(d["embedding"], dtype=np.float64)
                if v.shape[0] != self.dim:
                    raise RuntimeError(f"Embedding dimension {v.shape[0]} != EMBEDDING_DIM {self.dim}")
                v /= (np.linalg.norm(v) or 1.0)
                out.append(v.round(6).tolist())
        return out

    def embed_one(self, text: str) -> list[float]:
        return self.embed([text])[0]


@lru_cache
def get_embedder():
    if settings.embedding_provider == "openai":
        return OpenAIEmbedder(settings.embedding_dim)
    return LocalHashEmbedder(settings.embedding_dim)


def cosine(a, b) -> float:
    a, b = np.asarray(a, dtype=np.float64), np.asarray(b, dtype=np.float64)
    d = np.linalg.norm(a) * np.linalg.norm(b)
    return float(a @ b / d) if d else 0.0
