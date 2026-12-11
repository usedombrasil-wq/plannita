-- Registros de acesso (Marco Civil da Internet, art. 15): IP, data e hora com fuso de cada acesso a página e de
-- cada ação relevante (pedido, prévia, ajuste, compra, login...). Guardados por 6 meses e apagados pela rotina diária.
-- Tabela separada e sem chave estrangeira: o registro continua mesmo depois que a prévia é apagada (30 dias).
-- Acesso restrito: nenhuma rota do site lê esta tabela; só sai por ordem judicial, consultada direto no banco.
create table registros_acesso (
  id          bigserial primary key,
  momento     timestamptz not null default now(),   -- guardado em UTC, com fuso; mostrar em America/Sao_Paulo
  ip          inet not null,
  acao        text not null,                        -- acesso | pedido | previa | ajuste | compra | login | download...
  metodo      text not null,
  caminho     text not null,                        -- só o caminho, sem query (tokens e chaves ficam fora)
  status      int,
  conta_id    uuid,
  pedido_id   uuid
);
create index registros_acesso_momento on registros_acesso (momento);
create index registros_acesso_ip on registros_acesso (ip, momento);
revoke all on registros_acesso from public;
