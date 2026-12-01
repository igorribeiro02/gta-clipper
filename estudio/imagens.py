"""Imagens livres para os vídeos (nada protegido por direitos autorais).

Ordem de busca:
1. Pexels (se existir o segredo PEXELS_API_KEY): fotos boas, uso livre, sem crédito obrigatório.
2. Openverse: só licenças CC0, domínio público e CC BY (permitem uso comercial e edição).
3. Wikimedia Commons: mesmas licenças.
Os créditos exigidos pela licença vão para a descrição do post.
"""
import hashlib
import html
import os
import re
from pathlib import Path

import requests
from PIL import Image

UA = {"User-Agent": "gta-clipper-estudio/1.0 (https://github.com/igorribeiro02/gta-clipper)"}
LICENCAS_OK = re.compile(r"^(cc0|pdm|public domain|cc by \d|cc-by-\d|by)", re.I)


def _pexels(q: str) -> list[dict]:
    chave = os.environ.get("PEXELS_API_KEY")
    if not chave:
        return []
    r = requests.get("https://api.pexels.com/v1/search", params={"query": q, "orientation": "portrait", "per_page": 12},
                     headers={"Authorization": chave, **UA}, timeout=20)
    r.raise_for_status()
    return [{"url": p["src"]["large2x"], "credito": None} for p in r.json().get("photos", [])]


def _openverse(q: str) -> list[dict]:
    r = requests.get("https://api.openverse.org/v1/images/",
                     params={"q": q, "license": "cc0,pdm,by", "page_size": 20, "mature": "false", "size": "large"},
                     headers=UA, timeout=25)
    r.raise_for_status()
    out = []
    for it in r.json().get("results", []):
        lic = f"CC {it.get('license', '').upper()} {it.get('license_version') or ''}".strip()
        if it.get("license") in ("cc0", "pdm"):
            cred = None
        else:
            cred = f"{it.get('creator') or 'autor desconhecido'} ({lic}, via {it.get('source', 'Openverse')})"
        out.append({"url": it["url"], "credito": cred, "w": it.get("width") or 0})
    return out


def _wikimedia(q: str) -> list[dict]:
    r = requests.get("https://commons.wikimedia.org/w/api.php", params={
        "action": "query", "format": "json", "generator": "search", "gsrnamespace": 6, "gsrlimit": 20,
        "gsrsearch": f"filetype:bitmap {q}", "prop": "imageinfo", "iiprop": "url|extmetadata|size", "iiurlwidth": 1400,
    }, headers=UA, timeout=25)
    r.raise_for_status()
    out = []
    for pg in (r.json().get("query", {}).get("pages") or {}).values():
        info = (pg.get("imageinfo") or [{}])[0]
        meta = info.get("extmetadata", {})
        lic = (meta.get("LicenseShortName", {}).get("value") or "").strip()
        if not LICENCAS_OK.match(lic) or "sa" in lic.lower().split():
            continue
        if "-sa" in lic.lower() or " sa " in f" {lic.lower()} ":
            continue
        autor = re.sub("<[^>]+>", "", html.unescape(meta.get("Artist", {}).get("value") or "")).strip()
        cred = None if lic.lower().startswith(("public", "cc0", "pd")) else f"{autor or 'autor desconhecido'} ({lic}, via Wikimedia Commons)"
        out.append({"url": info.get("thumburl") or info.get("url"), "credito": cred, "w": info.get("width") or 0})
    return out


def baixar(url: str, pasta: str) -> str | None:
    nome = Path(pasta) / (hashlib.md5(url.encode()).hexdigest()[:12] + ".jpg")
    if nome.exists():
        return str(nome)
    try:
        r = requests.get(url, headers=UA, timeout=40)
        r.raise_for_status()
        tmp = nome.with_suffix(".tmp")
        tmp.write_bytes(r.content)
        with Image.open(tmp) as im:
            if min(im.size) < 500:
                tmp.unlink()
                return None
            im.convert("RGB").save(nome, quality=92)
        tmp.unlink()
        return str(nome)
    except Exception as e:
        print(f"    imagem falhou ({url[:80]}): {e}")
        return None


ESTILO_IA = ", vertical composition, cinematic lighting, highly detailed, sharp focus, no text, no watermark"


def gerar_ia(prompt: str, pasta: str, semente: int = 0) -> str | None:
    """Gera a imagem da cena por IA (Pollinations, grátis e sem chave)."""
    from urllib.parse import quote
    url = (f"https://image.pollinations.ai/prompt/{quote(prompt + ESTILO_IA)}"
           f"?width=1024&height=1280&model=flux&nologo=true&safe=true&seed={semente}")
    for tentativa in range(3):
        arq = baixar(url, pasta)
        if arq:
            return arq
        import time
        time.sleep(8 * (tentativa + 1))
    return None


def buscar(q: str, pasta: str, usadas: set) -> dict | None:
    """Acha e baixa uma imagem livre para o termo (em inglês dá mais resultado)."""
    for fonte in (_pexels, _openverse, _wikimedia):
        try:
            cands = fonte(q)
        except Exception as e:
            print(f"    {fonte.__name__} falhou para '{q}': {e}")
            continue
        for c in cands:
            if not c.get("url") or c["url"] in usadas:
                continue
            arq = baixar(c["url"], pasta)
            if arq:
                usadas.add(c["url"])
                return {"arquivo": arq, "credito": c.get("credito"), "url": c["url"]}
    return None


def do_produto(link: str) -> list[str]:
    """Tenta pegar as fotos oficiais do anúncio (og:image e dados estruturados)."""
    try:
        r = requests.get(link, headers={**UA, "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/130 Safari/537.36",
                                        "Accept-Language": "pt-BR"}, timeout=30, allow_redirects=True)
        txt = r.text
    except Exception as e:
        print(f"    não abri o link do produto: {e}")
        return []
    urls = re.findall(r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)', txt)
    urls += re.findall(r'"image"\s*:\s*"(https?://[^"]+)"', txt)
    urls += re.findall(r'"image"\s*:\s*\[\s*"(https?://[^"]+)"', txt)
    vistos, out = set(), []
    for u in urls:
        u = html.unescape(u).replace("\\/", "/")
        if u not in vistos:
            vistos.add(u)
            out.append(u)
    return out[:6]
