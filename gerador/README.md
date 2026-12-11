# Plannita — gerador de planners (fase 1)

Transforma as respostas do formulário em um **PDF de planner com hiperlinks** (iPad e tablets Android, formato paisagem 1194×834).
Cobre os **5 nichos do formulário**: Concurso, Faculdade, Metas e finanças, Bem-estar e Pet, em **7 estéticas**.

**Responsável:** time do Jason (Caleb ou Sofia), porque a entrega é parte do produto. O Steve segue nas peças de marketing.

## O que tem no pacote

```
gerar.py            entrada: linha de comando e função gerar_planner()
plannita/           motor (pedido.py valida, temas.py estéticas, livro.py páginas comuns, nichos.py páginas de cada nicho)
fontes/             21 fontes TTF (licença OFL, em fontes/OFL.txt: uso comercial liberado)
exemplos/           um JSON de exemplo por nicho
CAMPOS.md           todos os campos do arquivo de respostas
ESTETICAS.png       capa e uma página interna de cada estética
requirements.txt
saida/              onde a linha de comando salva os PDFs
```

## Instalar

Python 3.10 ou mais novo.

```bash
pip install -r requirements.txt
```

Nenhum outro serviço é necessário: as fontes vão junto, nada é baixado na hora.

## Testar na linha de comando

```bash
python gerar.py exemplos/faculdade.json
python gerar.py exemplos/concurso.json -o /tmp/teste.pdf
```

Saída: `OK: saida/Plannita Planner de estudos 2027 Ana.pdf  (95 páginas, 0.6 s)`.
Se o pedido tiver erro, imprime `ERRO no pedido: ...` e sai com código 2.

## Usar no servidor da Plannita (Railway)

Fluxo da fase 1, só com o que já existe:

```
formulário do site  →  checkout aprovado  →  servidor (Railway) chama gerar_planner()  →  e-mail com o PDF pela conta Resend do Dom
```

Ficam **fora**: Tally, n8n, Make e Google Drive.

Copie a pasta inteira (`gerar.py`, `plannita/`, `fontes/`) para dentro do projeto do servidor e chame:

```python
from gerar import gerar_planner
from plannita.pedido import ErroPedido

try:
    pdf_bytes, info = gerar_planner(respostas)   # respostas = dict do formulário (ver CAMPOS.md)
except ErroPedido as e:
    ...  # dado inválido: str(e) já está em português, pronto para mostrar ou registrar
```

`info` traz: `paginas`, `arquivo` (nome sugerido, ex. `Plannita Planner de concurso 2027 Juliana.pdf`), `segundos`, `nicho`, `estetica`, `pedido_id`.
Para salvar em disco também: `gerar_planner(respostas, "/caminho/arquivo.pdf")`.

Recomendações:
- **Valide no momento em que o formulário é enviado** (antes do pagamento) chamando `from plannita.pedido import validar; validar(respostas)`. Assim a cliente corrige na hora e nenhum pedido pago falha depois.
- Gere **depois** da confirmação do pagamento (webhook do checkout). Cada PDF leva menos de 1 segundo e cerca de 2 MB, então pode rodar na própria requisição ou numa fila simples, sem ferramenta nova.
- Envie pelo Resend como **anexo** (`attachments` com o conteúdo em base64 e `filename = info["arquivo"]`). O PDF fica bem abaixo do limite de anexo do Resend.
- Guarde o JSON de respostas do pedido: se o e-mail falhar ou a cliente pedir correção, basta gerar de novo.

## Estéticas

`plannita`, `cachorrinhos`, `zen`, `it_girl`, `dark_pastel`, `xadrez`, `vida_dos_sonhos`. Veja `ESTETICAS.png`.
Qualquer estética funciona com qualquer nicho. No Pet com `especie: "gato"` e estética `cachorrinhos`, os cachorrinhos viram gatinhos.

## O que vai dentro de cada planner

Todos: capa, índice com cartões clicáveis, calendário do ano, 12 meses (com abas laterais clicáveis em todas as páginas), semanas e páginas de anotação.
Por nicho: ver `CAMPOS.md`.

## Fase 1: sem fotos

O público começa aos 13 anos, e foto de pessoa (ou de adolescente) exige outro cuidado jurídico.
Por isso, nesta fase:
- o formulário **não** tem upload de foto;
- **não** existe ZIP de figurinhas com foto;
- o Pet tem só um espaço tracejado "cole aqui uma foto", que a própria cliente preenche no app dela (nada passa pelo nosso servidor).

Pet com foto entra numa fase seguinte.

## Onde abre (hiperlinks)

Links funcionam em GoodNotes (iPad), Notability, Noteful, Noteshelf e Xodo. No Samsung Notes, só no modo leitura. GoodNotes no Windows e OneNote não seguem os links.
Vale colocar isso na página de produto e no e-mail de entrega.

## Teste feito antes da entrega

5 nichos × 7 estéticas = 35 PDFs gerados, 86.226 links verificados, 0 quebrados. Entre 80 e 104 páginas cada, 1,7 a 2,6 MB.

## Ajustes comuns

- Mudar textos de uma página: `plannita/nichos.py` (cada nicho tem sua função `montar_...`).
- Mudar cores ou fontes de uma estética: `plannita/temas.py`.
- Novo campo no formulário: validar em `plannita/pedido.py`, usar em `plannita/nichos.py`, documentar em `CAMPOS.md`.

## Enfeites (v2)

- Biblioteca em `plannita/enfeites.py`: 50 enfeites desenhados em código, cada um chapado (páginas) e com contorno (figurinhas), pintados com as cores do tema. Folha de conferência: `.venv/bin/python ferramentas/folha_enfeites.py saida/enfeites`.
- Palavra pedida sem enfeite: `enfeites.registrar_pedido(palavras, usados)` grava data, palavra e o que foi usado no lugar, uma vez por pedido, sem dado pessoal. O registro fica em `registros/enfeites_pedidos.jsonl` (ou `ENFEITES_REGISTRO`).
- Relatório semanal das palavras mais pedidas sem enfeite:
  `.venv/bin/python -m plannita.relatorio_enfeites` (opções `--dias 30`, `--tudo`, `--top 50`, `--csv`).
- Testes: `.venv/bin/python -m unittest discover -s testes -t .`
