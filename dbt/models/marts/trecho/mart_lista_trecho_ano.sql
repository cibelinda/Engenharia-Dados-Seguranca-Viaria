-- Os 20 trechos com mais acidentes graves de cada ano, na ordem da lista do painel (aba "Trechos
-- mais graves"). Uma linha por ano e posição na lista (1 a 20, sem empate: ver coluna ordem).
-- Traz junto o que o painel mostra de cada trecho: o município principal (dim_trecho), em quantos
-- anos ficou no top 50 (mart_persistencia_trecho) e se já estava no top 50 no ano anterior.
{{ config(indexes=[{'columns': ['ano', 'ordem'], 'unique': True}]) }}

with ordenado as (
    select
        ano,
        row_number() over (partition by ano order by graves desc, chave_trecho) as ordem,
        chave_trecho,
        rotulo,
        graves,
        mortos
    from {{ ref('mart_risco_trecho_ano') }}
    where br <> 0 and graves > 0
),

primeiro_ano as (
    select min(ano) as ano from {{ ref('mart_risco_trecho_ano') }}
)

select
    o.ano,
    o.ordem,
    o.chave_trecho,
    o.rotulo,
    t.municipio_principal,
    o.graves,
    o.mortos,
    p.anos_no_top_50,
    -- NULL no primeiro ano da série, que não tem ano anterior.
    case when o.ano > (select ano from primeiro_ano)
         then coalesce(a.no_top_50, false) end as no_top_50_ano_anterior
from ordenado o
join {{ ref('dim_trecho') }} t on t.chave_trecho = o.chave_trecho
join {{ ref('mart_persistencia_trecho') }} p on p.chave_trecho = o.chave_trecho
left join {{ ref('mart_risco_trecho_ano') }} a on a.chave_trecho = o.chave_trecho and a.ano = o.ano - 1
where o.ordem <= {{ metrica_lista_n() }}
