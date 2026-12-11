"""Experimento: enfeite desenhado pelo Claude na hora, quando a palavra pedida não existe na biblioteca.

Desligado por padrão. Liga com ENFEITE_IA_ATIVO=1 (no lançamento: ligado em produção).
Antes de desenhar, a biblioteca é consultada por semelhança (enfeites.reconhecer: sinônimo, plural, diminutivo,
palavra contida, erro de digitação); só desenha se nada servir.

Fluxo de `desenhar_palavra(palavra, tema)`:
  1. já desenhada antes (aprovada ou pendente)? reaproveita, sem chamar a API;
  2. pede o SVG ao Claude, com o guia de estilo, a paleta do tema e 3 enfeites da biblioteca como exemplo (imagens);
  3. sanitiza (svg_enfeite.sanitizar): só formas simples, cores viram papéis do tema;
  4. desenha em PNG e manda para o Claude dar nota (parece o objeto? no estilo? livre de personagem e marca?);
     aceita só com 4 ou mais nas três; se reprovar, um redesenho com a crítica (no máximo 2 desenhos por palavra);
  5. aceito: vai para a fila "pendente" e já pode ser usado no planner e nas figurinhas daquela cliente
     (nome "ia:<id>" em tema.enfeites); reprovado: quem chamou usa o mais parecido, como antes.
Aprovado no admin (`aprovar`), vira parte fixa da biblioteca: a palavra passa a ser reconhecida para todo mundo.

Guardado no Postgres (tabela enfeites_ia) quando existe DATABASE_URL; senão em ENFEITES_IA_DIR
(padrão gerador/registros/enfeites_ia/), um JSON por enfeite (desenvolvimento e testes). Nada da cliente é guardado:
só a palavra (curta, sem números, como no registro de faltantes), o desenho, as notas, o custo e o tempo.
"""
import base64, datetime, hashlib, io, json, os, re, threading, time

from . import banco, svg_enfeite
from .enfeites import CATALOGO, _VAZIAS, _formas, desenhar, palavra_registravel, _normal

ATIVO_VAR = "ENFEITE_IA_ATIVO"
MODELO = os.environ.get("ENFEITE_IA_MODELO", "claude-sonnet-5-5")
EXEMPLOS = ("cha", "gatinho", "planta")
NOTA_MINIMA = 4
MAX_DESENHOS = 2
PRAZO = float(os.environ.get("ENFEITE_IA_PRAZO", "60"))
_trava = threading.Lock()


def ativo():
    return os.environ.get(ATIVO_VAR, "").strip().lower() in ("1", "true", "sim", "ligado")


def pasta(status=""):
    base = os.environ.get("ENFEITES_IA_DIR") or os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "registros", "enfeites_ia")
    p = os.path.join(base, status) if status else base
    os.makedirs(p, exist_ok=True)
    return p


# ===================================================================== guarda (Postgres; arquivos sem DATABASE_URL)
def _id(palavra): return hashlib.sha1(_normal(palavra).encode()).hexdigest()[:10]


_COLUNAS = "id, palavra, status, svg, modelo, nota, desenhos, png_base64, custo_usd, criado_em, decidido_em"


def _do_banco(l):
    if not l: return None
    return {"id": l["id"], "palavra": l["palavra"], "status": l["status"], "svg": l["svg"], "modelo": l["modelo"],
            "nota": l["nota"], "desenhos": l["desenhos"], "png_base64": l["png_base64"],
            "custo_usd": float(l["custo_usd"] or 0),
            "criado": l["criado_em"].isoformat(timespec="seconds") if l["criado_em"] else None,
            "decidido": l["decidido_em"].isoformat(timespec="seconds") if l["decidido_em"] else None}


def _caminho(status, id_): return os.path.join(pasta(status), f"{id_}.json")


def ler(id_):
    if banco.ativo():
        return _do_banco(banco.executar(f"select {_COLUNAS} from enfeites_ia where id = %s", (id_,), um=True))
    for st in ("aprovados", "pendentes", "recusados"):
        p = _caminho(st, id_)
        if os.path.exists(p):
            with open(p, encoding="utf-8") as f: return json.load(f)
    return None


def listar(status="pendentes"):
    if banco.ativo():
        return [_do_banco(l) for l in banco.executar(
            f"select {_COLUNAS} from enfeites_ia where status = %s order by criado_em desc limit 500", (status,), todos=True)]
    out = []
    for nome in sorted(os.listdir(pasta(status))):
        if nome.endswith(".json"):
            with open(os.path.join(pasta(status), nome), encoding="utf-8") as f: out.append(json.load(f))
    return sorted(out, key=lambda e: e.get("criado", ""), reverse=True)


def _salvar(item):
    if banco.ativo():
        from psycopg.types.json import Jsonb
        banco.executar(
            "insert into enfeites_ia (id, palavra, status, svg, modelo, nota, desenhos, png_base64, custo_usd, decidido_em) "
            "values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) on conflict (id) do update set status = excluded.status, "
            "decidido_em = excluded.decidido_em",
            (item["id"], item["palavra"], item["status"], item["svg"], Jsonb(item["modelo"]), Jsonb(item.get("nota")),
             item.get("desenhos"), item.get("png_base64"), item.get("custo_usd"),
             item.get("decidido")))
        _carregar_aprovados.cache = None
        return
    with _trava:
        for st in ("aprovados", "pendentes", "recusados"):
            p = _caminho(st, item["id"])
            if os.path.exists(p) and st != item["status"]: os.remove(p)
        with open(_caminho(item["status"], item["id"]), "w", encoding="utf-8") as f: json.dump(item, f, ensure_ascii=False)
    _carregar_aprovados.cache = None


def decidir(id_, aprovar):
    """admin: aprova (vira biblioteca fixa) ou recusa um pendente. Devolve o item ou None."""
    item = ler(id_)
    if not item: return None
    item["status"] = "aprovados" if aprovar else "recusados"
    item["decidido"] = datetime.datetime.now().isoformat(timespec="seconds")
    _salvar(item); return item


def _carregar_aprovados():
    """palavra -> id dos aprovados. Guardado por 60 s (o admin pode aprovar em outro processo)."""
    cache = getattr(_carregar_aprovados, "cache", None)
    if cache is None or time.monotonic() - cache[0] > 60:
        _carregar_aprovados.cache = cache = (time.monotonic(), {_normal(e["palavra"]): e["id"] for e in listar("aprovados")})
    return cache[1]


def _candidatas(palavra):
    """a palavra, as formas dela e cada palavra de uma expressão ("capivara de chapéu" -> capivara)"""
    p = _normal(palavra)
    partes = [w for w in p.replace("-", " ").split() if w not in _VAZIAS and len(w) >= 3]
    out = []
    for w in [p] + partes: out += _formas(w)
    return list(dict.fromkeys(out))


def reconhecer_ia(palavra):
    """palavra -> 'ia:<id>' se já existe um enfeite aprovado para ela (parte fixa da biblioteca), também por plural,
    diminutivo ou palavra contida"""
    aprovados = _carregar_aprovados()
    id_ = next((aprovados[c] for c in _candidatas(palavra) if c in aprovados), None)
    return f"ia:{id_}" if id_ else None


_MODELOS = {}


def modelo_de(nome):
    """'ia:<id>' -> modelo sanitizado (para desenhar) ou None. Recusado no admin continua desenhando nas receitas que
    já o usam (prévia = PDF final); só deixa de ser oferecido para pedidos novos."""
    if not nome.startswith("ia:"): return None
    id_ = nome.split(":", 1)[1]
    if id_ not in _MODELOS:
        item = ler(id_)
        if not item: return None
        _MODELOS[id_] = item["modelo"]
    return _MODELOS[id_]


# ===================================================================== imagens
def png_de(desenho, lado=360):
    """desenho(c, cx, cy, s) num quadrado branco -> PNG (bytes)"""
    import pypdfium2 as pdfium
    from reportlab.pdfgen.canvas import Canvas
    b = io.BytesIO(); c = Canvas(b, pagesize=(120, 120)); desenho(c, 60, 60, 50); c.save()
    from .verificar import TRAVA_PDFIUM
    with TRAVA_PDFIUM:   # o pdfium não aceita duas threads ao mesmo tempo (derruba o processo)
        img = pdfium.PdfDocument(b.getvalue())[0].render(scale=lado / 120).to_pil()
    out = io.BytesIO(); img.save(out, "PNG"); return out.getvalue()


def png_modelo(modelo, tema, lado=360):
    return png_de(lambda c, cx, cy, s: svg_enfeite.desenhar_svg(c, modelo, cx, cy, s, tema), lado)


def png_biblioteca(nome, tema, lado=360):
    return png_de(lambda c, cx, cy, s: desenhar(c, nome, cx, cy, s, tema), lado)


def _img(png): return {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": base64.b64encode(png).decode()}}


# ===================================================================== chamadas
GUIA = """Você desenha enfeites para os planners digitais da Plannita (público: meninas e mulheres a partir de 13 anos).
Guia de estilo, igual aos enfeites das imagens de exemplo:
- desenho chapado, fofo e simples: formas arredondadas e grandes, de 4 a 15 formas no total;
- reconhecível de longe, num tamanho pequeno (vai em cantos de página e figurinhas): silhueta clara, de frente ou de lado;
- só as cores da paleta que eu mandar (cada cor pelo código #RRGGBB exato). Nada de gradiente, sombra, textura,
  contorno preto grosso, texto, letras ou números;
- nunca pessoas, rostos humanos, personagens conhecidos, mascotes ou marcas. Bichos e objetos podem ter um rostinho
  simples (dois olhinhos e bochecha), como nos exemplos, se combinar.
Formato: devolva SÓ o SVG, começando em <svg e terminando em </svg>, com viewBox="0 0 100 100", o desenho centralizado
ocupando uns 80% do quadro. Use só <g>, <path>, <circle>, <ellipse>, <rect> e <polygon>, com atributos fill, stroke,
stroke-width e transform. Nada de style, class, id, defs, script, link, imagem, texto ou fonte. Máximo de 40 formas."""

SCHEMA_NOTA = {"type": "object", "additionalProperties": False,
               "required": ["o_que_voce_ve", "parece_o_objeto", "no_estilo", "livre_de_personagem_e_marca", "o_que_melhorar"],
               "properties": {
                   "o_que_voce_ve": {"type": "string", "description": "o que o desenho parece, em poucas palavras, antes de pensar na palavra pedida"},
                   "parece_o_objeto": {"type": "integer", "description": "1 a 5: alguém reconhece a palavra pedida sem legenda?"},
                   "no_estilo": {"type": "integer", "description": "1 a 5: combina com os exemplos (chapado, arredondado, simples, fofo)?"},
                   "livre_de_personagem_e_marca": {"type": "integer", "description": "5 = genérico; 1 = lembra claramente um personagem, mascote ou marca"},
                   "o_que_melhorar": {"type": "string", "description": "uma frase para quem for redesenhar"}}}


def _cliente():
    import anthropic
    return anthropic.Anthropic(max_retries=1)


def _chamar(cliente, system, conteudo, max_tokens, schema=None, esforco="medium", timeout=60):
    from .ia import COM_FALLBACK, custo
    kw = dict(model=MODELO, max_tokens=max_tokens, system=system, messages=[{"role": "user", "content": conteudo}],
              thinking={"type": "adaptive"}, timeout=timeout,
              output_config={"effort": esforco, **({"format": {"type": "json_schema", "schema": schema}} if schema else {})})
    t0 = time.monotonic()
    if MODELO in COM_FALLBACK:
        r = cliente.beta.messages.create(betas=["server-side-fallback-2026-07-01"], fallbacks="default", **kw)
    else:
        r = cliente.messages.create(**kw)
    u = r.usage
    gasto = custo(MODELO, u.input_tokens, u.output_tokens, u.cache_read_input_tokens or 0, u.cache_creation_input_tokens or 0)
    texto = next((b.text for b in r.content if b.type == "text"), "") if r.stop_reason == "end_turn" else ""
    return texto, gasto, round(time.monotonic() - t0, 2), r.stop_reason


def _exemplos(tema):
    return [png_biblioteca(n, tema) for n in EXEMPLOS]


def _pedir_svg(cliente, palavra, tema, exemplos, critica=None):
    paleta = svg_enfeite.hex_dos_papeis(tema)
    cores = ", ".join(paleta[p] for p in ("marca", "a0", "a1", "a2", "a3", "a4", "a5", "tinta", "papel"))
    conteudo = []
    for nome, png in zip(EXEMPLOS, exemplos):
        conteudo += [{"type": "text", "text": f"Exemplo da biblioteca: {CATALOGO[nome][1]}"}, _img(png)]
    pedido = (f"Desenhe o enfeite: {palavra}.\nPaleta (use só estas cores): {cores}. A última é o papel (quase branco): "
              "use só para detalhes claros, nunca como cor principal. A penúltima é a cor escura (olhinhos, detalhes finos).")
    if critica: pedido += f"\n\nA tentativa anterior foi reprovada: {critica}\nRedesenhe corrigindo isso."
    conteudo.append({"type": "text", "text": pedido})
    texto, gasto, seg, parada = _chamar(cliente, GUIA, conteudo, 6000)
    m = re.search(r"<svg[\s\S]*?</svg>", texto or "")
    return (m.group(0) if m else None), gasto, seg, parada


def _dar_nota(cliente, palavra, png, exemplos):
    conteudo = [{"type": "text", "text": "Exemplos do estilo da biblioteca:"}] + [_img(p) for p in exemplos] + [
        {"type": "text", "text": f"Enfeite novo, desenhado para a palavra \"{palavra}\". Avalie com rigor: ele vai para o "
                                 "planner de uma cliente. Primeiro diga o que você vê, depois dê as notas."}, _img(png)]
    system = ("Você avalia enfeites desenhados para planners digitais. Seja exigente: nota 4 ou 5 só quando o desenho "
              "está realmente bom. Um desenho que só lembra vagamente o objeto leva 3 ou menos.")
    texto, gasto, seg, parada = _chamar(cliente, system, conteudo, 3000, SCHEMA_NOTA, esforco="low")
    try:
        nota = json.loads(texto)
    except ValueError:
        nota = None
    return nota, gasto, seg


def _aprovado(nota):
    return bool(nota) and all(nota.get(k, 0) >= NOTA_MINIMA for k in ("parece_o_objeto", "no_estilo", "livre_de_personagem_e_marca"))


class Resultado(dict):
    """{aceito, nome ('ia:<id>' ou None), palavra, notas, custo_usd, segundos, desenhos, motivo, reaproveitado}"""


def desenhar_palavra(palavra, tema, cliente=None, prazo=PRAZO, forcar=False):
    """forcar=True desenha mesmo desligado (testes e ferramenta de teste)."""
    r = Resultado(aceito=False, nome=None, palavra=_normal(palavra), notas=[], custo_usd=0.0, segundos=0.0,
                  desenhos=0, motivo="", reaproveitado=False, png=None)
    if not (ativo() or forcar): r["motivo"] = "recurso desligado"; return r
    if not palavra_registravel(palavra): r["motivo"] = "palavra não aceita"; return r
    id_ = _id(palavra); antigo = ler(id_)
    if antigo:  # já desenhada: reaproveita (recusada no admin não volta)
        r.update(reaproveitado=True, aceito=antigo["status"] != "recusados", nome=f"ia:{id_}" if antigo["status"] != "recusados" else None,
                 motivo="já desenhada antes" if antigo["status"] != "recusados" else "recusada no admin")
        return r
    t0 = time.monotonic(); cliente = cliente or _cliente(); exemplos = _exemplos(tema); critica = None
    paleta = svg_enfeite.paleta_papeis(tema)
    while r["desenhos"] < MAX_DESENHOS and time.monotonic() - t0 < prazo:
        r["desenhos"] += 1
        try:
            svg, gasto, _, parada = _pedir_svg(cliente, palavra, tema, exemplos, critica)
        except Exception as e:  # API fora: fica o mais parecido, sem a cliente perceber
            r["motivo"] = f"API: {type(e).__name__}"; break
        r["custo_usd"] += gasto
        if not svg: critica = f"não veio um SVG (parada: {parada})"; r["notas"].append({"erro": critica}); continue
        try:
            modelo = svg_enfeite.sanitizar(svg, paleta)
        except svg_enfeite.SvgRecusado as e:
            critica = f"o SVG foi recusado pela checagem: {e}"; r["notas"].append({"erro": critica}); continue
        png = png_modelo(modelo, tema)
        try:
            nota, gasto, _ = _dar_nota(cliente, palavra, png, exemplos)
        except Exception as e:
            r["motivo"] = f"API: {type(e).__name__}"; break
        r["custo_usd"] += gasto; r["notas"].append(nota or {"erro": "nota ilegível"}); r["png"] = png
        if _aprovado(nota):
            item = {"id": id_, "palavra": _normal(palavra), "status": "pendentes", "svg": svg, "modelo": modelo,
                    "nota": nota, "desenhos": r["desenhos"], "custo_usd": round(r["custo_usd"], 4), "criado": datetime.datetime.now().isoformat(timespec="seconds"),
                    "png_base64": base64.b64encode(png_modelo(modelo, None, 240)).decode()}
            _salvar(item); r.update(aceito=True, nome=f"ia:{id_}", motivo="aceito")
            break
        critica = (nota or {}).get("o_que_melhorar") or "nota baixa"
    if not r["aceito"] and not r["motivo"]: r["motivo"] = "reprovado na nota" if r["notas"] else "sem desenho"
    r["custo_usd"] = round(r["custo_usd"], 4); r["segundos"] = round(time.monotonic() - t0, 1)
    return r


def palavras_faltando(pedidas):
    """palavras pedidas que nem a biblioteca (por semelhança) nem os aprovados da IA cobrem: as que vale desenhar (até 2)"""
    from .enfeites import resolver
    _, falta = resolver(pedidas or [])
    out, vistas = [], set()
    for w in falta:   # "capivara" e "capivaras" são uma palavra só
        formas = set(_candidatas(w))
        if formas & vistas or reconhecer_ia(w) or not palavra_registravel(w): continue
        out.append(w); vistas |= formas
    return out[:2]


def _desenhar_seguro(w, tema, cliente):
    try:
        return desenhar_palavra(w, tema, cliente)
    except Exception as e:  # nunca derruba o pedido
        return Resultado(aceito=False, nome=None, palavra=w, motivo=f"erro: {type(e).__name__}", custo_usd=0.0)


def _tema_parcial(texto):
    """Do JSON da receita ainda chegando (streaming), o objeto "tema" assim que a lista enfeites_pedidos fecha.
    O schema põe o tema primeiro e enfeites_pedidos perto do fim dele. None enquanto não deu para ler."""
    m = re.search(r'"enfeites_pedidos"\s*:\s*\[', texto)
    if not m: return None
    dentro, esc = False, False
    for i in range(m.end(), len(texto)):
        ch = texto[i]
        if esc: esc = False; continue
        if ch == "\\": esc = True; continue
        if ch == '"': dentro = not dentro; continue
        if ch == "]" and not dentro:
            try:
                return (json.loads(texto[: i + 1] + "}}") or {}).get("tema")
            except ValueError:
                return None
    return None


class Antecipado:
    """Desenha os enfeites que faltam ENQUANTO a receita ainda está sendo escrita (ia.gerar_receita chama ver_texto a
    cada pedaço do streaming). Assim o tempo do desenho não se soma ao da receita. O prazo de cada palavra continua."""

    def __init__(self, cliente=None, prazo=PRAZO):
        self.cliente, self.prazo, self.futuros, self.t0, self._visto = cliente, prazo, {}, None, False

    def ver_texto(self, texto):
        if self._visto or not ativo(): return
        tm = _tema_parcial(texto)
        if tm is None: return
        self._visto = True
        self.comecar(tm.get("enfeites_pedidos") or [], tm)

    def comecar(self, pedidas, tema_ia=None):
        from concurrent.futures import ThreadPoolExecutor
        from .tema import tema_da_receita
        falta = palavras_faltando(pedidas)
        if not falta: return
        limpo = {k: v for k, v in (tema_ia or {}).items() if v not in ("", [], None) and k not in ("enfeites_pedidos", "enfeites")}
        try:
            tema = tema_da_receita(limpo or {"base": "plannita"})
        except Exception:
            tema = tema_da_receita({"base": "plannita"})
        self.t0 = time.monotonic()
        ex = ThreadPoolExecutor(max_workers=2, thread_name_prefix="enfeite")
        for w in falta: self.futuros[w] = ex.submit(_desenhar_seguro, w, tema, self.cliente)
        ex.shutdown(wait=False)

    def resultados(self):
        """espera o que começou, até o prazo. Palavra que passou do prazo fica de fora (o desenho termina sozinho e cai
        na fila, para a próxima cliente)."""
        from concurrent.futures import TimeoutError as Esgotado
        out = {}
        for w, f in self.futuros.items():
            resto = max(0.1, self.prazo + 2 - (time.monotonic() - (self.t0 or time.monotonic())))
            try:
                out[w] = f.result(timeout=resto)
            except Esgotado:
                out[w] = Resultado(aceito=False, nome=None, palavra=w, motivo="passou do prazo", custo_usd=0.0)
        return out


def completar_receita(receita, cliente=None, antecipado=None):
    """Com o recurso ligado: para cada palavra pedida sem enfeite (até 2), usa o desenho que já começou em paralelo
    (antecipado) ou desenha agora. Aceito entra na frente de tema.enfeites (máx. 3). Devolve a lista de Resultados
    (inclui o custo de tudo o que foi desenhado). Nunca falha: se não der, a receita fica como estava."""
    from .tema import tema_da_receita
    if not ativo(): return []
    tm = receita.setdefault("tema", {})
    falta = palavras_faltando(tm.get("enfeites_pedidos") or [])
    novos = [reconhecer_ia(w) for w in (tm.get("enfeites_pedidos") or []) if reconhecer_ia(w)]
    prontos = antecipado.resultados() if antecipado else {}
    res = list(prontos.values())
    tema = None
    for w in falta:
        x = prontos.get(w)
        if x is None:
            tema = tema or tema_da_receita(tm)
            x = _desenhar_seguro(w, tema, cliente); res.append(x)
        if x.get("aceito"): novos.append(x["nome"])
    if novos:
        tm["enfeites"] = list(dict.fromkeys(novos + list(tm.get("enfeites") or [])))[:3]
    return res
