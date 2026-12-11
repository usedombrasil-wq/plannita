-- Recusa da medição de anúncios (Política, seção 6): quem clicou em "Recusar" no aviso do rodapé
-- não gera Lead nem Purchase na API de Conversões da Meta.
alter table pedidos add column sem_medicao boolean not null default false;
