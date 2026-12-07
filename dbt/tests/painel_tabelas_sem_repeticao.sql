-- As tabelas que o painel lê têm uma linha por chave: nenhuma combinação se repete.
select 'mart_lista_trecho_ano (ano, ordem)' as tabela, ano::text || '-' || ordem::text as chave
from {{ ref('mart_lista_trecho_ano') }} group by ano, ordem having count(*) > 1
union all
select 'mart_lista_trecho_ano (ano, chave_trecho)', ano::text || '-' || chave_trecho
from {{ ref('mart_lista_trecho_ano') }} group by ano, chave_trecho having count(*) > 1
union all
select 'mart_lista_municipio_ano (ano, ordem)', ano::text || '-' || ordem::text
from {{ ref('mart_lista_municipio_ano') }} group by ano, ordem having count(*) > 1
union all
select 'mart_lista_municipio_ano (ano, cod_municipio)', ano::text || '-' || cod_municipio::text
from {{ ref('mart_lista_municipio_ano') }} group by ano, cod_municipio having count(*) > 1
union all
select 'mart_causa_ano (ano, causa)', ano::text || '-' || causa
from {{ ref('mart_causa_ano') }} group by ano, causa having count(*) > 1
union all
select 'mart_causa_trecho_ano (chave_trecho, ano, causa)', chave_trecho || '-' || ano::text || '-' || causa
from {{ ref('mart_causa_trecho_ano') }} group by chave_trecho, ano, causa having count(*) > 1
union all
select 'mart_causa_trecho (chave_trecho, causa)', chave_trecho || '-' || causa
from {{ ref('mart_causa_trecho') }} group by chave_trecho, causa having count(*) > 1
union all
select 'mart_causa_lista_municipio_ano (ano, causa)', ano::text || '-' || causa
from {{ ref('mart_causa_lista_municipio_ano') }} group by ano, causa having count(*) > 1
