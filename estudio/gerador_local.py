"""Gerador de imagens 100% grátis, rodando no próprio GitHub Actions (sem conta, sem chave).

Usa o SD-Turbo (Stability AI), que gera uma imagem em 1–2 passos, rápido o bastante
pra processador comum. Sai em 576x768 (formato mais alto duplica os bonecos) e é ampliado pra caber no vídeo.
Se existir o segredo POLLINATIONS_KEY (conta grátis), usa o Pollinations, que tem mais qualidade.
"""
import os
import time
from urllib.parse import quote

import requests
from PIL import Image, ImageFilter

MODELO = os.environ.get("MODELO_LOCAL") or "stabilityai/sd-turbo"
_pipe = None


def _carregar():
    global _pipe
    if _pipe is None:
        import torch
        from diffusers import AutoPipelineForText2Image
        torch.set_num_threads(os.cpu_count() or 4)
        _pipe = AutoPipelineForText2Image.from_pretrained(MODELO, torch_dtype=torch.float32)
        _pipe.set_progress_bar_config(disable=True)
    return _pipe


def _local(prompt: str, destino: str, semente: int) -> str:
    import torch
    pipe = _carregar()
    g = torch.Generator("cpu").manual_seed(semente)
    t0 = time.time()
    im = pipe(prompt=prompt, num_inference_steps=2, guidance_scale=0.0, width=576, height=768, generator=g).images[0]
    im = im.resize((1152, 1536), Image.LANCZOS).filter(ImageFilter.UnsharpMask(radius=2, percent=90, threshold=2))
    im.save(destino, quality=93)
    print(f"     imagem local em {time.time() - t0:.0f}s")
    return destino


def _pollinations(prompt: str, destino: str, semente: int) -> str | None:
    chave = os.environ.get("POLLINATIONS_KEY")
    if not chave:
        return None
    url = f"https://gen.pollinations.ai/image/{quote(prompt)}?model=flux&width=864&height=1536&seed={semente}&nologo=true"
    for tentativa in range(3):
        try:
            r = requests.get(url, headers={"Authorization": f"Bearer {chave}"}, timeout=180)
            if r.status_code == 200 and r.headers.get("content-type", "").startswith("image"):
                open(destino, "wb").write(r.content)
                return destino
            print(f"     pollinations {r.status_code}: {r.text[:120]}")
        except Exception as e:
            print(f"     pollinations falhou: {e}")
        time.sleep(10 * (tentativa + 1))
    return None


def imagem(prompt: str, destino: str, semente: int = 0) -> str:
    return _pollinations(prompt, destino, semente) or _local(prompt, destino, semente)
