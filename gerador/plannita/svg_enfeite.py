"""Enfeite em SVG (desenhado pela IA): sanitizar e desenhar com o mesmo motor da biblioteca.

O SVG aceito é pequeno e simples: só path, circle, ellipse, rect, polygon e g, em viewBox 0 0 100 100.
Nada de script, link, imagem, texto, fonte, gradiente, filtro, estilo ou referência externa.

As cores viram PAPÉIS ("a0".."a5" = acentos do tema, "marca", "tinta", "papel"): o enfeite guardado se repinta com o
tema de cada cliente, como os da biblioteca. Desenhado por `desenhar_svg(c, modelo, cx, cy, s, tema, i, contorno)`,
com o contorno de figurinha igual ao dos outros enfeites.
"""
import math, re
import xml.etree.ElementTree as ET

from .cores import H, distancia

TAGS = {"svg", "g", "path", "circle", "ellipse", "rect", "polygon"}
ATRIBUTOS = {"svg": {"viewBox", "width", "height", "xmlns", "version"},
             "g": {"fill", "stroke", "stroke-width", "transform", "opacity"},
             "path": {"d", "fill", "stroke", "stroke-width", "stroke-linecap", "stroke-linejoin", "transform", "fill-rule", "opacity"},
             "circle": {"cx", "cy", "r", "fill", "stroke", "stroke-width", "transform", "opacity"},
             "ellipse": {"cx", "cy", "rx", "ry", "fill", "stroke", "stroke-width", "transform", "opacity"},
             "rect": {"x", "y", "width", "height", "rx", "ry", "fill", "stroke", "stroke-width", "transform", "opacity"},
             "polygon": {"points", "fill", "stroke", "stroke-width", "stroke-linejoin", "transform", "opacity"}}
MAX_BYTES = 12000
MAX_ELEMENTOS = 60
PAPEIS = ["a0", "a1", "a2", "a3", "a4", "a5", "marca", "tinta", "papel"]


class SvgRecusado(ValueError):
    pass


# ===================================================================== sanitizar
def _tag(el): return el.tag.split("}")[-1]


def _cor(v, paleta):
    """'#abc', '#aabbcc' ou 'none' -> papel mais perto na paleta (ou 'none')"""
    v = (v or "").strip().lower()
    if v in ("", "none", "transparent"): return "none"
    if not re.fullmatch(r"#[0-9a-f]{3}|#[0-9a-f]{6}", v): raise SvgRecusado(f"cor fora do formato #RRGGBB: {v[:20]}")
    if len(v) == 4: v = "#" + "".join(ch * 2 for ch in v[1:])
    cor = H(v)
    return min(paleta, key=lambda papel: distancia(paleta[papel], cor))


def sanitizar(svg, paleta):
    """svg (texto) + paleta {papel: Color} -> modelo limpo (dict). Levanta SvgRecusado se não der para usar."""
    if not isinstance(svg, str) or not svg.strip(): raise SvgRecusado("vazio")
    if len(svg.encode()) > MAX_BYTES: raise SvgRecusado(f"grande demais ({len(svg.encode())} bytes)")
    baixo = svg.lower()
    for proibido in ("<!doctype", "<!entity", "<?xml-stylesheet", "<script", "javascript:", "href", "<image", "<text",
                     "<style", "<foreignobject", "gradient", "<filter", "<use", "url(", "@import", "<font", "<pattern", "<mask", "<clippath"):
        if proibido in baixo: raise SvgRecusado(f"tem '{proibido}'")
    try:
        raiz = ET.fromstring(svg.strip())
    except ET.ParseError as e:
        raise SvgRecusado(f"SVG mal formado ({e})")
    if _tag(raiz) != "svg": raise SvgRecusado("a raiz não é <svg>")
    vb = [float(x) for x in re.split(r"[\s,]+", (raiz.get("viewBox") or "0 0 100 100").strip())]
    if len(vb) != 4 or vb[2] <= 0 or vb[3] <= 0: raise SvgRecusado("viewBox inválido")
    elementos = []

    def visitar(el, herdado):
        tg = _tag(el)
        if tg not in TAGS: raise SvgRecusado(f"elemento não aceito: <{tg}>")
        for a in el.attrib:
            nome = a.split("}")[-1]
            if nome not in ATRIBUTOS[tg] or nome.startswith("on"): raise SvgRecusado(f"atributo não aceito em <{tg}>: {nome}")
        st = dict(herdado)
        for k in ("fill", "stroke", "stroke-width", "opacity"):
            if el.get(k) is not None: st[k] = el.get(k)
        st["transform"] = herdado.get("transform", []) + ([el.get("transform")] if el.get("transform") else [])
        if tg in ("svg", "g"):
            for filho in el: visitar(filho, st)
            return
        if len(list(el)): raise SvgRecusado(f"<{tg}> com filhos")
        if (el.text or "").strip(): raise SvgRecusado("texto dentro do desenho")
        geo = {k: el.get(k) for k in ATRIBUTOS[tg] if el.get(k) is not None and k not in ("fill", "stroke", "stroke-width", "opacity", "transform")}
        elementos.append({"tipo": tg, "geo": geo, "fill": _cor(st.get("fill", "#000000"), paleta),
                          "stroke": _cor(st.get("stroke", "none"), paleta), "sw": float(st.get("stroke-width") or 1),
                          "opacity": float(st.get("opacity") or 1), "transform": st["transform"]})
        if len(elementos) > MAX_ELEMENTOS: raise SvgRecusado(f"mais de {MAX_ELEMENTOS} elementos")

    visitar(raiz, {})
    if not elementos: raise SvgRecusado("sem formas")
    modelo = {"viewBox": vb, "elementos": elementos}
    subcaminhos(modelo)            # valida a geometria agora (path malformado é recusado aqui, não no PDF)
    return modelo


# ===================================================================== geometria: tudo vira curvas de Bézier
_NUM = re.compile(r"[-+]?(?:\d*\.\d+|\d+\.?)(?:[eE][-+]?\d+)?")


def _numeros(s): return [float(x) for x in _NUM.findall(s or "")]


def _arco(x1, y1, rx, ry, phi, fa, fs, x2, y2):
    """arco elíptico do SVG -> lista de curvas (c1, c2, fim)"""
    if rx == 0 or ry == 0 or (x1 == x2 and y1 == y2): return [((x1, y1), (x2, y2), (x2, y2))]
    rx, ry = abs(rx), abs(ry); ph = math.radians(phi); cp, sp = math.cos(ph), math.sin(ph)
    dx, dy = (x1 - x2) / 2, (y1 - y2) / 2
    x1p, y1p = cp * dx + sp * dy, -sp * dx + cp * dy
    lam = (x1p / rx) ** 2 + (y1p / ry) ** 2
    if lam > 1: rx, ry = rx * math.sqrt(lam), ry * math.sqrt(lam)
    num = rx * rx * ry * ry - rx * rx * y1p * y1p - ry * ry * x1p * x1p
    den = rx * rx * y1p * y1p + ry * ry * x1p * x1p
    co = math.sqrt(max(0, num / den)) * (-1 if fa == fs else 1)
    cxp, cyp = co * rx * y1p / ry, -co * ry * x1p / rx
    cx, cy = cp * cxp - sp * cyp + (x1 + x2) / 2, sp * cxp + cp * cyp + (y1 + y2) / 2

    def ang(ux, uy, vx, vy):
        a = math.atan2(ux * vy - uy * vx, ux * vx + uy * vy); return a
    t1 = ang(1, 0, (x1p - cxp) / rx, (y1p - cyp) / ry)
    dt = ang((x1p - cxp) / rx, (y1p - cyp) / ry, (-x1p - cxp) / rx, (-y1p - cyp) / ry)
    if not fs and dt > 0: dt -= 2 * math.pi
    elif fs and dt < 0: dt += 2 * math.pi
    n = max(1, int(math.ceil(abs(dt) / (math.pi / 2)))); d = dt / n; k = 4 / 3 * math.tan(d / 4); out = []

    def pt(t): return (cx + rx * math.cos(t) * cp - ry * math.sin(t) * sp, cy + rx * math.cos(t) * sp + ry * math.sin(t) * cp)

    def dv(t): return (-rx * math.sin(t) * cp - ry * math.cos(t) * sp, -rx * math.sin(t) * sp + ry * math.cos(t) * cp)
    for j in range(n):
        a, b = t1 + j * d, t1 + (j + 1) * d
        pa, pb, da, db = pt(a), pt(b), dv(a), dv(b)
        out.append(((pa[0] + k * da[0], pa[1] + k * da[1]), (pb[0] - k * db[0], pb[1] - k * db[1]), pb))
    return out


def _path(d):
    """atributo d -> lista de subcaminhos [(início, [(c1, c2, fim)...], fechado)]"""
    toks = re.findall(r"[MmLlHhVvCcSsQqTtAaZz]|[-+]?(?:\d*\.\d+|\d+\.?)(?:[eE][-+]?\d+)?", d or "")
    if not toks or toks[0] not in "Mm": raise SvgRecusado("path sem M no começo")
    subs, atual, x, y, sx, sy = [], None, 0.0, 0.0, 0.0, 0.0
    cmd, i, ult_c, ult_q = None, 0, None, None

    def num():
        nonlocal i
        if i >= len(toks) or re.fullmatch(r"[A-Za-z]", toks[i]): raise SvgRecusado("path com números faltando")
        v = float(toks[i]); i += 1; return v

    def flag():
        nonlocal i
        t = toks[i] if i < len(toks) else ""
        if t in ("0", "1"): i += 1; return int(t)
        if re.fullmatch(r"[01]\d*\.?\d*", t):           # flags coladas: "01" ou "1 1" ou "11.5"
            toks[i] = t[1:]; return int(t[0])
        raise SvgRecusado("arco com flag inválida")

    def linha(nx, ny):
        atual[1].append(((x, y), (nx, ny), (nx, ny)))
    while i < len(toks):
        if re.fullmatch(r"[A-Za-z]", toks[i]): cmd = toks[i]; i += 1
        elif cmd is None: raise SvgRecusado("path inválido")
        rel = cmd.islower(); C = cmd.upper(); ox, oy = (x, y) if rel else (0.0, 0.0)
        if C == "Z":
            if atual: atual[2] = True; x, y = sx, sy
            ult_c = ult_q = None
            if i < len(toks) and not re.fullmatch(r"[A-Za-z]", toks[i]): cmd = "l" if rel else "L"
            continue
        if C == "M":
            x, y = ox + num(), oy + num(); sx, sy = x, y; atual = [(x, y), [], False]; subs.append(atual)
            cmd = "l" if rel else "L"; ult_c = ult_q = None; continue
        if atual is None: raise SvgRecusado("path sem M")
        if C == "L": nx, ny = ox + num(), oy + num(); linha(nx, ny); x, y = nx, ny; ult_c = ult_q = None
        elif C == "H": nx = (x if rel else 0) + num(); linha(nx, y); x = nx; ult_c = ult_q = None
        elif C == "V": ny = (y if rel else 0) + num(); linha(x, ny); y = ny; ult_c = ult_q = None
        elif C in "CS":
            if C == "C": c1 = (ox + num(), oy + num())
            else: c1 = (2 * x - ult_c[0], 2 * y - ult_c[1]) if ult_c else (x, y)
            c2 = (ox + num(), oy + num()); fim = (ox + num(), oy + num())
            atual[1].append((c1, c2, fim)); ult_c, ult_q = c2, None; x, y = fim
        elif C in "QT":
            if C == "Q": q = (ox + num(), oy + num())
            else: q = (2 * x - ult_q[0], 2 * y - ult_q[1]) if ult_q else (x, y)
            fim = (ox + num(), oy + num())
            atual[1].append(((x + 2 / 3 * (q[0] - x), y + 2 / 3 * (q[1] - y)),
                             (fim[0] + 2 / 3 * (q[0] - fim[0]), fim[1] + 2 / 3 * (q[1] - fim[1])), fim))
            ult_q, ult_c = q, None; x, y = fim
        elif C == "A":
            rx, ry, phi = num(), num(), num(); fa, fs = flag(), flag(); nx, ny = ox + num(), oy + num()
            atual[1] += _arco(x, y, rx, ry, phi, fa, fs, nx, ny); x, y = nx, ny; ult_c = ult_q = None
        else:
            raise SvgRecusado(f"comando de path não aceito: {cmd}")
    return [tuple(s) for s in subs]


def _elipse(cx, cy, rx, ry):
    k = 0.5523
    return [((cx + rx, cy), [((cx + rx, cy + k * ry), (cx + k * rx, cy + ry), (cx, cy + ry)),
                             ((cx - k * rx, cy + ry), (cx - rx, cy + k * ry), (cx - rx, cy)),
                             ((cx - rx, cy - k * ry), (cx - k * rx, cy - ry), (cx, cy - ry)),
                             ((cx + k * rx, cy - ry), (cx + rx, cy - k * ry), (cx + rx, cy))], True)]


def _f(geo, k, padrao=0.0):
    try:
        return float(geo.get(k, padrao))
    except (TypeError, ValueError):
        raise SvgRecusado(f"número inválido em {k}")


def _geometria(el):
    g, tg = el["geo"], el["tipo"]
    if tg == "circle": r = _f(g, "r"); return _elipse(_f(g, "cx"), _f(g, "cy"), r, r)
    if tg == "ellipse": return _elipse(_f(g, "cx"), _f(g, "cy"), _f(g, "rx"), _f(g, "ry"))
    if tg == "polygon":
        n = _numeros(g.get("points"))
        if len(n) < 6: raise SvgRecusado("polygon com menos de 3 pontos")
        pts = list(zip(n[0::2], n[1::2]))
        return [(pts[0], [(p, p, p) for p in pts[1:]], True)]
    if tg == "rect":
        x, y, w, h = _f(g, "x"), _f(g, "y"), _f(g, "width"), _f(g, "height")
        rx = min(_f(g, "rx", _f(g, "ry", 0)), w / 2); ry = min(_f(g, "ry", rx), h / 2)
        if rx <= 0:
            return [((x, y), [((x + w, y),) * 3, ((x + w, y + h),) * 3, ((x, y + h),) * 3], True)]
        k = 0.5523
        return [((x + rx, y), [((x + w - rx, y),) * 3,
                               ((x + w - rx + k * rx, y), (x + w, y + ry - k * ry), (x + w, y + ry)),
                               ((x + w, y + h - ry),) * 3,
                               ((x + w, y + h - ry + k * ry), (x + w - rx + k * rx, y + h), (x + w - rx, y + h)),
                               ((x + rx, y + h),) * 3,
                               ((x + rx - k * rx, y + h), (x, y + h - ry + k * ry), (x, y + h - ry)),
                               ((x, y + ry),) * 3,
                               ((x, y + ry - k * ry), (x + rx - k * rx, y), (x + rx, y))], True)]
    return _path(g.get("d"))


def _matriz(tr):
    """lista de 'transform' (do mais de fora para o de dentro) -> matriz afim (a, b, c, d, e, f)"""
    M = (1, 0, 0, 1, 0, 0)

    def mul(m, n):
        a, b, c, d, e, f = m; a2, b2, c2, d2, e2, f2 = n
        return (a * a2 + c * b2, b * a2 + d * b2, a * c2 + c * d2, b * c2 + d * d2, a * e2 + c * f2 + e, b * e2 + d * f2 + f)
    for t in tr:
        for nome, args in re.findall(r"(\w+)\s*\(([^)]*)\)", t):
            v = _numeros(args)
            if nome == "translate": n = (1, 0, 0, 1, v[0], v[1] if len(v) > 1 else 0)
            elif nome == "scale": n = (v[0], 0, 0, v[1] if len(v) > 1 else v[0], 0, 0)
            elif nome == "rotate":
                a = math.radians(v[0]); co, si = math.cos(a), math.sin(a)
                n = (co, si, -si, co, 0, 0)
                if len(v) == 3: n = mul(mul((1, 0, 0, 1, v[1], v[2]), n), (1, 0, 0, 1, -v[1], -v[2]))
            elif nome == "matrix" and len(v) == 6: n = tuple(v)
            else: raise SvgRecusado(f"transform não aceito: {nome}")
            M = mul(M, n)
    return M


def subcaminhos(modelo):
    """modelo -> lista de (subcaminhos em coordenadas -1..1 com y para cima, elemento)"""
    x0, y0, w, h = modelo["viewBox"]; lado = max(w, h); cx, cy = x0 + w / 2, y0 + h / 2; out = []
    for el in modelo["elementos"]:
        a, b, c, d, e, f = _matriz(el["transform"])

        def T(p):
            X, Y = a * p[0] + c * p[1] + e, b * p[0] + d * p[1] + f
            return ((X - cx) / (lado / 2), -(Y - cy) / (lado / 2))
        subs = [(T(ini), [(T(c1), T(c2), T(fim)) for c1, c2, fim in segs], fech) for ini, segs, fech in _geometria(el)]
        out.append((subs, el))
    return out


# ===================================================================== desenhar
def cores_do_tema(tema):
    if tema is None:
        base = ["#F4A6B8", "#F9D77E", "#9ED9C7", "#B9A6E8", "#A9CFE8", "#F7C59F"]
        return {**{f"a{k}": H(c) for k, c in enumerate(base)}, "marca": H("#E8789A"), "tinta": H("#4A3426"), "papel": H("#FFFFFF")}
    ac = list(getattr(tema, "paleta", tema.acentos)) * 2
    return {**{f"a{k}": ac[k] for k in range(6)}, "marca": tema.marca, "tinta": tema.tinta, "papel": tema.papel}


def desenhar_svg(c, modelo, cx, cy, s, tema=None, i=0, contorno=None, ang=0):
    """s = meio tamanho (o desenho ocupa de -s a s), como os enfeites da biblioteca"""
    cores = cores_do_tema(tema)
    if i:  # variação: gira os acentos, como k.livre(i) nos outros enfeites
        gira = {f"a{k}": cores[f"a{(k + i) % 6}"] for k in range(6)}; cores.update(gira)
    itens = subcaminhos(modelo)

    def caminho(subs):
        p = c.beginPath()
        for ini, segs, fech in subs:
            p.moveTo(ini[0] * s, ini[1] * s)
            for c1, c2, fim in segs: p.curveTo(c1[0] * s, c1[1] * s, c2[0] * s, c2[1] * s, fim[0] * s, fim[1] * s)
            if fech: p.close()
        return p
    c.saveState(); c.translate(cx, cy)
    if ang: c.rotate(ang)
    if contorno is not None:   # figurinha: um contorno único em volta de tudo
        lw = max(0.8, s * 0.07)
        c.saveState(); c.setFillColor(contorno); c.setStrokeColor(contorno); c.setLineWidth(lw * 4); c.setLineJoin(1); c.setLineCap(1)
        for subs, el in itens: c.drawPath(caminho(subs), fill=1 if el["fill"] != "none" else 0, stroke=1)
        c.restoreState()
    for subs, el in itens:
        c.saveState()
        if el["opacity"] < 1: c.setFillAlpha(el["opacity"]); c.setStrokeAlpha(el["opacity"])
        preenche = el["fill"] != "none"; traca = el["stroke"] != "none"
        if preenche: c.setFillColor(cores[el["fill"]])
        if traca:
            c.setStrokeColor(cores[el["stroke"]]); c.setLineWidth(max(0.4, el["sw"] / 100 * 2 * s)); c.setLineCap(1); c.setLineJoin(1)
        if preenche or traca: c.drawPath(caminho(subs), fill=1 if preenche else 0, stroke=1 if traca else 0, fillMode=1)
        c.restoreState()
    c.restoreState()


def paleta_papeis(tema):
    """papel -> Color, para o sanitizador encaixar as cores do SVG"""
    return cores_do_tema(tema)


def hex_dos_papeis(tema):
    cores = cores_do_tema(tema)
    return {p: "#%02X%02X%02X" % tuple(int(round(v * 255)) for v in (cores[p].red, cores[p].green, cores[p].blue)) for p in PAPEIS}

