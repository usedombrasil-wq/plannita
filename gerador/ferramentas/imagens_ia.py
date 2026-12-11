"""Imagens por IA (qualidade 3, item 9) — feitas UMA vez e guardadas; nada disso roda no pedido da cliente.

- fotos: 1 "foto colada" por nicho dos exemplos preenchidos (só objetos e cenas; sem pessoas, mãos, marcas ou texto)
- figurinhas: 1 folha por nicho com 4 figurinhas (fundo transparente), recortadas em PNGs soltos
- texturas: 3 capas de teste (renda, floral aquarela, xadrez pintado)

    set -a && . ./.env && set +a
    PYTHONPATH=. .venv/bin/python -m ferramentas.imagens_ia fotos:estudante figurinhas:estudante textura:renda ...
    PYTHONPATH=. .venv/bin/python -m ferramentas.imagens_ia tudo

Custo: estimado pelo `usage` que a API devolve (tokens), com os preços abaixo; o valor oficial está no painel da OpenAI.
Cada imagem já feita é pulada (não paga de novo). Tudo fica registrado em ferramentas/imagens_ia_log.json.
"""
import base64, io, json, os, sys, time, urllib.request

from PIL import Image

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PASTA = {"fotos": os.path.join(RAIZ, "ferramentas", "exemplos_fotos"),
         "figurinhas": os.path.join(RAIZ, "ferramentas", "exemplos_figurinhas"),
         "textura": os.path.join(RAIZ, "ferramentas", "texturas")}
LOG = os.path.join(RAIZ, "ferramentas", "imagens_ia_log.json")
MODELO = os.environ.get("MODELO_IMAGEM", "gpt-image-2")
PRECO = {"entrada_texto": 5 / 1e6, "entrada_imagem": 10 / 1e6, "saida": 40 / 1e6}   # US$/token (estimativa)
SEM = " No people, no hands, no faces, no text, no letters, no logos, no brands, no characters."

FOTO = {
    "estudante": "Overhead photo of a cozy study desk: open spiral notebook with neat handwritten notes and a simple anatomy sketch, "
                 "pastel highlighters, a ceramic mug of coffee, soft morning window light, lilac and cream tones, photorealistic.",
    "concurso": "Photo of a tidy desk with a stack of plain study books, colorful sticky notes, a pencil and a cup of tea, "
                "calm blue and white tones, soft daylight, photorealistic.",
    "mae_casa": "Photo of a bright home kitchen counter with a wicker basket of fresh vegetables, a small potted herb and a "
                "ceramic dog food bowl on the floor nearby, sage green and wood tones, soft daylight, photorealistic.",
    "empreendedora": "Photo of a small clothing boutique corner: a wooden rack with pastel dresses on hangers and kraft paper "
                     "shipping boxes tied with twine, terracotta and cream tones, soft daylight, photorealistic.",
    "financas": "Photo of a glass jar filled with coins, a small notebook and a pen on a light wooden desk next to a green plant, "
                "mint and cream tones, soft daylight, photorealistic.",
    "bemestar": "Photo of a calm corner by a window: rolled yoga mat, a cup of herbal tea, a lit candle and a pink flower in a vase, "
                "soft pink and cream tones, morning light, photorealistic.",
    "leitura": "Photo of an open book with a cup of coffee and a knitted blanket on a cozy armchair, warm wine and beige tones, "
               "soft lamp light, photorealistic.",
}
FIG = {
    "estudante": "a stack of books, a coffee cup, a pencil, a small star",
    "concurso": "a checklist clipboard, a stopwatch, a stack of books, a trophy",
    "mae_casa": "a cute house, a dog bone, a heart, a shopping basket",
    "empreendedora": "a dress on a hanger, a shopping bag, a parcel box, a heart",
    "financas": "a piggy bank, a coin, a wallet, a growing plant",
    "bemestar": "a water glass, a yoga mat, a flower, a crescent moon",
    "leitura": "an open book, a bookmark, a cup of tea, reading glasses",
}
TEXTURA = {
    "renda": "Seamless delicate white lace pattern over a soft blush pink background, elegant, flat, for a planner cover.",
    "floral": "Loose watercolor floral pattern with peonies and leaves in soft pink and sage on cream paper, elegant planner cover.",
    "xadrez": "Hand-painted gingham plaid pattern in butter yellow and white with visible brush texture, cute planner cover.",
}


def _log():
    try: return json.load(open(LOG))
    except Exception: return []


def chamar(prompt, tamanho="1024x1024", qualidade="medium", transparente=False):
    corpo = {"model": MODELO, "prompt": prompt, "size": tamanho, "quality": qualidade, "n": 1, "output_format": "png"}
    if transparente: corpo["background"] = "transparent"
    req = urllib.request.Request("https://api.openai.com/v1/images/generations", data=json.dumps(corpo).encode(),
                                 headers={"Authorization": "Bearer " + os.environ["OPENAI_API_KEY"], "Content-Type": "application/json"})
    t0 = time.time()
    try: r = json.load(urllib.request.urlopen(req, timeout=300))
    except urllib.error.HTTPError as e: raise SystemExit(f"erro da API: {e.code} {e.read()[:400]!r}")
    u = r.get("usage") or {}; det = u.get("input_tokens_details") or {}
    custo = (det.get("text_tokens", u.get("input_tokens", 0)) * PRECO["entrada_texto"] + det.get("image_tokens", 0) * PRECO["entrada_imagem"]
             + u.get("output_tokens", 0) * PRECO["saida"])
    return base64.b64decode(r["data"][0]["b64_json"]), round(custo, 4), round(time.time() - t0, 1), u


def tirar_verde(png):
    """fundo verde chapado (o modelo não faz fundo transparente) -> transparente; o contorno branco fica"""
    im = Image.open(io.BytesIO(png)).convert("RGBA"); px = im.load()
    for y in range(im.height):
        for x in range(im.width):
            r, g, b, a = px[x, y]
            if g > 120 and g - max(r, b) > 60: px[x, y] = (0, 0, 0, 0)
            elif g > max(r, b) + 25: px[x, y] = (r, (r + b) // 2, b, a)      # borda esverdeada: tira o verde
    out = io.BytesIO(); im.save(out, "PNG"); return out.getvalue()


def recortar_figurinhas(png, pasta, nome):
    """folha com várias figurinhas em fundo transparente -> um PNG por figurinha (componentes do alfa)"""
    im = Image.open(io.BytesIO(png)).convert("RGBA")
    a = im.getchannel("A").point(lambda v: 255 if v > 30 else 0)
    from PIL import ImageFilter
    a = a.filter(ImageFilter.MaxFilter(9))
    vis = set(); w, h = a.size; px = a.load(); partes = []
    for y in range(0, h, 4):
        for x in range(0, w, 4):
            if px[x, y] and (x, y) not in vis:
                pilha = [(x, y)]; x0 = x1 = x; y0 = y1 = y; vis.add((x, y)); n = 0
                while pilha:
                    cx, cy = pilha.pop(); n += 1
                    x0, x1, y0, y1 = min(x0, cx), max(x1, cx), min(y0, cy), max(y1, cy)
                    for dx, dy in ((4, 0), (-4, 0), (0, 4), (0, -4)):
                        nx, ny = cx + dx, cy + dy
                        if 0 <= nx < w and 0 <= ny < h and px[nx, ny] and (nx, ny) not in vis: vis.add((nx, ny)); pilha.append((nx, ny))
                if n > 400: partes.append((x0, y0, x1 + 4, y1 + 4))
    saidas = []
    for k, cx in enumerate(sorted(partes, key=lambda b: (b[1] // 200, b[0]))):
        arq = os.path.join(pasta, f"{nome}-{k + 1}.png"); im.crop(cx).save(arq); saidas.append(arq)
    return saidas


def fazer(tipo, chave):
    os.makedirs(PASTA[tipo], exist_ok=True)
    if tipo == "fotos":
        arq = os.path.join(PASTA[tipo], f"{chave}-1.jpg"); prompt = FOTO[chave] + SEM; kw = {}
    elif tipo == "figurinhas":
        arq = os.path.join(PASTA[tipo], f"{chave}-1.png")
        prompt = (f"A sheet of 4 separate cute flat-illustrated die-cut stickers: {FIG[chave]}. Each sticker has a thick white border, "
                  "soft pastel colors, simple shapes, well spaced apart on a solid flat pure green (#00FF00) background, "
                  "no shadows on the background, no green inside the stickers." + SEM)
        kw = {}
    else:
        arq = os.path.join(PASTA[tipo], f"{chave}.jpg"); prompt = TEXTURA[chave] + SEM; kw = {"tamanho": "1024x1536"}
    if os.path.exists(arq): print(f"{tipo}:{chave} já existe, pulei"); return 0.0
    png, custo, seg, uso = chamar(prompt, **kw)
    if tipo == "figurinhas": print("  recortadas:", len(recortar_figurinhas(tirar_verde(png), PASTA[tipo], chave)))
    else: Image.open(io.BytesIO(png)).convert("RGB").save(arq, quality=86, optimize=True)   # jpg: 10x menor que o png
    log = _log(); log.append({"tipo": tipo, "chave": chave, "modelo": MODELO, "custo_usd_estimado": custo, "segundos": seg, "usage": uso,
                              "quando": time.strftime("%Y-%m-%d %H:%M")}); json.dump(log, open(LOG, "w"), indent=1)
    print(f"{tipo}:{chave} US$ {custo:.4f} em {seg}s  (tokens: {uso})"); return custo


if __name__ == "__main__":
    pedidos = sys.argv[1:]
    if pedidos == ["tudo"]:
        pedidos = [f"fotos:{n}" for n in FOTO] + [f"figurinhas:{n}" for n in FIG] + [f"textura:{n}" for n in TEXTURA]
    total = sum(fazer(*p.split(":")) for p in pedidos)
    print(f"total desta rodada: US$ {total:.4f}; acumulado: US$ {sum(x['custo_usd_estimado'] for x in _log()):.4f}")
