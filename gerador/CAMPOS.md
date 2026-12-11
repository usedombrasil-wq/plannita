# Arquivo de respostas — campos dos 5 nichos

O formulário do site gera um JSON com estes campos e entrega ao `gerar_planner(dados)`.
Exemplos completos e prontos para teste estão em `exemplos/` (um por nicho).

Regras gerais:
- Campo vazio ou ausente usa o **padrão** da tabela. Só `nicho` é obrigatório.
- Listas podem vir como array JSON **ou** como texto com um item por linha (ou separados por `;`).
- Valor inválido devolve um erro em português (`ErroPedido`), pronto para mostrar ao cliente.
- **Fase 1: nenhum campo de foto.** O formulário não deve ter upload de imagem.

## Campos comuns (todos os nichos)

| Campo | Tipo | Opções / limite | Padrão | Pergunta no formulário |
|---|---|---|---|---|
| `nicho` | texto | `concurso`, `faculdade`, `metas_financas`, `bem_estar`, `pet` | — (obrigatório) | Pra que é o seu planner? |
| `pedido_id` | texto | até 40 caracteres | vazio | (interno, vem do checkout) |
| `nome` | texto | até 40 | vazio | Como você quer ser chamada? (aparece na capa e no "Oi, ___!") |
| `estetica` | texto | `plannita`, `cachorrinhos`, `zen`, `it_girl`, `dark_pastel`, `xadrez`, `vida_dos_sonhos` | `plannita` | Escolha a estética (ver `ESTETICAS.png`) |
| `ano` | número | 2025–2035 | ano seguinte a partir de novembro | Ano do planner |
| `mes_inicio` | número | 1–12 | 1 | Em que mês começa? (o planner sempre tem 12 meses seguidos) |
| `semana_comeca` | texto | `segunda`, `domingo` | `segunda` | Sua semana começa em… |
| `incluir_semanas` | sim/não | | sim | Quer páginas semanais? |
| `paginas_anotacoes` | número | 0–20 | 6 | Quantas páginas de anotações livres? |

## Faculdade (`faculdade`)

| Campo | Tipo | Opções / limite | Padrão | Pergunta |
|---|---|---|---|---|
| `curso` | texto | até 50 | vazio | Qual seu curso? |
| `semestre` | texto | até 30 | vazio | Semestre / período |
| `turno` | texto | `manha`, `tarde`, `noite`, `integral` | `integral` | Em que turno você estuda? (define os horários da grade) |
| `materias` | lista | até 12. Cada item: texto, ou `{"nome", "professor"}` | Matéria 1…6 | Quais matérias? (professor opcional) |
| `paginas_por_materia` | número | 1–6 | 2 | Páginas de anotação (Cornell) por matéria |

Gera: minhas matérias, horário de aulas, provas e trabalhos, capa + páginas Cornell por matéria, revisão espaçada, sessão de estudo com pomodoro, calendário, 12 meses, semanas e notas.

## Concurso (`concurso`)

| Campo | Tipo | Opções / limite | Padrão | Pergunta |
|---|---|---|---|---|
| `concurso` | texto | até 50 | vazio | Qual concurso? |
| `cargo` | texto | até 50 | vazio | Cargo |
| `banca` | texto | até 30 | vazio | Banca |
| `data_prova` | data | `AAAA-MM-DD` | vazio | Data da prova (se já souber) |
| `horas_por_dia` | número | 0,5–14 | 3 | Quantas horas por dia você estuda? |
| `dias_estudo_semana` | número | 1–7 | 6 | Quantos dias por semana? |
| `materias` | lista | até 15. Cada item: `{"nome", "peso", "topicos": [...]}` (peso 0,1–100; até 60 tópicos) | Matéria 1…6 | Matérias do edital, peso e tópicos |
| `paginas_erros` | número | 1–12 | 4 | Páginas de caderno de erros (6 questões por página) |

Gera: painel do concurso (com contagem de semanas até a prova), edital verticalizado (paginado automaticamente), ciclo de estudos (horas divididas pelo peso), controle de questões por mês, caderno de erros, simulados, revisão espaçada, calendário, meses, semanas e notas.
Sem tópicos, cada matéria ganha 8 linhas em branco no edital.

## Metas e finanças (`metas_financas`)

| Campo | Tipo | Opções / limite | Padrão | Pergunta |
|---|---|---|---|---|
| `metas` | lista | até 12, 70 caracteres cada | vazio (linhas em branco) | Quais suas metas para o ano? |
| `fontes_renda` | lista | até 6 | `["Salário"]` | De onde vem seu dinheiro? |
| `despesas_fixas` | lista | até 12 | 8 contas padrão (aluguel, mercado…) | Quais suas contas fixas? |
| `controlar_dividas` | sim/não | | não | Quer controlar dívidas? (adiciona a página) |
| `meta_economia` | objeto | `{"valor": número, "objetivo": texto}` | vazio | Quanto quer guardar e pra quê? |

Gera: metas do ano + roda da vida, metas por trimestre, orçamento de cada mês (×12), dívidas (opcional), desafio da economia com 100 círculos (cada um vale 1% da meta), assinaturas, calendário, meses, semanas e notas.
Não pedimos renda, salário nem saldo: o planner só traz os nomes das contas, os valores a cliente preenche à mão.

## Bem-estar (`bem_estar`)

| Campo | Tipo | Opções / limite | Padrão | Pergunta |
|---|---|---|---|---|
| `habitos` | lista | até 10, 40 caracteres cada | 6 hábitos padrão | Que hábitos quer acompanhar? |
| `acompanhar` | lista | `humor`, `sono`, `agua`, `gratidao`, `leitura`, `treino` | `humor, sono, agua, gratidao` | O que mais quer acompanhar? |

Gera: rotina manhã/noite + autocuidado, rastreador de hábitos (×12), humor/sono/água (×12, se escolhido), diário de gratidão, leitura, treinos, calendário, meses, semanas e notas.

## Pet (`pet`)

| Campo | Tipo | Opções / limite | Padrão | Pergunta |
|---|---|---|---|---|
| `pet_nome` | texto | até 25 | "meu pet" | Nome do pet |
| `genero_pet` | texto | `o`, `a` | `o` | É menino ou menina? (ajusta "do Thor" / "da Nami") |
| `especie` | texto | `cachorro`, `gato`, `outro` | `cachorro` | Espécie |
| `raca` | texto | até 40 | vazio | Raça |
| `nascimento` | texto | até 40, livre (ex.: "03/2019") | vazio | Nascimento ou idade |
| `peso_kg` | número | 0,05–200 | vazio | Peso atual (kg) |
| `veterinario` | texto | até 40 | vazio | Veterinário ou clínica |
| `telefone_vet` | texto | até 40 | vazio | Telefone do veterinário |
| `controlar` | lista | `vacinas`, `vermifugo`, `consultas`, `banho`, `peso`, `gastos`, `rotina` | todos | O que você quer controlar? |

Gera: ficha do pet (com um espaço tracejado "cole aqui uma foto" para a cliente colar no app, **sem upload**), vacinas, vermífugo e antipulgas, consultas, banho e tosa, peso com gráfico, gastos, rotina da semana (itens diferentes para gato), calendário, meses, semanas e notas.
