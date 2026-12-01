"""Estúdio de vídeos por IA (sem rosto).

Lê os roteiros em conteudo/educativo/*.yaml e conteudo/achadinhos/*.yaml,
narra com voz de IA, monta as cenas com imagens livres (ou as fotos do produto),
coloca legenda animada, gera a capa, publica o arquivo no branch estudio-midia
e avisa no celular. O Claude agenda a postagem a partir do fila.json desse branch.

Uso: python -m estudio.main            -> faz os roteiros ainda não produzidos
     python -m estudio.main id1 id2    -> refaz só esses
"""
import datetime as dt
import json
import os
import random
import sys
import tempfile
from pathlib import Path

import yaml

from clipper import notificacao

from . import hospedagem, imagens, montagem, voz

CONTEUDO = Path("conteudo")
ESTADO = Path("state/estudio.json")
MUSICAS = Path("estudio/musicas")
IA = "__ia__"


def carregar_roteiros() -> list[dict]:
    itens = []
    for pasta, tipo in (("educativo", "educativo"), ("achadinhos", "achadinho")):
        for arq in sorted((CONTEUDO / pasta).glob("*.yaml")):
            r = yaml.safe_load(arq.read_text(encoding="utf-8")) or {}
            r.setdefault("id", arq.stem)
            r.setdefault("tipo", tipo)
            itens.append(r)
    return itens


def texto_post(r: dict, creditos: list) -> str:
    partes = []
    if r["tipo"] == "achadinho":
        partes.append(r.get("aviso_legenda", "Contém link de afiliado | #publi"))
    partes.append((r.get("legenda") or "").strip())
    if r.get("hashtags"):
        partes.append(" ".join(r["hashtags"]))
    if IA in creditos:
        partes.append("Imagens ilustrativas geradas por IA.")
    cred = sorted({c for c in creditos if c and c != IA})
    if cred:
        partes.append("Imagens: " + "; ".join(cred))
    return "\n\n".join(p for p in partes if p)


def produzir(r: dict, pasta: str):
    achadinho = r["tipo"] == "achadinho"
    usadas, creditos, clipes, audios, palavras = set(), [], [], [], []
    t = 0.0
    fotos = []
    if achadinho:
        urls = r.get("imagens") or (imagens.do_produto(r["link"]) if r.get("link") else [])
        fotos = [a for a in (imagens.baixar(u, pasta) for u in urls) if a]
        if not fotos and r.get("demo") and r.get("busca_produto"):
            for _ in range(3):
                achou = imagens.buscar(r["busca_produto"], pasta, usadas)
                if achou:
                    fotos.append(achou["arquivo"])
                    creditos.append(achou["credito"])
        if not fotos:
            raise RuntimeError("não achei fotos do produto: coloque os links das fotos em 'imagens:'")
    primeiro = None
    for i, cena in enumerate(r["cenas"]):
        mp3 = f"{pasta}/voz{i}.mp3"
        ws, dur = voz.narrar(cena["fala"], mp3, r.get("voz", voz.VOZ_PADRAO), r.get("velocidade", "+8%"))
        img = None
        if cena.get("ia"):
            img = imagens.gerar_ia(cena["ia"], pasta, semente=hash(r["id"]) % 10000 + i)
            if img:
                creditos.append(IA)
            else:
                print(f"   IA não gerou a cena {i + 1}; tentando banco de imagens")
        if img is None and cena.get("busca"):
            achou = imagens.buscar(cena["busca"], pasta, usadas)
            if achou:
                img = achou["arquivo"]
                creditos.append(achou["credito"])
            else:
                print(f"   sem imagem livre para '{cena['busca']}'")
        if img is None and fotos:
            img = fotos[cena.get("foto", i) % len(fotos)]
        q = montagem.quadro(img, f"{pasta}/q{i}.jpg", centro_y=800 if achadinho else 880, caixa=900 if achadinho else 1000)
        primeiro = primeiro or q
        dur_cena = dur + montagem.PAUSA
        clipes.append(montagem.clipe(q, dur_cena, f"{pasta}/c{i}.mp4", i))
        audios.append(mp3)
        palavras += [{**w, "inicio": w["inicio"] + t, "fim": w["fim"] + t} for w in ws]
        t += dur_cena
        print(f"   cena {i + 1}/{len(r['cenas'])}: {dur:.1f}s")

    audio = montagem.juntar_audio(audios, f"{pasta}/voz.m4a")
    selo = f"PARTE {r['parte']}/{r['total']}" if r.get("parte") and r.get("total") else (r.get("selo") or "")
    if achadinho:
        ass = montagem.legenda_ass(f"{pasta}/leg.ass", palavras, t, gancho=r.get("gancho", ""), selo=selo,
                                   preco=r.get("preco", ""), aviso=r.get("aviso_video", "#publi · link de afiliado"),
                                   fim=r.get("cta", ""), y_legenda=1610)
    else:
        ass = montagem.legenda_ass(f"{pasta}/leg.ass", palavras, t, gancho=r.get("gancho", ""),
                                   serie=r.get("serie", ""), selo=selo, fim=r.get("fim", ""))
    musicas = sorted(MUSICAS.glob("*.mp3")) if MUSICAS.exists() else []
    musica = str(random.choice(musicas)) if musicas and r.get("musica", True) else None
    video = montagem.finalizar(clipes, audio, ass, f"{pasta}/{r['id']}.mp4", musica)
    capa = montagem.capa(primeiro, r.get("titulo_capa") or r.get("gancho") or r["id"], f"{pasta}/{r['id']}.jpg", selo)
    return video, capa, texto_post(r, creditos), t


def rodar(so: list[str] | None = None):
    estado = json.loads(ESTADO.read_text(encoding="utf-8")) if ESTADO.exists() else {}
    estado.setdefault("feitos", {})
    todos = carregar_roteiros()
    if so:
        fila = [r for r in todos if r["id"] in so]
    else:
        fila = [r for r in todos if r["id"] not in estado["feitos"] and not r.get("pausado")]
    maximo = int(os.environ.get("ESTUDIO_MAX", "4"))
    print(f"{len(fila)} roteiro(s) na fila; fazendo até {maximo}")
    for r in fila[:maximo]:
        print(f"> {r['id']} ({r['tipo']})")
        with tempfile.TemporaryDirectory() as pasta:
            try:
                video, capa, texto, dur = produzir(r, pasta)
            except Exception as e:
                print(f"  ERRO: {e}")
                estado.setdefault("erros", {})[r["id"]] = str(e)[:400]
                ESTADO.write_text(json.dumps(estado, ensure_ascii=False, indent=1), encoding="utf-8")
                continue
            agora = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
            pasta_remota = "achadinhos" if r["tipo"] == "achadinho" else "educativo"
            item = {"id": r["id"], "tipo": r["tipo"], "conta": r.get("conta"), "titulo": r.get("titulo") or r.get("gancho"),
                    "texto": texto, "duracao": round(dur, 1), "criado": agora, "serie": r.get("serie"),
                    "parte": r.get("parte"), "produto": r.get("produto"), "loja": r.get("loja"), "link": r.get("link"),
                    "demo": bool(r.get("demo")), "status": "pronto"}
            links = hospedagem.guardar({f"{pasta_remota}/{r['id']}.mp4": video, f"{pasta_remota}/{r['id']}.jpg": capa}, item)
            v_url = links[f"{pasta_remota}/{r['id']}.mp4"]
            estado["feitos"][r["id"]] = {"video": v_url, "capa": links[f"{pasta_remota}/{r['id']}.jpg"], "quando": agora}
            estado.get("erros", {}).pop(r["id"], None)
            ESTADO.write_text(json.dumps(estado, ensure_ascii=False, indent=1), encoding="utf-8")
            print(f"  pronto ({dur:.0f}s): {v_url}")
            if r["tipo"] == "achadinho":
                titulo = f"🛒 Achadinho pronto: {r.get('produto', r['id'])}"
                topico = os.environ.get("NTFY_TOPIC_ACHADINHOS")
                corpo = "Poste no TikTok e marque o produto no carrinho.\n\n" + texto
            else:
                titulo = f"🎬 Vídeo pronto: {r.get('titulo') or r.get('gancho') or r['id']}"
                topico = None
                corpo = texto
            notificacao.enviar(titulo, corpo[:1800], ["clapper"], [("Ver vídeo", v_url), ("Capa", links[f"{pasta_remota}/{r['id']}.jpg"])],
                               topico=topico)


if __name__ == "__main__":
    rodar(sys.argv[1:] or None)
