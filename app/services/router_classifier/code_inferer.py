import os
import json
import torch
import numpy as np
from transformers import AutoTokenizer, AutoModel
from app.core.config import settings
from app.core.logging import get_logger, init_logging

init_logging()
log = get_logger("app.services.router_classifier.code_inferer")

WEIGHTS_PATH = settings.CODE_ROUTER_CENTROIDS
MODEL_ID = settings.RAG_EMBEDDING_MODEL

_tok = None
_mdl = None
_codes = None
_C = None

_device = torch.device("cuda" if torch.cuda.is_available() else "cpu")


def _l2_normalize(x, eps=1e-12):
    return x / (x.norm(dim=-1, keepdim=True) + eps)


def _ensure_loaded():
    global _tok, _mdl, _codes, _C
    if _tok is not None and _mdl is not None and _codes is not None and _C is not None:
        return

    if not os.path.isfile(WEIGHTS_PATH):
        raise FileNotFoundError(f"Router weights not found: {WEIGHTS_PATH}")

    try:
        obj = torch.load(WEIGHTS_PATH, map_location="cpu", weights_only=True)  # torch>=2.5
    except TypeError:
        obj = torch.load(WEIGHTS_PATH, map_location="cpu")

    codes = obj.get("codes")
    centroids = obj.get("centroids")
    if codes is None or centroids is None:
        raise ValueError("best.pt must contain 'codes' and 'centroids' keys")

    if isinstance(centroids, np.ndarray):
        centroids = torch.from_numpy(centroids)

    centroids = centroids.float()
    centroids = _l2_normalize(centroids)

    tok = AutoTokenizer.from_pretrained(MODEL_ID, use_fast=True, trust_remote_code=False)
    mdl = AutoModel.from_pretrained(
        MODEL_ID,
        use_safetensors=True,
        trust_remote_code=False,
        torch_dtype=torch.float16 if _device.type == "cuda" else torch.float32,
    ).to(_device)
    mdl.eval()

    _tok = tok
    _mdl = mdl
    _codes = list(codes)
    _C = centroids.to(_device, non_blocking=True)

    log.info("code_inferer loaded %s | codes=%d | device=%s",
             os.path.basename(WEIGHTS_PATH), len(_codes), _device.type)


@torch.no_grad()
def _embed(text):
    _ensure_loaded()
    t = (text or "").strip()
    if not t:
        return None
    prompt = f"Represent this sentence for searching relevant passages: {t}"
    enc = _tok([prompt], padding=True, truncation=True, max_length=512, return_tensors="pt")
    enc = {k: v.to(_device) for k, v in enc.items()}
    with torch.amp.autocast(device_type="cuda", enabled=(_device.type == "cuda")):
        out = _mdl(**enc)
        cls = out.last_hidden_state[:, 0]
    v = _l2_normalize(cls.float())
    return v


def route_one(text, topk=3, min_score=0.0, exclude_codes=None):
    _ensure_loaded()
    q = _embed(text)
    if q is None:
        return []

    sims = (q @ _C.t()).squeeze(0)

    if exclude_codes:
        mask = torch.ones(len(_codes), dtype=torch.bool, device=sims.device)
        ex = set(exclude_codes)
        for i, c in enumerate(_codes):
            if c in ex:
                mask[i] = False
        sims = torch.where(mask, sims, torch.tensor(float("-inf"), device=sims.device))

    k = int(max(1, min(topk, sims.numel())))
    vals, idx = torch.topk(sims, k=k)

    out = []
    for j, i in enumerate(idx.tolist()):
        s = float(vals[j])
        if np.isfinite(s) and s >= float(min_score):
            out.append((_codes[i], s))
    return out


def route_batch(texts, topk=3, min_score=0.0, exclude_codes=None):
    results = []
    for t in texts or []:
        results.append(route_one(t, topk=topk, min_score=min_score, exclude_codes=exclude_codes))
    return results


def flatten_codes(results):
    out = []
    for lst in results or []:
        for code, _ in lst:
            out.append(code)
    return out


def unify_codes(results, topn=3):
    freq = {}
    best_score = {}
    for lst in results or []:
        for code, score in lst:
            freq[code] = freq.get(code, 0) + 1
            if code not in best_score or score > best_score[code]:
                best_score[code] = score
    if not freq:
        return []
    items = list(freq.items())
    items.sort(key=lambda x: (x[1], best_score.get(x[0], 0.0)), reverse=True)
    return [code for code, _ in items[:max(1, int(topn))]]


def route_from_texts(texts, topk=3, min_score=0.0, exclude_codes=None):
    texts = [t.strip() for t in (texts or []) if isinstance(t, str) and t.strip()]
    if not texts:
        return []

    results = route_batch(texts, topk=3, min_score=min_score, exclude_codes=exclude_codes)
    picked = unify_codes(results, topn=topk)
    try:
        log.info("code_infer.route %s",
                 json.dumps({
                     "texts": texts,
                     "raw": [[(c, round(s, 4)) for c, s in lst] for lst in results],
                     "picked": picked
                 }, ensure_ascii=False))
    except Exception:
        pass
    best_score = {}
    for lst in results:
        for c, s in lst:
            if c not in best_score or s > best_score[c]:
                best_score[c] = s
    return [(c, float(best_score.get(c, 0.0))) for c in picked]
