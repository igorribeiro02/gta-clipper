"""Guarda os vídeos prontos num branch próprio ("estudio-midia"), separado do
branch dos cortes de GTA, pra os dois robôs nunca apagarem o arquivo um do outro.
O link público é o raw.githubusercontent.com (o Metricool consegue baixar)."""
import json
import os
import shutil
import subprocess
import time
from pathlib import Path

BRANCH = "estudio-midia"
PASTA = Path("/tmp/estudio-midia")
DIAS_GUARDAR = 6


def _git(*args, cwd=PASTA, check=True):
    return subprocess.run(["git", *args], cwd=cwd, check=check, capture_output=True, text=True)


def _preparar():
    if (PASTA / ".git").exists():
        return
    PASTA.mkdir(parents=True, exist_ok=True)
    _git("init", "-q")
    _git("remote", "add", "origin", _git("remote", "get-url", "origin", cwd=".").stdout.strip())
    _git("config", "user.name", "estudio-bot")
    _git("config", "user.email", "estudio-bot@users.noreply.github.com")
    extra = _git("config", "--get-all", "http.https://github.com/.extraheader", cwd=".", check=False).stdout.strip()
    if extra:
        _git("config", "http.https://github.com/.extraheader", extra)
    if _git("fetch", "-q", "--depth", "1", "origin", BRANCH, check=False).returncode == 0:
        _git("checkout", "-q", "FETCH_HEAD", "--", ".", check=False)


def _publicar(msg: str):
    limite = time.time() - DIAS_GUARDAR * 86400
    for p in [*PASTA.rglob("*.mp4"), *PASTA.rglob("*.jpg")]:
        if p.stat().st_mtime < limite:
            p.unlink()
    _git("checkout", "-q", "--orphan", f"tmp-{time.time_ns()}")
    _git("add", "-A")
    _git("commit", "-q", "-m", msg, check=False)
    for tentativa in range(3):
        if _git("push", "-q", "-f", "origin", f"HEAD:{BRANCH}", check=False).returncode == 0:
            return
        time.sleep(4 * (tentativa + 1))
    raise RuntimeError("não consegui enviar para o branch estudio-midia")


def guardar(arquivos: dict[str, str], item: dict) -> dict[str, str]:
    """Copia os arquivos (nome no branch -> caminho local), registra o item em fila.json e publica."""
    _preparar()
    repo = os.environ.get("GITHUB_REPOSITORY", "igorribeiro02/gta-clipper")
    links = {}
    for nome, local in arquivos.items():
        destino = PASTA / nome
        destino.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(local, destino)
        links[nome] = f"https://raw.githubusercontent.com/{repo}/{BRANCH}/{nome}"
    arq = PASTA / "fila.json"
    fila = json.loads(arq.read_text(encoding="utf-8")) if arq.exists() else []
    fila = [f for f in fila if f.get("id") != item.get("id")]
    fila.append(item | {"links": links})
    arq.write_text(json.dumps(fila, ensure_ascii=False, indent=1), encoding="utf-8")
    _publicar(f"estudio: {item.get('id')}")
    time.sleep(5)
    return links
