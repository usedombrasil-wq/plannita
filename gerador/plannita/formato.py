"""Formato da página: deitado (1194×834) ou em pé (834×1194), em pontos. Todo desenho usa estas medidas."""


class Formato:
    def __init__(self, nome="deitado"):
        if nome not in ("deitado", "em_pe"): raise ValueError(f"formato desconhecido: {nome}")
        self.nome = nome
        self.em_pe = nome == "em_pe"
        self.w, self.h = (834, 1194) if self.em_pe else (1194, 834)
        self.aba = 56                                  # abas dos meses, na lateral direita
        self.x0, self.x1 = 36, self.w - self.aba - 22  # área útil
        self.y0, self.y1 = 30, self.h - 62
        self.nav_y = self.h - 42                       # barra de seções no topo

    @property
    def largura(self): return self.x1 - self.x0

    @property
    def altura(self): return self.y1 - self.y0

    def __repr__(self): return f"Formato({self.nome})"


DEITADO, EM_PE = Formato("deitado"), Formato("em_pe")


def de(nome):
    return EM_PE if nome == "em_pe" else DEITADO
