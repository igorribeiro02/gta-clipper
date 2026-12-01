"""Narração por IA com as vozes neurais do Edge (grátis, sem chave).

Devolve o áudio e o tempo de cada palavra, que vira a legenda animada.
Vozes boas em português: pt-BR-AntonioNeural (masculina), pt-BR-FranciscaNeural
e pt-BR-ThalitaMultilingualNeural (femininas).
"""
import asyncio
import json
import subprocess
import time

VOZ_PADRAO = "pt-BR-AntonioNeural"


def duracao(arquivo: str) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", arquivo],
                       capture_output=True, text=True, check=True)
    return float(json.loads(r.stdout)["format"]["duration"])


async def _sintetizar(texto: str, voz: str, taxa: str, destino: str):
    import edge_tts
    try:
        comm = edge_tts.Communicate(texto, voz, rate=taxa, boundary="WordBoundary")
    except TypeError:  # versões antigas não têm o parâmetro (já mandam palavra por palavra)
        comm = edge_tts.Communicate(texto, voz, rate=taxa)
    palavras, frases = [], []
    with open(destino, "wb") as f:
        async for ch in comm.stream():
            if ch["type"] == "audio":
                f.write(ch["data"])
            elif ch["type"] in ("WordBoundary", "SentenceBoundary"):
                item = {"inicio": ch["offset"] / 1e7, "fim": (ch["offset"] + ch["duration"]) / 1e7, "texto": ch["text"]}
                (palavras if ch["type"] == "WordBoundary" else frases).append(item)
    return palavras, frases


def _dividir(frases: list[dict]) -> list[dict]:
    """Quando só vem o tempo da frase, reparte entre as palavras pelo tamanho."""
    out = []
    for fr in frases:
        ws = fr["texto"].split()
        total = sum(len(w) + 1 for w in ws) or 1
        t = fr["inicio"]
        passo = (fr["fim"] - fr["inicio"]) / total
        for w in ws:
            d = (len(w) + 1) * passo
            out.append({"inicio": t, "fim": t + d, "texto": w})
            t += d
    return out


def narrar(texto: str, destino: str, voz: str = VOZ_PADRAO, taxa: str = "+8%") -> tuple[list[dict], float]:
    erro = None
    for tentativa in range(4):
        try:
            palavras, frases = asyncio.run(_sintetizar(texto, voz, taxa, destino))
            dur = duracao(destino)
            if not palavras:
                palavras = _dividir(frases or [{"inicio": 0, "fim": dur, "texto": texto}])
            return palavras, dur
        except Exception as e:  # o serviço às vezes recusa uma conexão; tenta de novo
            erro = e
            time.sleep(3 * (tentativa + 1))
    raise RuntimeError(f"narração falhou: {erro}")
