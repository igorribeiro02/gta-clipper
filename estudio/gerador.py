"""Gera imagens e animações por IA pelo fal.ai (pago por uso, precisa do segredo FAL_KEY).

- Personagem: gera uma "ficha" do boneco uma vez e usa ela de referência em todas
  as cenas, pra ele ter a mesma cara do começo ao fim.
- Cena: imagem 9:16 no estilo do vídeo.
- Animação (opcional por cena): transforma a imagem num clipe curto com movimento.

Os nomes dos modelos podem ser trocados pelos segredos/variáveis abaixo sem mexer no código.
"""
import hashlib
import json
import os
import time
from pathlib import Path

import requests

FILA = "https://queue.fal.run"
MODELO_IMAGEM = os.environ.get("FAL_MODELO_IMAGEM") or "fal-ai/nano-banana"
MODELO_EDICAO = os.environ.get("FAL_MODELO_EDICAO") or "fal-ai/nano-banana/edit"
MODELO_VIDEO = os.environ.get("FAL_MODELO_VIDEO") or "fal-ai/kling-video/v2.5-turbo/pro/image-to-video"
CACHE = Path("state/estudio_cache.json")

gasto_estimado = 0.0
PRECO = {"imagem": 0.04, "video": 0.35}


def disponivel() -> bool:
    return bool(os.environ.get("FAL_KEY"))


def _cab():
    return {"Authorization": f"Key {os.environ['FAL_KEY']}", "Content-Type": "application/json"}


def _cache() -> dict:
    return json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}


def _guardar_cache(chave: str, url: str):
    c = _cache()
    c[chave] = {"url": url, "quando": int(time.time())}
    # guarda só os últimos 400 itens
    c = dict(sorted(c.items(), key=lambda kv: kv[1]["quando"])[-400:])
    CACHE.write_text(json.dumps(c, indent=0), encoding="utf-8")


def _rodar(modelo: str, entrada: dict, espera_max: int = 900) -> dict:
    r = requests.post(f"{FILA}/{modelo}", headers=_cab(), json=entrada, timeout=60)
    if r.status_code >= 400:
        raise RuntimeError(f"fal {modelo} recusou ({r.status_code}): {r.text[:400]}")
    pedido = r.json()
    status_url = pedido.get("status_url") or f"{FILA}/{modelo}/requests/{pedido['request_id']}/status"
    resp_url = pedido.get("response_url") or f"{FILA}/{modelo}/requests/{pedido['request_id']}"
    inicio = time.time()
    while time.time() - inicio < espera_max:
        s = requests.get(status_url, headers=_cab(), timeout=30).json()
        if s.get("status") == "COMPLETED":
            out = requests.get(resp_url, headers=_cab(), timeout=60)
            if out.status_code >= 400:
                raise RuntimeError(f"fal {modelo} falhou: {out.text[:400]}")
            return out.json()
        if s.get("status") in ("FAILED", "ERROR", "CANCELLED"):
            raise RuntimeError(f"fal {modelo} falhou: {json.dumps(s)[:400]}")
        time.sleep(4)
    raise RuntimeError(f"fal {modelo} demorou demais")


def imagem(prompt: str, referencias: list[str] | None = None, proporcao: str = "9:16") -> str:
    """Devolve a URL da imagem gerada (usa cache pra nunca pagar duas vezes a mesma)."""
    global gasto_estimado
    chave = hashlib.sha1(json.dumps([prompt, referencias, proporcao, MODELO_IMAGEM, MODELO_EDICAO]).encode()).hexdigest()
    if chave in _cache():
        return _cache()[chave]["url"]
    if referencias:
        res = _rodar(MODELO_EDICAO, {"prompt": prompt, "image_urls": referencias, "num_images": 1,
                                     "aspect_ratio": proporcao, "output_format": "jpeg"})
    else:
        res = _rodar(MODELO_IMAGEM, {"prompt": prompt, "num_images": 1, "aspect_ratio": proporcao, "output_format": "jpeg"})
    url = res["images"][0]["url"]
    gasto_estimado += PRECO["imagem"]
    _guardar_cache(chave, url)
    return url


def animar(url_imagem: str, prompt: str, duracao: int = 5) -> str:
    global gasto_estimado
    chave = hashlib.sha1(json.dumps([url_imagem, prompt, duracao, MODELO_VIDEO]).encode()).hexdigest()
    if chave in _cache():
        return _cache()[chave]["url"]
    res = _rodar(MODELO_VIDEO, {"prompt": prompt, "image_url": url_imagem, "duration": str(duracao),
                                "aspect_ratio": "9:16"}, espera_max=1200)
    url = (res.get("video") or {}).get("url") or res["videos"][0]["url"]
    gasto_estimado += PRECO["video"]
    _guardar_cache(chave, url)
    return url


def baixar(url: str, destino: str) -> str:
    r = requests.get(url, timeout=120)
    r.raise_for_status()
    Path(destino).write_bytes(r.content)
    return destino
