-- Os 20 municípios com mais acidentes graves de cada ano, na ordem da lista do painel (aba
-- "Municípios mais perigosos"). Uma linha por ano e posição na lista (1 a 20, sem empate: ver
-- coluna ordem), com o que o painel mostra e se o município já estava no top 20 no ano anterior.
{{ config(indexes=[{'columns': ['ano', 'ordem'], 'unique': True}]) }}

with ordenado as (
    select
        ano,
        row_number() over (partition by ano order by graves desc, nome, cod_municipio) as ordem,
        cod_municipio,
        nome,
        uf,
        graves,
        mortos,
        populacao
    from {{ ref('mart_risco_municipio_ano') }}
    where graves > 0
),

primeiro_ano as (
    select min(ano) as ano from {{ ref('mart_risco_municipio_ano') }}
)

select
    o.ano,
    o.ordem,
    o.cod_municipio,
    o.nome,
    o.uf,
    o.graves,
    o.mortos,
    o.populacao,
    -- NULL no primeiro ano da série, que não tem ano anterior.
    case when o.ano > (select ano from primeiro_ano)
         then coalesce(a.no_top_20, false) end as no_top_20_ano_anterior
from ordenado o
left join {{ ref('mart_risco_municipio_ano') }} a
  on a.cod_municipio = o.cod_municipio and a.ano = o.ano - 1
where o.ordem <= {{ metrica_lista_n() }}
