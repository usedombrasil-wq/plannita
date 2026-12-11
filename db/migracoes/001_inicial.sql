-- Plannita v2: esquema inicial. Quem aplica: `npm run migrar` (scripts/migrar.js), sempre antes de subir o site.
-- O serviço do gerador (Python) só lê e grava as tabelas de enfeites.

-- Conta = e-mail. Nasce na tela de e-mail, antes da prévia. Os dados ficam enquanto a conta existir.
create table contas (
  id            uuid primary key default gen_random_uuid(),
  email         text not null unique,          -- sempre minúsculo
  lista         boolean not null default false, -- aceitou receber novidades (consentimento da lista)
  criada_em     timestamptz not null default now(),
  ultimo_login  timestamptz
);

-- Código de 6 dígitos para entrar em Meus planners: 10 minutos, uso único, até 5 tentativas. Só o hash é guardado.
create table codigos_login (
  id           bigserial primary key,
  email        text not null,
  codigo_hash  text not null,
  ip_hash      text,
  criado_em    timestamptz not null default now(),
  expira_em    timestamptz not null,
  usado_em     timestamptz,
  tentativas   int not null default 0
);
create index codigos_login_email on codigos_login (email, criado_em desc);
create index codigos_login_ip on codigos_login (ip_hash, criado_em desc);

-- Sessão de 30 dias (cookie httpOnly). Só o hash do token é guardado.
create table sessoes (
  token_hash  text primary key,
  conta_id    uuid not null references contas(id) on delete cascade,
  criada_em   timestamptz not null default now(),
  expira_em   timestamptz not null
);
create index sessoes_conta on sessoes (conta_id);

-- Pedido = um planner. Prévia não comprada some em 30 dias (rotina diária); pago fica enquanto a conta existir.
create table pedidos (
  id                  uuid primary key default gen_random_uuid(),
  conta_id            uuid not null references contas(id) on delete cascade,
  chave_hash          text not null,           -- chave do navegador que criou o pedido (vê a prévia sem login)
  status              text not null default 'rascunho' check (status in ('rascunho', 'gerando', 'previa', 'falhou', 'pago')),
  etapa               text,                     -- montando: lendo | cores | paginas | enfeites
  etapas              jsonb,                    -- textos das etapas, feitos da receita
  erro                text,
  nicho               text,
  estetica            text,
  formato             text,
  respostas           jsonb not null,
  receita             jsonb,
  origem              text,                     -- ia | ia_corrigida | plano_b | ajuste...
  versao_gerador      text,
  fonte_titulo        text,                     -- combinação de fontes escolhida na tela de estética
  ajustes_usados      int not null default 0,
  titulo              text,
  paginas             int,
  secoes              jsonb,                    -- [{rotulo, paginas}] para a tela da prévia
  observacao          text,
  caderno             boolean not null default false,   -- comprado
  figurinhas          boolean not null default false,   -- comprado
  ip_hash             text,
  visitor_id          text,
  origem_pedido       uuid references pedidos(id) on delete set null,  -- "Montar outro planner"
  criado_em           timestamptz not null default now(),
  gerado_em           timestamptz,             -- primeira prévia pronta (limite de 3 prévias por e-mail por dia)
  atualizado_em       timestamptz not null default now(),
  lembrete_em         timestamptz,             -- e-mail "falta pagar" enviado
  pago_em             timestamptz,
  stripe_sessao       text
);
create index pedidos_conta on pedidos (conta_id, criado_em desc);
create index pedidos_ip on pedidos (ip_hash, criado_em desc);
create index pedidos_limpeza on pedidos (status, criado_em);
create index pedidos_gerado on pedidos (conta_id, gerado_em);

-- Imagens da prévia (PNG), renderizadas do PDF real. Somem junto com o pedido.
create table previa_imagens (
  pedido_id  uuid not null references pedidos(id) on delete cascade,
  ordem      int not null,
  png        bytea not null,
  primary key (pedido_id, ordem)
);

-- Gasto de IA (Anthropic e OpenAI), para o teto diário. dia = data em Brasília.
create table gasto_ia (
  id         bigserial primary key,
  dia        date not null,
  servico    text not null check (servico in ('anthropic', 'openai')),
  tipo       text not null,                    -- receita | ajuste | enfeite | voz
  custo_usd  numeric(12, 6) not null,
  pedido_id  uuid,
  criado_em  timestamptz not null default now()
);
create index gasto_ia_dia on gasto_ia (dia);

-- Alerta do teto enviado (50, 80, 100) por dia: no máximo um de cada.
create table alertas_teto (
  dia        date not null,
  nivel      int not null,
  enviado_em timestamptz not null default now(),
  primary key (dia, nivel)
);

-- Enfeites desenhados pela IA. status: pendentes | aprovados | recusados.
create table enfeites_ia (
  id          text primary key,
  palavra     text not null unique,
  status      text not null check (status in ('pendentes', 'aprovados', 'recusados')),
  svg         text not null,
  modelo      jsonb not null,
  nota        jsonb,
  desenhos    int,
  png_base64  text,
  custo_usd   numeric(12, 6),
  criado_em   timestamptz not null default now(),
  decidido_em timestamptz
);
create index enfeites_ia_status on enfeites_ia (status, criado_em desc);

-- Palavras pedidas sem enfeite (relatório semanal). Só a palavra curta, nunca o texto da cliente.
create table palavras_sem_enfeite (
  id       bigserial primary key,
  data     date not null,
  palavra  text not null,
  usado    text
);
create index palavras_sem_enfeite_data on palavras_sem_enfeite (data);

-- Eventos de métrica (nomes fixos, propriedades sem dado pessoal), lista de espera e registros antigos da fase 1.
create table eventos (
  id          bigserial primary key,
  nome        text not null,
  visitor_id  text,
  nicho       text,
  dados       jsonb not null default '{}',
  criado_em   timestamptz not null default now()
);
create index eventos_nome on eventos (nome, criado_em);

create table registros (
  id         bigserial primary key,
  colecao    text not null,                    -- lista | respostas (fase 1)
  dados      jsonb not null,
  criado_em  timestamptz not null default now()
);
create index registros_colecao on registros (colecao, criado_em);

-- Rotinas diárias (limpeza de prévias): quando rodou pela última vez.
create table rotinas (
  nome          text primary key,
  ultima_vez    timestamptz not null
);

-- eventos do webhook do Stripe já processados (o Stripe pode repetir o mesmo evento)
create table stripe_eventos (
  id           text primary key,
  recebido_em  timestamptz not null default now()
);
