"""Teste do experimento do enfeite desenhado na hora (chamadas pagas: confira o teto).

    python -m ferramentas.testar_enfeite_ia --saida DIR [--teto 2.8] [--base plannita] palavra1 palavra2 ...

Desenha cada palavra (fila própria em DIR/fila), monta DIR/folha.png com 5 enfeites da biblioteca e os desenhos,
notas, custo e tempo, e grava DIR/resultados.json. Para quando o gasto passa do teto.
"""
import argparse, io, json, os, threading, time
from concurrent.futures import ThreadPoolExecutor

from PIL import Image, ImageDraw, ImageFont

BIBLIOTECA = ("girassol", "gatinho", "cafe", "morango", "aviao")


def _fonte(tam):
    for p in ("/System/Library/Fonts/Supplemental/Arial.ttf", "/System/Library/Fonts/Helvetica.ttc"):
        if os.path.exists(p): return ImageFont.truetype(p, tam)
    return ImageFont.load_default()


def folha(res, tema, saida):
    from plannita import enfeite_ia
    from plannita.enfeites import CATALOGO
    L, cols = 220, 5; topo = 70
    linhas_d = (len(res) + cols - 1) // cols
    W = cols * L + 40; H = topo + 40 + (L + 70) + 50 + linhas_d * (L + 96) + 60
    img = Image.new("RGB", (W, H), "#FFFDFB"); d = ImageDraw.Draw(img)
    f1, f2, f3 = _fonte(26), _fonte(15), _fonte(13)
    tot = sum(r["custo_usd"] for r in res); acc = sum(r["aceito"] for r in res)
    d.text((20, 18), f"Enfeites desenhados na hora · {acc}/{len(res)} aceitos · US$ {tot:.2f} no total", fill="#3D2B33", font=f1)
    y = topo; d.text((20, y), "Biblioteca (desenhada em código), para comparar:", fill="#8a7a80", font=f2); y += 26
    for k, n in enumerate(BIBLIOTECA):
        png = Image.open(io.BytesIO(enfeite_ia.png_biblioteca(n, tema, L - 40)))
        img.paste(png, (20 + k * L + 20, y)); d.text((20 + k * L + L / 2, y + L - 30), CATALOGO[n][1], fill="#3D2B33", font=f2, anchor="mt")
    y += L + 40; d.text((20, y), "Desenhados pela IA (Sonnet), com a nota do próprio Claude (parece · estilo · sem marca):", fill="#8a7a80", font=f2); y += 30
    for k, r in enumerate(res):
        x0, y0 = 20 + (k % cols) * L, y + (k // cols) * (L + 96)
        cor = "#1A8F5A" if r["aceito"] else "#B23A55"
        d.rounded_rectangle((x0 + 6, y0, x0 + L - 6, y0 + L + 86), 16, outline=cor, width=3)
        if r.get("png"):
            png = Image.open(io.BytesIO(r["png"])).resize((L - 50, L - 50)); img.paste(png, (x0 + 25, y0 + 8))
        n = next((x for x in reversed(r["notas"]) if "parece_o_objeto" in (x or {})), None)
        d.text((x0 + L / 2, y0 + L - 34), r["palavra"], fill="#3D2B33", font=f2, anchor="mt")
        d.text((x0 + L / 2, y0 + L - 12), ("ACEITO" if r["aceito"] else "REPROVADO") + f" · {r['desenhos']} desenho(s)", fill=cor, font=f3, anchor="mt")
        d.text((x0 + L / 2, y0 + L + 8), (f"{n['parece_o_objeto']} · {n['no_estilo']} · {n['livre_de_personagem_e_marca']}" if n else r.get("motivo", "")),
               fill="#3D2B33", font=f3, anchor="mt")
        d.text((x0 + L / 2, y0 + L + 28), f"US$ {r['custo_usd']:.3f} · {r['segundos']:.0f} s", fill="#8a7a80", font=f3, anchor="mt")
        vi = (n or {}).get("o_que_voce_ve", "")[:26]
        d.text((x0 + L / 2, y0 + L + 48), f"vê: {vi}", fill="#8a7a80", font=f3, anchor="mt")
    img.save(saida)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("palavras", nargs="+")
    ap.add_argument("--saida", required=True); ap.add_argument("--teto", type=float, default=2.8)
    ap.add_argument("--base", default="plannita"); ap.add_argument("--paralelo", type=int, default=5)
    a = ap.parse_args()
    os.makedirs(a.saida, exist_ok=True); os.environ["ENFEITES_IA_DIR"] = os.path.join(a.saida, "fila")
    from plannita import enfeite_ia
    from plannita.tema import tema_da_receita
    tema = tema_da_receita({"base": a.base}); cliente = enfeite_ia._cliente()
    gasto = [0.0]; trava = threading.Lock(); t0 = time.monotonic()

    def um(w):
        with trava:
            if gasto[0] > a.teto: return dict(palavra=w, aceito=False, motivo="teto de gasto", notas=[], custo_usd=0, segundos=0, desenhos=0)
        r = enfeite_ia.desenhar_palavra(w, tema, cliente, forcar=True)
        with trava: gasto[0] += r["custo_usd"]
        print(f"{w:16} {'aceito' if r['aceito'] else 'reprovado':9} {r['desenhos']} desenho(s)  US$ {r['custo_usd']:.3f}  {r['segundos']:.0f} s  {r['motivo']}", flush=True)
        return r
    with ThreadPoolExecutor(a.paralelo) as ex: res = list(ex.map(um, a.palavras))
    folha(res, tema, os.path.join(a.saida, "folha.png"))
    with open(os.path.join(a.saida, "resultados.json"), "w", encoding="utf-8") as f:
        json.dump([{k: v for k, v in r.items() if k != "png"} for r in res], f, ensure_ascii=False, indent=1)
    seg = [r["segundos"] for r in res if r["segundos"]]
    print(f"\n{sum(r['aceito'] for r in res)}/{len(res)} aceitos · US$ {gasto[0]:.2f} · tempo por palavra: médio {sum(seg) / max(1, len(seg)):.0f} s, "
          f"maior {max(seg or [0]):.0f} s · total {time.monotonic() - t0:.0f} s")


if __name__ == "__main__":
    main()
