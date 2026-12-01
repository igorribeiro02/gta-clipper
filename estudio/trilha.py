"""Som do vídeo: efeitos sonoros feitos por código (whoosh nos cortes, "pop" nos rótulos)
e música de fundo livre (CC0/CC BY do Openverse) ou um arquivo em estudio/musicas/."""
import random
import wave
from pathlib import Path

import numpy as np
import requests

TAXA = 44100
UA = {"User-Agent": "gta-clipper-estudio/1.0 (https://github.com/igorribeiro02/gta-clipper)"}


def _whoosh(dur=0.32):
    n = int(TAXA * dur)
    ruido = np.random.default_rng(7).standard_normal(n)
    # filtro passa-baixa que abre e fecha = varrida de ar
    env = np.sin(np.linspace(0, np.pi, n)) ** 2
    suave = np.convolve(ruido, np.ones(18) / 18, mode="same")
    return (suave * env * 0.55).astype(np.float32)


def _pop(dur=0.09):
    t = np.linspace(0, dur, int(TAXA * dur), endpoint=False)
    freq = np.linspace(900, 420, t.size)
    return (np.sin(2 * np.pi * np.cumsum(freq) / TAXA) * np.exp(-t * 38) * 0.6).astype(np.float32)


def efeitos(total: float, cortes: list[float], pops: list[float], destino: str) -> str:
    pista = np.zeros(int(TAXA * (total + 1)), dtype=np.float32)
    w, p = _whoosh(), _pop()
    for t in cortes:
        i = max(int((t - 0.16) * TAXA), 0)
        seg = pista[i:i + w.size]
        seg += w[:seg.size]
    for t in pops:
        i = int(t * TAXA)
        seg = pista[i:i + p.size]
        seg += p[:seg.size]
    pista = np.clip(pista, -1, 1)
    with wave.open(destino, "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(TAXA)
        f.writeframes((pista * 32767).astype(np.int16).tobytes())
    return destino


def musica(pasta: str, busca: str = "upbeat electronic loop") -> tuple[str | None, str | None]:
    """Devolve (arquivo, crédito). Prefere músicas próprias em estudio/musicas/."""
    locais = sorted(Path("estudio/musicas").glob("*.mp3")) if Path("estudio/musicas").exists() else []
    if locais:
        return str(random.choice(locais)), None
    try:
        r = requests.get("https://api.openverse.org/v1/audio/", headers=UA, timeout=25, params={
            "q": busca, "license": "cc0,by", "category": "music", "page_size": 20})
        r.raise_for_status()
        cands = [a for a in r.json().get("results", []) if (a.get("duration") or 0) >= 45000]
        random.shuffle(cands)
        for a in cands[:6]:
            try:
                d = requests.get(a["url"], headers=UA, timeout=60)
                d.raise_for_status()
                arq = Path(pasta) / "musica.mp3"
                arq.write_bytes(d.content)
                cred = None if a.get("license") == "cc0" else f"Música: {a.get('title')} – {a.get('creator')} (CC BY, via {a.get('source')})"
                return str(arq), cred
            except Exception:
                continue
    except Exception as e:
        print(f"   música livre falhou: {e}")
    return None, None
