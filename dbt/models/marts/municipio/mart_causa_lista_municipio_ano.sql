-- As causas mudam nos municípios com mais acidentes graves? Uma linha por ano e causa: o peso
-- da causa nos 20 municípios da lista do painel (mart_lista_municipio_ano) contra o peso dela nos
-- demais municípios. Lida pelo painel (aba "Municípios mais perigosos").
{{ config(indexes=[{'columns': ['ano']}]) }}

with base as (
    select
        c.ano,
        c.causa,
        sum(c.graves) filter (where l.cod_municipio is not null) as graves_lista,
        sum(c.graves) filter (where l.cod_municipio is null) as graves_demais
    from {{ ref('mart_causa_municipio_ano') }} c
    left join {{ ref('mart_lista_municipio_ano') }} l
      on l.ano = c.ano and l.cod_municipio = c.cod_municipio
    group by 1, 2
),

pct as (
    select
        ano,
        causa,
        coalesce(graves_lista, 0) as graves_lista,
        coalesce(graves_demais, 0) as graves_demais,
        100.0 * coalesce(graves_lista, 0) / nullif(sum(coalesce(graves_lista, 0)) over (partition by ano), 0) as pl,
        100.0 * coalesce(graves_demais, 0) / nullif(sum(coalesce(graves_demais, 0)) over (partition by ano), 0) as pd
    from base
)

select
    ano,
    causa,
    graves_lista,
    graves_demais,
    round(pl, 1) as pct_lista,
    round(pd, 1) as pct_demais,
    round(pl / nullif(pd, 0), 2) as razao,
    {{ metrica_causa_pesa_mais('pl / nullif(pd, 0)') }} as pesa_mais
from pct
