-- Por que acontecem os acidentes graves de cada trecho, ano a ano. Uma linha por trecho, ano e
-- causa harmonizada (dim_causa). Lida pelo painel (ficha do trecho, "Em <ano>").
{{ config(indexes=[{'columns': ['chave_trecho', 'ano']}]) }}

select
    f.chave_trecho,
    f.ano,
    coalesce(c.grupo, 'Sem causa') as grupo,
    coalesce(c.causa, 'Sem causa') as causa,
    count(*) as graves,
    sum(f.mortos) as mortos
from {{ ref('fct_ocorrencia') }} f
left join {{ ref('dim_causa') }} c using (id_causa)
where f.grave and f.chave_trecho is not null
group by 1, 2, 3, 4
