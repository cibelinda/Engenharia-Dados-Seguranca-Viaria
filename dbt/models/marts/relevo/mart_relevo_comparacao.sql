-- Em que relevo estão os pontos negros, comparado com o resto da malha (#59).
-- Granularidade: UM TIPO DE RELEVO (compartimento do IBGE).
--
--   ponto negro : a coluna ponto_negro da mart_persistencia_trecho (regra na macro
--                 metrica_ponto_negro, em macros/metricas.sql: 3 anos ou mais no top 50).
--                 Lida de lá, e não recalculada aqui, para a regra ficar num lugar só.
--   pct_pontos_negros  : dos pontos negros com relevo, quantos % estão neste tipo de relevo;
--   pct_demais_trechos : o mesmo para os outros trechos com relevo;
--   razao              : pct_pontos_negros / pct_demais_trechos. Acima de 1, o tipo de relevo
--                        tem mais pontos negros do que o esperado pelo tamanho da malha nele.
--
-- Só entram os trechos com geom_centro (dim_trecho_relevo), ou seja, com coordenada do BAT.
-- É comparação, e não causa: um relevo pode concentrar pontos negros porque concentra
-- cidades grandes e tráfego, e não pelo terreno.
with trecho as (
    select
        r.tipo_relevo,
        p.ponto_negro
    from {{ ref('dim_trecho_relevo') }} r
    join {{ ref('mart_persistencia_trecho') }} p using (chave_trecho)
),

por_relevo as (
    select
        tipo_relevo,
        count(*)::integer as trechos,
        (count(*) filter (where ponto_negro))::integer as pontos_negros,
        (count(*) filter (where not ponto_negro))::integer as demais_trechos
    from trecho
    group by tipo_relevo
),

com_pct as (
    select
        *,
        round(100.0 * pontos_negros / nullif(sum(pontos_negros) over (), 0), 1) as pct_pontos_negros,
        round(100.0 * demais_trechos / nullif(sum(demais_trechos) over (), 0), 1) as pct_demais_trechos
    from por_relevo
)

select
    tipo_relevo,
    trechos,
    pontos_negros,
    pct_pontos_negros,
    pct_demais_trechos,
    round(pct_pontos_negros / nullif(pct_demais_trechos, 0), 2) as razao
from com_pct
