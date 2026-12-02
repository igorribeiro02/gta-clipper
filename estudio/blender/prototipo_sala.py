import bpy, math, time, sys
from mathutils import Vector

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene

def mat(nome, cor, rough=0.55, emit=0.0):
    m = bpy.data.materials.get(nome)
    if m: return m
    m = bpy.data.materials.new(nome); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*cor, 1)
    b.inputs["Roughness"].default_value = rough
    if emit:
        b.inputs["Emission Color"].default_value = (*cor, 1); b.inputs["Emission Strength"].default_value = emit
    return m

def hexc(h):
    h = h.lstrip("#"); c = [int(h[i:i+2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x ** 2.2 for x in c)

def caixa(nome, tam, loc, cor, bevel=0.06, pai=None, rough=0.55):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o = bpy.context.object; o.name = nome; o.scale = tam
    bpy.ops.object.transform_apply(scale=True)
    if bevel:
        m = o.modifiers.new("b", "BEVEL"); m.width = bevel; m.segments = 3
    o.data.materials.append(mat(nome + "_m", cor, rough))
    bpy.ops.object.shade_smooth()
    if pai: o.parent = pai; o.matrix_parent_inverse = pai.matrix_world.inverted()
    return o

def esfera(nome, r, loc, cor, pai=None, esc=(1, 1, 1)):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=loc, segments=24, ring_count=12)
    o = bpy.context.object; o.name = nome; o.scale = esc
    o.data.materials.append(mat(nome + "_m", cor)); bpy.ops.object.shade_smooth()
    if pai: o.parent = pai; o.matrix_parent_inverse = pai.matrix_world.inverted()
    return o

def vazio(nome, loc, pai=None):
    o = bpy.data.objects.new(nome, None); sc.collection.objects.link(o); o.location = loc
    if pai: o.parent = pai; o.matrix_parent_inverse = pai.matrix_world.inverted()
    return o

def boneco(nome, x, y, pele, cabelo, camisa, calca, tenis="#f2f2f2"):
    P, C, H, T, K = hexc(pele), hexc(cabelo), hexc(camisa), hexc(calca), hexc(tenis)
    raiz = vazio(nome, (x, y, 0))
    quadril = vazio(nome + "_quadril", (x, y, 0.95), raiz)
    tronco = caixa(nome + "_tronco", (0.62, 0.36, 0.62), (x, y, 1.27), H, 0.1, quadril)
    caixa(nome + "_cintura", (0.6, 0.35, 0.18), (x, y, 0.94), T, 0.05, quadril)
    # pernas com pivô no quadril
    for lado, s in (("e", 1), ("d", -1)):
        piv = vazio(f"{nome}_perna_{lado}", (x + 0.16 * s, y, 0.9), quadril)
        caixa(f"{nome}_coxa_{lado}", (0.25, 0.28, 0.72), (x + 0.16 * s, y, 0.52), T, 0.06, piv)
        caixa(f"{nome}_tenis_{lado}", (0.28, 0.42, 0.16), (x + 0.16 * s, y - 0.06, 0.1), K, 0.06, piv)
    # braços com pivô no ombro
    for lado, s in (("e", 1), ("d", -1)):
        piv = vazio(f"{nome}_braco_{lado}", (x + 0.42 * s, y, 1.5), tronco)
        caixa(f"{nome}_manga_{lado}", (0.2, 0.24, 0.3), (x + 0.42 * s, y, 1.42), H, 0.05, piv)
        caixa(f"{nome}_antebraco_{lado}", (0.17, 0.2, 0.42), (x + 0.42 * s, y, 1.08), P, 0.05, piv)
        esfera(f"{nome}_mao_{lado}", 0.12, (x + 0.42 * s, y, 0.84), P, piv)
    # cabeça grande com pivô no pescoço
    pesc = vazio(nome + "_cabeca", (x, y, 1.6), tronco)
    cab = caixa(nome + "_cranio", (0.78, 0.68, 0.74), (x, y, 2.0), P, 0.18, pesc)
    caixa(nome + "_cabelo", (0.84, 0.74, 0.26), (x, y + 0.02, 2.38), C, 0.12, pesc)
    caixa(nome + "_franja", (0.84, 0.2, 0.18), (x, y - 0.3, 2.27), C, 0.06, pesc)
    for s in (1, -1):
        esfera(f"{nome}_olho_{s}", 0.075, (x + 0.17 * s, y - 0.34, 2.02), hexc("#1b1b1f"), pesc, (1, 0.5, 1.25))
        esfera(f"{nome}_brilho_{s}", 0.022, (x + 0.15 * s, y - 0.375, 2.06), (1, 1, 1), pesc)
        caixa(f"{nome}_sobr_{s}", (0.16, 0.04, 0.04), (x + 0.17 * s, y - 0.34, 2.16), C, 0.01, pesc)
    caixa(nome + "_boca", (0.18, 0.03, 0.05), (x, y - 0.345, 1.82), hexc("#7a2b2b"), 0.015, pesc)
    return raiz

def girar(nome, frame, rot):
    o = bpy.data.objects[nome]; o.rotation_euler = [math.radians(a) for a in rot]
    o.keyframe_insert("rotation_euler", frame=frame)

# ---------- cenário: sala ----------
caixa("piso", (12, 12, 0.2), (0, 2, -0.1), hexc("#c99a6b"), 0)
caixa("parede", (12, 0.2, 6), (0, 3.2, 3), hexc("#8fc1d4"), 0)
caixa("parede_lat", (0.2, 12, 6), (-4.2, 2, 3), hexc("#a7d0de"), 0)
caixa("rodape", (12, 0.25, 0.25), (0, 3.05, 0.12), hexc("#f4f1ea"), 0.02)
caixa("tapete", (3.4, 2.2, 0.04), (0, 0.6, 0.02), hexc("#e0745a"), 0.02)
# sofá
caixa("sofa_base", (2.8, 1.0, 0.45), (0, 2.25, 0.4), hexc("#5b6bbf"), 0.12)
caixa("sofa_enc", (2.8, 0.35, 0.95), (0, 2.75, 0.85), hexc("#5b6bbf"), 0.14)
for s in (1, -1): caixa(f"sofa_braco{s}", (0.35, 1.0, 0.7), (1.45 * s, 2.3, 0.55), hexc("#4c5aa6"), 0.12)
caixa("almofada", (0.6, 0.25, 0.5), (-0.9, 2.5, 0.85), hexc("#f2c14e"), 0.1)
# quadro, janela, planta, abajur
caixa("quadro", (1.2, 0.06, 0.8), (1.2, 3.08, 2.6), hexc("#f4f1ea"), 0.02)
caixa("quadro_arte", (1.0, 0.07, 0.6), (1.2, 3.06, 2.6), hexc("#e9a23b"), 0.01)
caixa("janela", (1.4, 0.08, 1.4), (-2.2, 3.08, 2.6), hexc("#dff4ff"), 0.02, rough=0.1)
caixa("vaso", (0.5, 0.5, 0.55), (-2.9, 2.3, 0.28), hexc("#d9654b"), 0.08)
for i, (dx, dz) in enumerate([(0, 1.0), (0.25, 0.85), (-0.25, 0.9)]):
    esfera(f"folha{i}", 0.38, (-2.9 + dx, 2.3, dz), hexc("#3f9e5a"), esc=(0.8, 0.8, 1.2))
caixa("mesinha", (1.2, 0.7, 0.35), (1.0, 0.2, 0.18), hexc("#8b5a3c"), 0.05)
caixa("caneca", (0.18, 0.18, 0.22), (1.2, 0.2, 0.46), hexc("#ffffff"), 0.04)

# ---------- personagem ----------
voce = boneco("voce", 0, 1.6, "#c68a5e", "#24180f", "#ff8a2a", "#2f5aa8")
# sentado no sofá: desce e dobra pernas
voce.location = (0, 1.75, -0.32)
for l in ("e", "d"):
    girar(f"voce_perna_{l}", 1, (-80, 0, 0))
# celular na mão direita
cel = caixa("celular", (0.22, 0.04, 0.4), (-0.42, 1.3, 1.0), hexc("#151518"), 0.03)
tela = caixa("tela", (0.18, 0.02, 0.33), (-0.42, 1.275, 1.0), hexc("#3fd0ff"), 0.0)
tela.data.materials[0] = mat("tela_m", hexc("#3fd0ff"), 0.2, emit=3.0)
pivb = bpy.data.objects["voce_braco_d"]
for o in (cel, tela): o.parent = pivb; o.matrix_parent_inverse = pivb.matrix_world.inverted()
# animação: braço levanta o celular, cabeça inclina, leve respiração
girar("voce_braco_d", 1, (-20, 0, 0)); girar("voce_braco_d", 18, (-75, 0, 10)); girar("voce_braco_d", 60, (-75, 0, 10))
girar("voce_cabeca", 1, (0, 0, 0)); girar("voce_cabeca", 20, (12, 0, -8)); girar("voce_cabeca", 40, (12, 0, 8)); girar("voce_cabeca", 60, (10, 0, 0))
girar("voce_braco_e", 1, (-10, 0, 0)); girar("voce_braco_e", 60, (-14, 0, 0))

# ---------- luz e câmera ----------
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (*hexc("#bfe3f5"), 1)
w.node_tree.nodes["Background"].inputs[1].default_value = 0.9
bpy.ops.object.light_add(type="SUN", location=(4, -4, 8)); sol = bpy.context.object
sol.data.energy = 3.2; sol.data.angle = math.radians(12); sol.rotation_euler = (math.radians(50), math.radians(15), math.radians(30))
bpy.ops.object.light_add(type="AREA", location=(-3, -3, 4)); f = bpy.context.object; f.data.energy = 250; f.data.size = 4
f.rotation_euler = (math.radians(55), 0, math.radians(-40))
bpy.ops.object.camera_add(location=(0.4, -4.6, 2.4)); cam = bpy.context.object; sc.camera = cam
cam.data.lens = 32
alvo = vazio("alvo", (0, 1.7, 1.55)); tc = cam.constraints.new("TRACK_TO"); tc.target = alvo
cam.keyframe_insert("location", frame=1); cam.location = (0.2, -3.4, 2.2); cam.keyframe_insert("location", frame=60)

sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"
sc.cycles.samples = int(sys.argv[-1]) if sys.argv[-1].isdigit() else 24
sc.cycles.use_denoising = True
sc.cycles.max_bounces = 4
sc.render.resolution_x, sc.render.resolution_y = 540, 960
sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Punchy"
sc.frame_start, sc.frame_end = 1, 60
for fr in (1, 30):
    sc.frame_set(fr); sc.render.filepath = f"/tmp/b3/proto_{fr}.png"
    t = time.time(); bpy.ops.render.render(write_still=True); print("frame", fr, round(time.time() - t, 2), "s")
