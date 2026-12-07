-- Por que acontecem os acidentes graves de cada trecho, somando todos os anos (2007 em diante,
-- inclusive o corrente). Uma linha por trecho e causa. Lida pelo painel (ficha do trecho, "Em
-- todos os anos").
{{ config(indexes=[{'columns': ['chave_trecho']}]) }}

select
    chave_trecho,
    grupo,
    causa,
    sum(graves) as graves,
    sum(mortos) as mortos
from {{ ref('mart_causa_trecho_ano') }}
group by 1, 2, 3
