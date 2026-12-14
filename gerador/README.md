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

## Gerador v2 (receita → PDF)

A IA escreve uma **receita** (JSON, schema em `plannita/receita.py`); o código desenha. Nada de HTML ou PDF pela IA.

| Peça | Arquivo | O que faz |
|---|---|---|
| Receita | `plannita/receita.py` | Schema pydantic: tema, capa, lista de páginas (bloco + params), extras, `imagens` reservado (vazio na fase 1) |
| Checagem | `plannita/checagem.py` | `checar(receita)`: schema, bloco existe, params de cada bloco, até 220 páginas, cor ilegível, marcas e personagens, dieta e peso, dados pessoais. Mensagens em português para devolver à IA |
| Blocos | `plannita/blocos/` | 28 blocos registrados com `@bloco`, todos nos dois formatos. `catalogo()` gera a lista para o prompt da IA |
| Montagem | `plannita/planner.py` | `gerar_planner(receita) -> (pdf, info)`: capa e índice automáticos, seções, séries com anterior/próxima, atalhos do mês |
| Extras | `plannita/extras.py` | `gerar_caderno(receita)` (abas = matérias) e `gerar_figurinhas(receita)` (ZIP com 40–60 PNGs transparentes + folha em PDF) |
| Plano B | `plannita/conversor.py` | Pedido v1 / ids do site → receita. `receita_padrao(nicho, estetica, nome)` |
| Links | `plannita/verificar.py` | `links_quebrados(pdf)` com pypdf; `png_paginas` para a prévia |
| Serviço | `servico.py` | FastAPI: `POST /gerar`, `/checar`, `/padrao`, `GET /saude`, `/relatorio/enfeites` |

### Capas v3 (flag `CAPAS_V3`, desligada por padrão)

Três modelos de capa desenhados em `plannita/capas3.py` a partir de `design/capas-plannita-v3` (pasta `~/Documents/plannita-v2`):
**inicial**, **estampa** e **ano**, com o nome, o ano, o título da capa (tema) e as cores da receita e duas figurinhas da biblioteca.

- **A receita decide a capa**: com `modelo_capa`, sai a capa nova (prévia, troca e PDF), com a flag ligada ou não; sem
  ele (as receitas antigas), sai a capa de antes. A flag mora só no Express (`CAPAS_V3=true`) e só decide se pedidos
  NOVOS ganham os campos: ela vai em `/receita` e `/padrao`, nunca em `/gerar`.
- Receita: `modelo_capa` (`inicial` | `estampa` | `ano`) e `figurinhas_capa` (2 caminhos `kit/arquivo.png` da biblioteca).
  A IA escolhe pelo perfil; `capas3.completar` corrige o que vier inválido. Sem figurinha do tema na biblioteca: par
  neutro (margarida e coração). A capa nunca sai sem figurinha.
- Prévia: para receita com `modelo_capa`, `/gerar` devolve `capas_v3.modelos` (os 3 modelos, desenhados por `planner.capas_v3_previa`, o mesmo
  caminho do PDF). O Express guarda em `previa_imagens` (ordem 20 a 22) e a troca (`POST /api/pedido/:id/capa`) só copia
  a imagem e grava `modelo_capa`: sem IA, sem gerar de novo e sem gastar ajuste.
- Comparar com as referências: `.venv/bin/python ferramentas/capas_v3_comparar.py` (folhas em `saida/capas_v3/`).

Receitas de teste em `exemplos_v2/` (8, metade em pé). Conferir tudo:

```
.venv/bin/python -m unittest discover -s testes -t .
.venv/bin/python ferramentas/testar_exemplos.py saida/exemplos_v2 --folha
```

Serviço: `.venv/bin/uvicorn servico:app --port 8000`. Variável `GERADOR_TOKEN` (mesmo valor no Express) protege as rotas;
sem ela o relatório de enfeites fica desligado. No Express: `GERADOR_URL`, `GERADOR_TOKEN` e `ADMIN_SENHA` (liga `/admin/enfeites`).
