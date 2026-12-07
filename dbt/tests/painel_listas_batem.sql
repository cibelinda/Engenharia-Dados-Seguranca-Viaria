-- As listas do painel são os 20 primeiros do ano, com os mesmos números das tabelas de origem:
--   1. cada ano tem 20 trechos e 20 municípios (ou todos, se houver menos com acidente grave);
--   2. os graves e mortos de cada linha são os da mart_risco_trecho_ano / mart_risco_municipio_ano;
--   3. ninguém fora da lista tem mais graves do que o último da lista.
with trechos_ano as (
    select ano, count(*) filter (where br <> 0 and graves > 0) as candidatos
    from {{ ref('mart_risco_trecho_ano') }} group by ano
),
municipios_ano as (
    select ano, count(*) filter (where graves > 0) as candidatos
    from {{ ref('mart_risco_municipio_ano') }} group by ano
),
tamanho as (
    select 'trecho: tamanho da lista' as problema, t.ano, count(l.ordem) as achado,
           least(t.candidatos, {{ metrica_lista_n() }}) as esperado
    from trechos_ano t left join {{ ref('mart_lista_trecho_ano') }} l using (ano)
    group by t.ano, t.candidatos
    having count(l.ordem) <> least(t.candidatos, {{ metrica_lista_n() }})
    union all
    select 'municipio: tamanho da lista', m.ano, count(l.ordem), least(m.candidatos, {{ metrica_lista_n() }})
    from municipios_ano m left join {{ ref('mart_lista_municipio_ano') }} l using (ano)
    group by m.ano, m.candidatos
    having count(l.ordem) <> least(m.candidatos, {{ metrica_lista_n() }})
),
numeros as (
    select 'trecho: graves ou mortos diferentes da origem', l.ano, l.graves, a.graves
    from {{ ref('mart_lista_trecho_ano') }} l
    join {{ ref('mart_risco_trecho_ano') }} a using (chave_trecho, ano)
    where l.graves <> a.graves or l.mortos <> a.mortos
    union all
    select 'municipio: graves ou mortos diferentes da origem', l.ano, l.graves, a.graves
    from {{ ref('mart_lista_municipio_ano') }} l
    join {{ ref('mart_risco_municipio_ano') }} a using (cod_municipio, ano)
    where l.graves <> a.graves or l.mortos <> a.mortos
),
corte as (
    select 'trecho: alguém fora da lista tem mais graves que o último', a.ano, max(a.graves), min(l.graves)
    from {{ ref('mart_risco_trecho_ano') }} a
    join (select ano, min(graves) as graves from {{ ref('mart_lista_trecho_ano') }} group by ano) l using (ano)
    where a.br <> 0
      and a.chave_trecho not in (select chave_trecho from {{ ref('mart_lista_trecho_ano') }} x where x.ano = a.ano)
      and a.graves > l.graves
    group by a.ano
    union all
    select 'municipio: alguém fora da lista tem mais graves que o último', a.ano, max(a.graves), min(l.graves)
    from {{ ref('mart_risco_municipio_ano') }} a
    join (select ano, min(graves) as graves from {{ ref('mart_lista_municipio_ano') }} group by ano) l using (ano)
    where a.cod_municipio not in (select cod_municipio from {{ ref('mart_lista_municipio_ano') }} x where x.ano = a.ano)
      and a.graves > l.graves
    group by a.ano
)
select problema, ano, achado::bigint, esperado::bigint from tamanho
union all select * from numeros
union all select * from corte
