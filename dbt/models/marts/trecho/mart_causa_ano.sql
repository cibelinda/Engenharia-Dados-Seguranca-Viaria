-- Por que acontecem os acidentes graves no país. Uma linha por ano e causa harmonizada
-- (dim_causa), com o peso da causa e do grupo dela no ano. Lida pelo painel (aba "Trechos mais
-- graves"). Conta todos os acidentes graves, inclusive os sem trecho (br = 0).
{{ config(indexes=[{'columns': ['ano']}]) }}

with por_causa as (
    select
        f.ano,
        coalesce(c.grupo, 'Sem causa') as grupo,
        coalesce(c.causa, 'Sem causa') as causa,
        count(*) as graves,
        sum(f.mortos) as mortos
    from {{ ref('fct_ocorrencia') }} f
    left join {{ ref('dim_causa') }} c using (id_causa)
    where f.grave
    group by 1, 2, 3
)

select
    ano,
    grupo,
    causa,
    graves,
    mortos,
    round(100.0 * graves / sum(graves) over (partition by ano), 1) as pct_graves,
    round(100.0 * sum(graves) over (partition by ano, grupo) / sum(graves) over (partition by ano), 1)
        as pct_grupo
from por_causa
