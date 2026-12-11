"""Moldura de iPad desenhada em código (sem foto, sem marca): a página do planner dentro de um tablet genérico,
com borda escura arredondada, câmera e sombra suave. Usada na prévia (capa e índice dela) e nos exemplos preenchidos.

ipad(png_bytes, largura=1100) -> png_bytes (fundo transparente)"""
import io

from PIL import Image, ImageDraw, ImageFilter


def ipad(png, largura=1100, cor_borda=(28, 28, 30), sombra=True):
    tela = Image.open(io.BytesIO(png)).convert("RGB") if isinstance(png, (bytes, bytearray)) else png.convert("RGB")
    deitado = tela.width >= tela.height
    borda = int(largura * (0.035 if deitado else 0.05))
    larg_tela = largura - 2 * borda
    alt_tela = round(tela.height * larg_tela / tela.width)
    tela = tela.resize((larg_tela, alt_tela), Image.LANCZOS)
    w, h = largura, alt_tela + 2 * borda
    m = int(largura * 0.04) if sombra else 0           # espaço da sombra
    out = Image.new("RGBA", (w + 2 * m, h + 2 * m), (0, 0, 0, 0))
    if sombra:
        s = Image.new("L", out.size, 0)
        ImageDraw.Draw(s).rounded_rectangle((m, m + m // 3, m + w, m + h + m // 3), radius=borda * 2, fill=90)
        out.putalpha(s.filter(ImageFilter.GaussianBlur(m / 2.5)))
        out = Image.composite(Image.new("RGBA", out.size, (40, 30, 40, 255)), Image.new("RGBA", out.size, (0, 0, 0, 0)), out.getchannel("A"))
    d = ImageDraw.Draw(out)
    d.rounded_rectangle((m, m, m + w, m + h), radius=int(borda * 1.9), fill=cor_borda + (255,))
    # câmera no meio da borda (lado comprido de cima quando deitado)
    cx, cy = (m + w // 2, m + borda // 2) if deitado else (m + w // 2, m + borda // 2)
    r = max(3, borda // 7); d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(60, 60, 66, 255))
    mask = Image.new("L", tela.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, tela.width - 1, tela.height - 1), radius=max(6, borda // 2), fill=255)
    out.paste(tela, (m + borda, m + borda), mask)
    b = io.BytesIO(); out.save(b, "PNG", optimize=True); return b.getvalue()
