-- O ano em poucas palavras: os números do topo das abas "Trechos mais graves" e "Municípios mais
-- perigosos" do painel. Uma linha por ano. Os percentuais saem das listas do painel
-- (mart_lista_trecho_ano e mart_lista_municipio_ano) sobre o total do ano.
{{ config(indexes=[{'columns': ['ano'], 'unique': True}]) }}

with trechos as (
    select ano, bool_and(ano_completo) as ano_completo,
           count(*) filter (where graves > 0) as trechos_com_grave, sum(graves) as graves
    from {{ ref('mart_risco_trecho_ano') }}
    group by ano
),

lista_trechos as (
    select ano, count(*) as n, sum(graves) as graves,
           count(*) filter (where no_top_50_ano_anterior) as repetidos,
           bool_or(no_top_50_ano_anterior is not null) as tem_anterior
    from {{ ref('mart_lista_trecho_ano') }}
    group by ano
),

municipios as (
    select ano, count(*) filter (where graves > 0) as municipios_com_grave, sum(graves) as graves
    from {{ ref('mart_risco_municipio_ano') }}
    group by ano
),

lista_municipios as (
    select ano, count(*) as n, sum(graves) as graves,
           count(*) filter (where no_top_20_ano_anterior) as repetidos,
           bool_or(no_top_20_ano_anterior is not null) as tem_anterior
    from {{ ref('mart_lista_municipio_ano') }}
    group by ano
)

select
    t.ano,
    t.ano_completo,
    t.trechos_com_grave,
    t.graves as graves_trechos,
    lt.n as trechos_na_lista,
    lt.graves as graves_lista_trechos,
    round(100.0 * lt.n / nullif(t.trechos_com_grave, 0), 1) as pct_trechos_lista,
    round(100.0 * lt.graves / nullif(t.graves, 0), 1) as pct_graves_lista_trechos,
    case when lt.tem_anterior then lt.repetidos end as lista_trechos_no_top_50_ano_anterior,
    m.municipios_com_grave,
    m.graves as graves_municipios,
    lm.n as municipios_na_lista,
    lm.graves as graves_lista_municipios,
    round(100.0 * lm.graves / nullif(m.graves, 0), 1) as pct_graves_lista_municipios,
    case when lm.tem_anterior then lm.repetidos end as lista_municipios_no_top_20_ano_anterior
from trechos t
left join lista_trechos lt using (ano)
left join municipios m using (ano)
left join lista_municipios lm using (ano)
