-- As causas e o resumo do painel somam os mesmos acidentes graves das tabelas de origem:
--   1. mart_causa_ano: as causas de um ano somam os graves do fato no ano;
--   2. mart_causa_trecho_ano: as causas de um trecho num ano somam os graves da mart_risco_trecho_ano;
--   3. mart_causa_trecho: cada trecho soma os graves de todos os anos dele;
--   4. mart_causa_lista_municipio_ano: os graves "na lista" somam os graves dos 20 municípios;
--   5. mart_resumo_ano: os totais são as somas da mart_risco_trecho_ano, da mart_risco_municipio_ano
--      e das listas.
with fato as (
    select ano, count(*) filter (where grave) as graves from {{ ref('fct_ocorrencia') }} group by ano
),
c1 as (
    select 'causa_ano' as problema, f.ano::text as chave, c.graves as achado, f.graves as esperado
    from fato f
    left join (select ano, sum(graves) as graves from {{ ref('mart_causa_ano') }} group by ano) c using (ano)
    where c.graves is distinct from f.graves and f.graves > 0
),
c2 as (
    select 'causa_trecho_ano', coalesce(a.chave_trecho, c.chave_trecho) || '-' || coalesce(a.ano, c.ano),
           c.graves, a.graves
    from (select chave_trecho, ano, graves from {{ ref('mart_risco_trecho_ano') }} where graves > 0) a
    full join (select chave_trecho, ano, sum(graves) as graves
               from {{ ref('mart_causa_trecho_ano') }} group by 1, 2) c using (chave_trecho, ano)
    where c.graves is distinct from a.graves
),
c3 as (
    select 'causa_trecho', coalesce(a.chave_trecho, c.chave_trecho), c.graves, a.graves
    from (select chave_trecho, sum(graves) as graves from {{ ref('mart_causa_trecho_ano') }} group by 1) a
    full join (select chave_trecho, sum(graves) as graves from {{ ref('mart_causa_trecho') }} group by 1) c
      using (chave_trecho)
    where c.graves is distinct from a.graves
),
c4 as (
    select 'causa_lista_municipio', l.ano::text, c.graves, l.graves
    from (select ano, sum(graves) as graves from {{ ref('mart_lista_municipio_ano') }} group by ano) l
    left join (select ano, sum(graves_lista) as graves
               from {{ ref('mart_causa_lista_municipio_ano') }} group by ano) c using (ano)
    where c.graves is distinct from l.graves
),
c5 as (
    select 'resumo', r.ano::text, r.graves_trechos, t.graves
    from {{ ref('mart_resumo_ano') }} r
    join (select ano, sum(graves) as graves from {{ ref('mart_risco_trecho_ano') }} group by ano) t using (ano)
    join (select ano, sum(graves) as graves from {{ ref('mart_risco_municipio_ano') }} group by ano) m using (ano)
    left join (select ano, sum(graves) as graves from {{ ref('mart_lista_trecho_ano') }} group by ano) lt using (ano)
    left join (select ano, sum(graves) as graves from {{ ref('mart_lista_municipio_ano') }} group by ano) lm using (ano)
    where r.graves_trechos <> t.graves or r.graves_municipios <> m.graves
       or r.graves_lista_trechos is distinct from lt.graves
       or r.graves_lista_municipios is distinct from lm.graves
)
select problema, chave, achado::bigint, esperado::bigint from c1
union all select * from c2
union all select * from c3
union all select * from c4
union all select * from c5
