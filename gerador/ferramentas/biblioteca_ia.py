"""Biblioteca fixa feita por IA (rodada final): ~170 figurinhas em 28 kits e 12 capas de textura.
Gerada UMA vez e guardada em plannita/biblioteca/ (vai no git); o planner da cliente só reaproveita, nunca chama a IA de imagem.

    set -a && . ./.env && set +a
    PYTHONPATH=. .venv/bin/python -m ferramentas.biblioteca_ia figurinhas:zen        # um kit
    PYTHONPATH=. .venv/bin/python -m ferramentas.biblioteca_ia tudo                  # o que faltar (pula o que já existe)
    PYTHONPATH=. .venv/bin/python -m ferramentas.biblioteca_ia catalogo              # só refaz o catalogo.json

Figurinhas: uma folha de 6 por chamada, em fundo verde chapado (o modelo não faz fundo transparente). O verde é tirado
por preenchimento a partir da borda da imagem, então o verde DENTRO da figurinha (folhas, plantas) fica. Cada uma vira
um PNG transparente com o contorno branco que o próprio desenho já tem, recortado e reduzido (paleta de 256 cores).
Sem pessoas, mãos, rostos, texto, marcas ou personagens: está no prompt e a folha-amostra é conferida a olho.
"""
import io, json, os, sys, time
from concurrent.futures import ThreadPoolExecutor

from PIL import Image, ImageDraw, ImageFilter

from ferramentas.imagens_ia import chamar, _log, LOG, MODELO, SEM

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BIB = os.path.join(RAIZ, "plannita", "biblioteca")
FIG = os.path.join(BIB, "figurinhas")
CAPAS = os.path.join(BIB, "capas")

# kit: (tipo, rótulo na tela, paleta, [6 itens em pt, em inglês pro prompt])
KITS = {
    # ---- estéticas do site (todo planner recebe o kit da estética dele)
    "plannita": ("estetica", "Plannita 2027", "soft pink, cream and lilac", [
        ("laço rosa", "a pink satin bow"), ("coração", "a glossy pink heart"), ("café com chantilly", "an iced coffee cup topped with whipped cream"),
        ("estrelinhas", "three small sparkly stars"), ("envelope", "a pink envelope sealed with a heart"), ("cereja", "a pair of red cherries")]),
    "zen": ("estetica", "Zen", "sage green, beige and warm white", [
        ("folha", "a single green monstera leaf"), ("chá", "a ceramic cup of green tea"), ("vela", "a lit cream candle in a glass jar"),
        ("pedras", "three smooth stacked zen stones"), ("eucalipto", "a sprig of eucalyptus"), ("lótus", "a pale pink lotus flower")]),
    "visao": ("estetica", "Visão", "black, cream and deep wine red", [
        ("óculos escuros", "black cat-eye sunglasses"), ("batom", "a wine red lipstick"), ("laço preto", "a black satin bow"),
        ("taça", "a champagne glass"), ("perfume", "an elegant perfume bottle without any label"), ("salto", "a wine red high heel shoe")]),
    "dark_pastel": ("estetica", "Dark Pastel", "lavender, navy and pastel pink", [
        ("lua", "a crescent moon"), ("estrelas", "a cluster of pastel stars"), ("nuvem", "a fluffy lavender cloud"),
        ("planeta", "a ringed planet"), ("cristal", "a purple crystal"), ("cometa", "a shooting comet")]),
    "syllabus": ("estetica", "Syllabus", "red, cream, navy and plaid", [
        ("lápis", "a yellow pencil"), ("caderno", "a plaid notebook"), ("régua", "a wooden ruler without numbers"),
        ("maçã", "a red apple"), ("clipe", "a colorful paper clip"), ("borracha", "a pink eraser")]),
    "universal": ("estetica", "Universal", "pastel rainbow", [
        ("laço", "a pastel bow"), ("café", "a latte cup with heart art"), ("coração", "a red heart"),
        ("post-it", "a yellow sticky note with a folded corner, blank"), ("estrelas", "two golden stars"), ("washi", "a strip of patterned washi tape")]),
    # ---- contexto (a IA deduz do texto, mesmo sem a cliente citar)
    "saude": ("contexto", "Saúde e biomedicina", "soft blue, mint and white", [
        ("microscópio", "a cute microscope"), ("tubo de ensaio", "test tubes in a rack"), ("DNA", "a DNA double helix"),
        ("jaleco", "a white lab coat on a hanger"), ("estetoscópio", "a stethoscope"), ("placa de petri", "a petri dish")]),
    "moda": ("contexto", "Loja e moda", "terracotta, blush and cream", [
        ("vestido", "a floral dress on a hanger"), ("sacola", "a shopping bag"), ("caixa de envio", "a kraft shipping box with twine"),
        ("fita métrica", "a rolled measuring tape"), ("arara", "a small clothing rack"), ("etiqueta", "a blank price tag with string")]),
    "concurso": ("contexto", "Concurso", "navy, sky blue and gold", [
        ("checklist", "a clipboard with a checklist"), ("cronômetro", "a stopwatch"), ("livros", "a stack of study books"),
        ("troféu", "a golden trophy"), ("marca-texto", "a yellow highlighter"), ("ideia", "a glowing light bulb")]),
    "faculdade": ("contexto", "Faculdade", "lilac, mustard and cream", [
        ("capelo", "a graduation cap"), ("mochila", "a backpack"), ("notebook", "a laptop with a blank screen"),
        ("fichário", "a ring binder"), ("caneca", "a coffee mug"), ("calculadora", "a pastel calculator")]),
    "casa": ("contexto", "Casa", "sage, wood and cream", [
        ("casinha", "a cute little house"), ("vaso", "a potted plant"), ("chaleira", "a kettle"),
        ("almofada", "a cozy cushion"), ("chave", "a vintage house key"), ("vassoura", "a broom")]),
    "pet": ("contexto", "Pet", "caramel, blue and cream", [
        ("osso", "a dog bone"), ("patinha", "a paw print"), ("tigela", "a pet food bowl"),
        ("bolinha", "a tennis ball"), ("coleira", "a pet collar with a tag"), ("casinha de cachorro", "a dog house")]),
    "bebe": ("contexto", "Bebê e criança", "baby blue, butter yellow and pink", [
        ("mamadeira", "a baby bottle"), ("chupeta", "a pacifier"), ("body", "a baby onesie"),
        ("ursinho", "a teddy bear toy"), ("carrinho", "a baby stroller"), ("blocos", "toy building blocks without letters")]),
    "financas": ("contexto", "Finanças", "mint, gold and cream", [
        ("cofrinho", "a pink piggy bank"), ("moedas", "a stack of gold coins"), ("carteira", "a wallet"),
        ("plantinha", "a little plant growing from coins"), ("gráfico", "a rising bar chart"), ("pote", "a glass jar of coins")]),
    "leitura": ("contexto", "Leitura", "wine, beige and dusty rose", [
        ("livro aberto", "an open book"), ("marcador", "a floral bookmark"), ("chá", "a cup of tea"),
        ("óculos", "round reading glasses"), ("pilha de livros", "a stack of books"), ("abajur", "a reading lamp")]),
    "academia": ("contexto", "Academia", "coral, mint and grey", [
        ("haltere", "a pastel dumbbell"), ("garrafa", "a water bottle"), ("tênis", "running sneakers without logos"),
        ("tapete de yoga", "a rolled yoga mat"), ("toalha", "a folded towel"), ("corda", "a jump rope")]),
    "viagem": ("contexto", "Viagem", "sky blue, sand and coral", [
        ("mala", "a vintage suitcase"), ("avião", "a cute airplane"), ("passaporte", "a blank passport booklet"),
        ("mapa", "a folded map"), ("câmera", "a retro camera"), ("chapéu", "a straw sun hat")]),
    "cozinha": ("contexto", "Cozinha", "butter yellow, red and cream", [
        ("fouet", "a whisk"), ("panela", "a cooking pot"), ("cupcake", "a cupcake"),
        ("luva", "an oven mitt"), ("rolo", "a rolling pin"), ("salada", "a bowl of salad")]),
    # ---- gostos (chips da tela do visual)
    "flores": ("gosto", "Flores", "pastel", [
        ("margarida", "a daisy"), ("tulipa", "a pink tulip"), ("rosa", "a red rose"),
        ("girassol", "a sunflower"), ("buquê", "a small bouquet"), ("cerejeira", "a cherry blossom branch")]),
    "cafe": ("gosto", "Café", "coffee brown and cream", [
        ("latte", "a latte with heart art"), ("grãos", "coffee beans"), ("cafeteira", "a moka pot"),
        ("café gelado", "an iced coffee"), ("croissant", "a croissant"), ("caneca", "a steaming mug")]),
    "lacos": ("gosto", "Laços", "pastel", [
        ("laço rosa", "a pink bow"), ("laço azul", "a baby blue bow"), ("laço xadrez", "a plaid bow"),
        ("laço vermelho", "a red satin bow"), ("laço de bolinha", "a polka dot bow"), ("laço lilás", "a lilac bow")]),
    "bichinhos": ("gosto", "Bichinhos", "pastel", [
        ("gatinho", "a cute kitten"), ("cachorrinho", "a cute puppy"), ("coelhinho", "a cute bunny"),
        ("ursinho", "a cute little bear"), ("patinho", "a cute duckling"), ("sapinho", "a cute frog")]),
    "estrelas_lua": ("gosto", "Estrelas e lua", "gold, navy and lavender", [
        ("lua", "a crescent moon with tiny stars"), ("estrela cadente", "a shooting star"), ("estrela", "a golden star"),
        ("constelação", "a small constellation"), ("lua cheia", "a full moon"), ("nuvem com estrela", "a cloud with a star")]),
    "frutas": ("gosto", "Frutas", "fresh and bright", [
        ("morango", "a strawberry"), ("cereja", "cherries"), ("limão", "a lemon slice"),
        ("melancia", "a watermelon slice"), ("pêssego", "a peach"), ("abacate", "an avocado half")]),
    "livros": ("gosto", "Livros", "dusty rose and sage", [
        ("livros", "stacked books"), ("livro com coração", "an open book with a heart"), ("estante", "a tiny bookshelf"),
        ("marcador", "a bookmark with a tassel"), ("livro e café", "a book with a coffee cup"), ("pena", "a quill and ink pot")]),
    "plantas": ("gosto", "Plantas", "green and terracotta", [
        ("costela-de-adão", "a monstera in a pot"), ("cacto", "a cactus"), ("suculenta", "a succulent"),
        ("samambaia", "a fern"), ("vaso pendurado", "a hanging planter"), ("regador", "a watering can")]),
    "praia": ("gosto", "Praia", "turquoise, sand and coral", [
        ("concha", "a seashell"), ("prancha", "a surfboard"), ("coqueiro", "a palm tree"),
        ("sol", "a smiling-free cute sun"), ("onda", "a wave"), ("guarda-sol", "a beach umbrella")]),
    "doces": ("gosto", "Doces", "pastel pink and mint", [
        ("cupcake", "a cupcake"), ("macaron", "macarons"), ("sorvete", "an ice cream cone"),
        ("rosquinha", "a donut"), ("pirulito", "a swirl lollipop"), ("bolo", "a slice of cake")]),
    # ---- gostos da tela "Deixa com a sua cara" (13/12/2026)
    "minimalista": ("gosto", "Minimalista", "warm white, sand, soft grey and black line accents", [
        ("vaso", "a simple ceramic vase with one dried stem"), ("arco", "a single soft rainbow arch in muted tones"),
        ("folha", "one simple line-art leaf"), ("caneca", "a plain matte mug"), ("vela", "a simple pillar candle"),
        ("formas", "three overlapping simple geometric shapes: a circle, an arch and a square")]),
    "musica": ("gosto", "Música", "dusty blue, cream and mustard", [
        ("fones", "over-ear headphones without any logo"), ("notas musicais", "two eighth music notes"), ("violão", "an acoustic guitar"),
        ("vinil", "a vinyl record with a blank label"), ("teclado", "a small piano keyboard"), ("microfone", "a vintage microphone")]),
    "arte": ("gosto", "Arte", "terracotta, mustard, teal and cream", [
        ("paleta", "a painter's palette with paint blobs"), ("pincéis", "paintbrushes in a jar"), ("tinta", "a paint tube with a splash of paint"),
        ("cavalete", "a small easel with a blank canvas"), ("lápis de cor", "a bundle of colored pencils"), ("aquarela", "a watercolor paint set")]),
}

CAPAS_TEXTURA = {
    "renda_rosa": "Seamless delicate white lace pattern over a soft blush pink background",
    "floral_rosa": "Loose watercolor floral pattern with pink peonies and leaves on cream paper",
    "floral_azul": "Loose watercolor floral pattern with blue hydrangeas and soft leaves on white paper",
    "xadrez_amarelo": "Hand-painted gingham plaid in butter yellow and white with visible brush texture",
    "xadrez_azul": "Hand-painted gingham plaid in powder blue and white with visible brush texture",
    "poa": "Hand-painted polka dots in soft pink on a cream background, gentle paper texture",
    "listras_rosa": "Hand-painted vertical stripes in blush pink and cream, soft watercolor edges",
    "listras_verde": "Hand-painted vertical stripes in sage green and cream, soft watercolor edges",
    "aquarela_lilas": "Soft abstract lilac and lavender watercolor wash with gentle blooms on paper",
    "marmore": "Elegant white marble texture with soft grey and faint gold veins",
    "linho": "Natural beige linen fabric texture, close up, soft and even",
    "ceu": "Dreamy pastel sky with soft fluffy white clouds, light blue and pink",
}
# as 3 texturas do teste da rodada 3 entram na biblioteca sem pagar de novo
JA_FEITAS = {"renda_rosa": "renda", "floral_rosa": "floral", "xadrez_amarelo": "xadrez"}


# ----------------------------------------------------------------------------- recorte
def tirar_fundo(png):
    """fundo verde chapado -> transparente, só o verde ligado à borda da imagem (o verde do desenho fica)"""
    im = Image.open(io.BytesIO(png)).convert("RGBA"); w, h = im.size; px = im.load()
    m = Image.new("L", im.size, 0); mp = m.load()
    for y in range(h):
        for x in range(w):
            r, g, b, _ = px[x, y]
            if g > 110 and g - max(r, b) > 50: mp[x, y] = 255
    for x in range(0, w, 16):
        for y in (0, h - 1):
            if mp[x, y] == 255: ImageDraw.floodfill(m, (x, y), 128, thresh=0)
    for y in range(0, h, 16):
        for x in (0, w - 1):
            if mp[x, y] == 255: ImageDraw.floodfill(m, (x, y), 128, thresh=0)
    # verde chroma puro preso dentro do desenho (vão da arara, alça da sacola) também sai; o verde de folha não é tão puro
    for y in range(h):
        for x in range(w):
            r, g, b, _ = px[x, y]
            if mp[x, y] == 255 and g > 170 and r < 110 and b < 110 and g - max(r, b) > 100: mp[x, y] = 128
    fundo = m.point(lambda v: 255 if v == 128 else 0).filter(ImageFilter.MaxFilter(3))   # come 1 px da franja verde
    fp = fundo.load()
    for y in range(h):
        for x in range(w):
            if fp[x, y]: px[x, y] = (0, 0, 0, 0)
            else:
                r, g, b, a = px[x, y]
                if g > max(r, b) + 25 and (x and fp[x - 1, y] or x < w - 1 and fp[x + 1, y]):   # franja esverdeada
                    px[x, y] = (r, (r + b) // 2, b, a)
    return im


def recortar(im, n_esperado):
    """componentes do alfa (passo de 4 px), descarta lascas, ordena em linhas (cima->baixo, esq->dir)"""
    a = im.getchannel("A").point(lambda v: 255 if v > 30 else 0).filter(ImageFilter.MaxFilter(9))
    w, h = a.size; p = a.load(); vis = set(); partes = []
    for y in range(0, h, 4):
        for x in range(0, w, 4):
            if p[x, y] and (x, y) not in vis:
                pilha = [(x, y)]; vis.add((x, y)); x0 = x1 = x; y0 = y1 = y; n = 0
                while pilha:
                    cx, cy = pilha.pop(); n += 1
                    x0, x1, y0, y1 = min(x0, cx), max(x1, cx), min(y0, cy), max(y1, cy)
                    for dx, dy in ((4, 0), (-4, 0), (0, 4), (0, -4)):
                        nx, ny = cx + dx, cy + dy
                        if 0 <= nx < w and 0 <= ny < h and p[nx, ny] and (nx, ny) not in vis: vis.add((nx, ny)); pilha.append((nx, ny))
                partes.append((n, (max(0, x0 - 4), max(0, y0 - 4), min(w, x1 + 6), min(h, y1 + 6))))
    if not partes: return []
    grande = sorted(n for n, _ in partes)[-min(n_esperado, len(partes))]
    caixas = [c for n, c in partes if n >= grande * 0.18]
    # mais peças que figurinhas (ex.: duas notas musicais soltas numa figurinha só): junta as duas caixas mais próximas
    def dist(a, b): return max(0, max(a[0], b[0]) - min(a[2], b[2])) + max(0, max(a[1], b[1]) - min(a[3], b[3]))
    while len(caixas) > n_esperado:
        i, j = min(((i, j) for i in range(len(caixas)) for j in range(i + 1, len(caixas))), key=lambda ij: dist(caixas[ij[0]], caixas[ij[1]]))
        a, b = caixas[i], caixas.pop(j)
        caixas[i] = (min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3]))
    caixas.sort(key=lambda c: (c[1] + c[3]) / 2)
    linhas = []                                                              # agrupa por linha pelo centro vertical
    for c in caixas:
        cy = (c[1] + c[3]) / 2
        if linhas and abs(cy - linhas[-1][0]) < (c[3] - c[1]) * 0.6: linhas[-1][1].append(c)
        else: linhas.append([cy, [c]])
    return [c for _, cs in linhas for c in sorted(cs, key=lambda c: c[0])]


def salvar_png(im, arq, lado=480):
    im = im.copy(); im.thumbnail((lado, lado), Image.LANCZOS)
    q = im.quantize(256, method=Image.Quantize.FASTOCTREE)                  # paleta com alfa: ~5x menor
    q.save(arq, optimize=True)


def slug(s):
    import unicodedata
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return "".join(ch if ch.isalnum() else "-" for ch in s).strip("-")


# ----------------------------------------------------------------------------- geração
def fazer_kit(kit):
    tipo, rotulo, paleta, itens = KITS[kit]; pasta = os.path.join(FIG, kit); os.makedirs(pasta, exist_ok=True)
    if os.path.exists(os.path.join(pasta, "pronto.json")): return 0.0, f"{kit}: já existe"
    lista = "; ".join(f"{i + 1}) {en}" for i, (_, en) in enumerate(itens))
    prompt = (f"A sticker sheet with exactly {len(itens)} separate cute die-cut stickers in a {3} by {2} grid, in this order "
              f"left to right, top to bottom: {lista}. Each sticker is ONE single connected shape with a thick continuous white "
              f"border around the whole sticker, flat cute illustration, soft {paleta} palette, simple clean shapes, wide empty "
              "space between stickers, on a solid flat pure chroma green (#00FF00) background with no shadows and no gradient."
              + SEM)
    png, custo, seg, uso = chamar(prompt, tamanho="1536x1024")
    im = tirar_fundo(png); caixas = recortar(im, len(itens))
    open(os.path.join(pasta, "folha.png"), "wb").write(png)            # folha original (fica fora do git)
    salvos = []
    for k, cx in enumerate(caixas[:len(itens)]):
        nome = itens[k][0] if len(caixas) >= len(itens) else f"{kit} {k + 1}"
        arq = f"{k + 1:02d}-{slug(nome)}.png"; salvar_png(im.crop(cx), os.path.join(pasta, arq)); salvos.append({"nome": nome, "arquivo": arq})
    json.dump({"kit": kit, "pecas_achadas": len(caixas), "itens": salvos}, open(os.path.join(pasta, "pronto.json"), "w"), ensure_ascii=False, indent=1)
    _registrar("figurinhas", kit, custo, seg, uso)
    return custo, f"{kit}: {len(salvos)}/{len(itens)} figurinhas ({len(caixas)} peças) US$ {custo:.3f} em {seg}s"


def fazer_capa(nome):
    os.makedirs(CAPAS, exist_ok=True); arq = os.path.join(CAPAS, f"{nome}.jpg")
    if os.path.exists(arq): return 0.0, f"capa {nome}: já existe"
    antiga = os.path.join(RAIZ, "ferramentas", "texturas", f"{JA_FEITAS.get(nome, '-')}.jpg")
    if os.path.exists(antiga):
        Image.open(antiga).save(arq, quality=86, optimize=True); return 0.0, f"capa {nome}: reaproveitada da rodada 3"
    png, custo, seg, uso = chamar(CAPAS_TEXTURA[nome] + ", seamless, flat, elegant, for a planner cover, nothing else." + SEM,
                                  tamanho="1024x1536")
    Image.open(io.BytesIO(png)).convert("RGB").save(arq, quality=86, optimize=True)
    _registrar("capa", nome, custo, seg, uso)
    return custo, f"capa {nome}: US$ {custo:.3f} em {seg}s"


import threading
_trava = threading.Lock()


def _registrar(tipo, chave, custo, seg, uso):
    with _trava:
        log = _log(); log.append({"tipo": tipo, "chave": chave, "modelo": MODELO, "custo_usd_estimado": custo, "segundos": seg,
                                  "usage": uso, "quando": time.strftime("%Y-%m-%d %H:%M")})
        json.dump(log, open(LOG, "w"), indent=1)


def recortar_de_novo(kit):
    """refaz os PNGs de um kit a partir da folha.png guardada (sem chamar a API)"""
    tipo, rotulo, paleta, itens = KITS[kit]; pasta = os.path.join(FIG, kit)
    folha = os.path.join(pasta, "folha.png")
    if not os.path.exists(folha): return 0.0, f"{kit}: sem folha"
    for a in os.listdir(pasta):
        if a[:2].isdigit() and a.endswith(".png"): os.remove(os.path.join(pasta, a))
    im = tirar_fundo(open(folha, "rb").read()); caixas = recortar(im, len(itens)); salvos = []
    for k, cx in enumerate(caixas[:len(itens)]):
        nome = itens[k][0] if len(caixas) >= len(itens) else f"{kit} {k + 1}"
        arq = f"{k + 1:02d}-{slug(nome)}.png"; salvar_png(im.crop(cx), os.path.join(pasta, arq)); salvos.append({"nome": nome, "arquivo": arq})
    json.dump({"kit": kit, "pecas_achadas": len(caixas), "itens": salvos}, open(os.path.join(pasta, "pronto.json"), "w"), ensure_ascii=False, indent=1)
    return 0.0, f"{kit}: recortado de novo, {len(salvos)} ({len(caixas)} peças)"


def catalogo():
    """plannita/biblioteca/catalogo.json: o que o gerador lê (kits, rótulos, arquivos e capas)"""
    cat = {"figurinhas": {}, "capas": sorted(os.path.splitext(a)[0] for a in os.listdir(CAPAS) if a.endswith(".jpg")) if os.path.isdir(CAPAS) else []}
    for kit, (tipo, rotulo, _, _) in KITS.items():
        p = os.path.join(FIG, kit, "pronto.json")
        if os.path.exists(p): cat["figurinhas"][kit] = {"tipo": tipo, "rotulo": rotulo, "itens": json.load(open(p))["itens"]}
    json.dump(cat, open(os.path.join(BIB, "catalogo.json"), "w"), ensure_ascii=False, indent=1)
    return cat


def _tenta(fn, chave):
    try: return fn(chave)
    except BaseException as e: return 0.0, f"{chave}: ERRO {e}"


if __name__ == "__main__":
    pedidos = sys.argv[1:]
    if pedidos == ["tudo"]: pedidos = [f"figurinhas:{k}" for k in KITS] + [f"capa:{c}" for c in CAPAS_TEXTURA]
    if pedidos == ["recortar"]: pedidos = [f"recortar:{k}" for k in KITS if os.path.isdir(os.path.join(FIG, k))]
    fn = {"figurinhas": fazer_kit, "capa": fazer_capa, "recortar": recortar_de_novo}
    tarefas = [(fn[p.split(":")[0]], p.split(":")[1]) for p in pedidos if ":" in p]
    total = 0.0
    with ThreadPoolExecutor(4) as ex:
        for custo, msg in ex.map(lambda t: _tenta(*t), tarefas):
            total += custo; print(msg, flush=True)
    cat = catalogo()
    print(f"total desta rodada: US$ {total:.3f}; figurinhas no catálogo: {sum(len(k['itens']) for k in cat['figurinhas'].values())}; "
          f"capas: {len(cat['capas'])}; acumulado no log: US$ {sum(x['custo_usd_estimado'] for x in _log()):.3f}")

