"""Monta o vídeo vertical: imagem com zoom lento (efeito Ken Burns) por cena,
narração, legenda palavra por palavra e os textos fixos (gancho, parte, preço, aviso)."""
import math
import subprocess
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from clipper.legendas import agrupar

W, H = 1080, 1920
ESCALA = 1.5  # a cena é desenhada maior pra o zoom não serrilhar
FONTES = ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf"]
FPS = 30
PAUSA = 0.18  # respiro entre uma cena e outra


def _fonte(tam):
    for f in FONTES:
        try:
            return ImageFont.truetype(f, tam)
        except OSError:
            pass
    return ImageFont.load_default()


def _rodar(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"ffmpeg falhou: {r.stderr[-1500:]}")


def _cobrir(im, w, h):
    s = max(w / im.width, h / im.height)
    im = im.resize((math.ceil(im.width * s), math.ceil(im.height * s)), Image.LANCZOS)
    x, y = (im.width - w) // 2, (im.height - h) // 2
    return im.crop((x, y, x + w, y + h))


def quadro(imagem: str | None, destino: str, cor=(18, 18, 30), centro_y: int = 880, caixa: int = 1000) -> str:
    """Fundo desfocado + imagem inteira com cantos arredondados e sombra."""
    w, h = int(W * ESCALA), int(H * ESCALA)
    if imagem:
        im = Image.open(imagem).convert("RGB")
        fundo = _cobrir(im, w, h).filter(ImageFilter.GaussianBlur(45))
        fundo = Image.blend(fundo, Image.new("RGB", (w, h), (0, 0, 0)), 0.45)
        cx = int(caixa * ESCALA)
        s = min(cx / im.width, cx * 1.15 / im.height)
        fg = im.resize((int(im.width * s), int(im.height * s)), Image.LANCZOS)
        mask = Image.new("L", fg.size, 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, *fg.size), radius=int(36 * ESCALA), fill=255)
        x = (w - fg.width) // 2
        y = int(centro_y * ESCALA) - fg.height // 2
        sombra = Image.new("L", (w, h), 0)
        ImageDraw.Draw(sombra).rounded_rectangle((x + 10, y + 24, x + fg.width + 10, y + fg.height + 24),
                                                  radius=int(36 * ESCALA), fill=170)
        sombra = sombra.filter(ImageFilter.GaussianBlur(28))
        fundo.paste(Image.new("RGB", (w, h), (0, 0, 0)), (0, 0), sombra)
        fundo.paste(fg, (x, y), mask)
    else:  # sem imagem: degradê simples
        fundo = Image.new("RGB", (w, h), cor)
        d = ImageDraw.Draw(fundo)
        for i in range(h):
            k = i / h
            d.line([(0, i), (w, i)], fill=(int(cor[0] + 40 * k), int(cor[1] + 10 * k), int(cor[2] + 70 * k)))
    fundo.save(destino, quality=93)
    return destino


def clipe(quadro_img: str, dur: float, destino: str, modo: int) -> str:
    n = max(int(math.ceil(dur * FPS)), 2)
    if modo % 3 == 0:  # aproxima
        z, y = f"1+0.13*on/{n}", "ih/2-(ih/zoom/2)"
    elif modo % 3 == 1:  # afasta
        z, y = f"1.13-0.13*on/{n}", "ih/2-(ih/zoom/2)"
    else:  # sobe devagar
        z, y = "1.12", f"(ih-ih/zoom)*(0.62-0.24*on/{n})"
    vf = f"zoompan=z='{z}':x='iw/2-(iw/zoom/2)':y='{y}':d={n}:s={W}x{H}:fps={FPS},format=yuv420p"
    _rodar(["ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-i", quadro_img, "-vf", vf, "-frames:v", str(n),
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-r", str(FPS), destino])
    return destino


def _t(s: float) -> str:
    s = max(s, 0)
    return f"{int(s // 3600)}:{int(s % 3600 // 60):02d}:{s % 60:05.2f}"


def _esc(txt: str) -> str:
    return txt.replace("\\", "").replace("{", "(").replace("}", ")").replace("\n", " ").strip()


ASS_TOPO = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Legenda,DejaVu Sans,86,&H00FFFFFF,&H00FFFFFF,&H00000000,&H78000000,1,0,0,0,100,100,0,0,1,8,3,5,70,70,0,1
Style: Gancho,DejaVu Sans,60,&H00000000,&H00000000,&H0000E5FF,&H0000E5FF,1,0,0,0,100,100,0,0,3,22,0,8,80,80,170,1
Style: Serie,DejaVu Sans,40,&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,1,0,0,0,100,100,1,0,1,4,2,8,80,80,110,1
Style: Selo,DejaVu Sans,40,&H00FFFFFF,&H00FFFFFF,&H004B2BF2,&H004B2BF2,1,0,0,0,100,100,0,0,3,16,0,9,50,50,60,1
Style: Preco,DejaVu Sans,74,&H00000000,&H00000000,&H0000E5FF,&H0000E5FF,1,0,0,0,100,100,0,0,3,20,0,5,60,60,0,1
Style: Aviso,DejaVu Sans,34,&H20FFFFFF,&H20FFFFFF,&H00000000,&H96000000,1,0,0,0,100,100,0,0,3,10,0,7,40,40,50,1
Style: Fim,DejaVu Sans,64,&H00FFFFFF,&H00FFFFFF,&H004B2BF2,&H004B2BF2,1,0,0,0,100,100,0,0,3,24,0,5,80,80,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def legenda_ass(destino: str, palavras: list[dict], total: float, gancho: str = "", serie: str = "",
                selo: str = "", preco: str = "", aviso: str = "", fim: str = "", y_legenda: int = 1560) -> str:
    L = [ASS_TOPO]
    ev = lambda camada, a, b, estilo, txt: L.append(f"Dialogue: {camada},{_t(a)},{_t(b)},{estilo},,0,0,0,,{txt}\n")
    t_gancho = min(3.6, total)
    if gancho:
        ev(3, 0, t_gancho, "Gancho", "{\\fad(0,250)}" + _esc(gancho).upper())
    if serie:
        ev(2, t_gancho if gancho else 0, total, "Serie", "{\\fad(300,0)}" + _esc(serie).upper())
    if selo:
        ev(2, 0, total, "Selo", _esc(selo).upper())
    if aviso:
        ev(4, 0, total, "Aviso", _esc(aviso))
    if preco:
        ev(2, 1.0, total, "Preco", "{\\pos(540,1415)\\fad(200,0)\\fscx70\\fscy70\\t(0,180,\\fscx100\\fscy100)}" + _esc(preco))
    if fim:
        ev(5, max(total - 2.6, 0), total, "Fim", "{\\pos(540,960)\\fad(150,0)}" + _esc(fim).upper())
    for b in agrupar(palavras, max_palavras=3, max_gap=0.5):
        txt = _esc(b["texto"]).upper()
        cor = "{\\c&H0000E5FF&}" if any(ch.isdigit() for ch in txt) else ""
        pop = f"{{\\pos(540,{y_legenda})\\fscx82\\fscy82\\t(0,90,\\fscx100\\fscy100)}}"
        ev(1, b["inicio"], max(b["fim"], b["inicio"] + 0.3), "Legenda", pop + cor + txt)
    Path(destino).write_text("".join(L), encoding="utf-8")
    return destino


def juntar_audio(partes: list[str], destino: str) -> str:
    """Emenda a narração das cenas com um respiro curto entre elas."""
    entradas, filtros = [], []
    for i, p in enumerate(partes):
        entradas += ["-i", p]
        filtros.append(f"[{i}:a]aresample=44100,apad=pad_dur={PAUSA}[a{i}]")
    filtros.append("".join(f"[a{i}]" for i in range(len(partes))) + f"concat=n={len(partes)}:v=0:a=1,loudnorm=I=-15:TP=-1.5[s]")
    _rodar(["ffmpeg", "-y", "-loglevel", "error", *entradas, "-filter_complex", ";".join(filtros),
            "-map", "[s]", "-c:a", "aac", "-b:a", "160k", destino])
    return destino


def finalizar(clipes: list[str], audio: str, ass: str, destino: str, musica: str | None = None) -> str:
    lista = Path(destino).with_suffix(".txt")
    lista.write_text("".join(f"file '{Path(c).resolve()}'\n" for c in clipes))
    entradas = ["-f", "concat", "-safe", "0", "-i", str(lista), "-i", audio]
    mapa_audio = ["-map", "1:a"]
    filtro = f"[0:v]ass={ass}[v]"
    if musica:
        entradas += ["-stream_loop", "-1", "-i", musica]
        filtro += ";[2:a]volume=0.08[m];[1:a][m]amix=inputs=2:duration=first:dropout_transition=0[a]"
        mapa_audio = ["-map", "[a]"]
    _rodar(["ffmpeg", "-y", "-loglevel", "error", *entradas, "-filter_complex", filtro, "-map", "[v]", *mapa_audio,
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", destino])
    return destino


def capa(imagem_quadro: str, titulo: str, destino: str, selo: str = "") -> str:
    """Capa 1080x1920: a primeira cena com o título grande por cima."""
    im = Image.open(imagem_quadro).convert("RGB").resize((W, H), Image.LANCZOS)
    escuro = Image.new("RGB", (W, H), (0, 0, 0))
    grad = Image.new("L", (W, H), 0)
    dg = ImageDraw.Draw(grad)
    for y in range(H):
        dg.line([(0, y), (W, y)], fill=int(150 * max(0, (y - H * 0.45) / (H * 0.55))))
    im.paste(escuro, (0, 0), grad)
    d = ImageDraw.Draw(im)
    f = _fonte(92)
    linhas = textwrap.wrap(titulo.upper(), width=16)[:5]
    y = H - 260 - len(linhas) * 112
    for ln in linhas:
        bw = d.textlength(ln, font=f)
        x = (W - bw) / 2
        d.rounded_rectangle((x - 26, y - 10, x + bw + 26, y + 104), radius=18, fill=(255, 229, 0))
        d.text((x, y), ln, font=f, fill=(0, 0, 0))
        y += 118
    if selo:
        fs = _fonte(54)
        bw = d.textlength(selo.upper(), font=fs)
        d.rounded_rectangle((W - bw - 90, 70, W - 40, 160), radius=16, fill=(242, 43, 75))
        d.text((W - bw - 65, 86), selo.upper(), font=fs, fill=(255, 255, 255))
    im.save(destino, quality=90)
    return destino
