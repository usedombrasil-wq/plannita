-- Link de acesso do e-mail de entrega ("Baixar meu planner"): uso único, 7 dias, entra direto em Meus planners.
-- Só o hash do token é guardado. O descadastro (/sair) não precisa de tabela: o token é assinado com o segredo do site.
create table links_acesso (
  token_hash  text primary key,
  conta_id    uuid not null references contas(id) on delete cascade,
  pedido_id   uuid references pedidos(id) on delete set null,
  criado_em   timestamptz not null default now(),
  expira_em   timestamptz not null,
  usado_em    timestamptz
);
create index links_acesso_conta on links_acesso (conta_id);

-- quando saiu da lista (o "lista = false" sozinho não diz se a pessoa nunca entrou ou saiu)
alter table contas add column saiu_da_lista_em timestamptz;
