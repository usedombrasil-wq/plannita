-- Registros de acesso passam a guardar só o hash do IP (HMAC-SHA256 com SEGREDO_SESSAO, o mesmo hash de pedidos e
-- códigos), como diz a Política de Privacidade. Uma ordem judicial informa o IP: calculamos o hash dele e procuramos.
-- Os registros antigos (IP em claro) são convertidos pela rotina (acessos.converterAntigos), que zera a coluna ip.
alter table registros_acesso add column ip_hash text;
alter table registros_acesso alter column ip drop not null;
drop index if exists registros_acesso_ip;
create index registros_acesso_ip_hash on registros_acesso (ip_hash, momento);
