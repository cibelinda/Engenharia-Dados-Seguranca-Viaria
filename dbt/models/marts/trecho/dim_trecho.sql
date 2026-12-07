-- Dimensão de trecho. Granularidade: UM TRECHO DE 10 KM de rodovia federal, BR + UF + faixa
-- de km (floor(km / 10) * 10, regra do contrato em docs/e3/README.md), que tenha ao menos um
-- acidente de 2007 em diante. A UF faz parte do trecho: a BR-116 km 0–10 no CE e na BA são
-- trechos diferentes, porque a PRF recomeça o km em cada UF.
--
-- Fora daqui (o fato fica com chave_trecho NULL): br = 0 (rodovia não identificada) e
-- acidentes sem br, uf ou km.
--
-- Atributos de qualidade, porque o km também tem sujeira:
--   km_isolado : o trecho tem 5 acidentes ou menos nos 20 anos e fica a mais de 100 km do
--                último trecho anterior com mais de 5 acidentes na mesma BR e UF. Ex.: a BR-040
--                em MG tem acidentes todo ano até o km 830, e depois um acidente aqui e ali nos
--                km 1.030, 2.140, 2.240... até o 9.960. É o km digitado errado, quase sempre.
--                A comparação é com o último trecho "cheio", e não com o vizinho, porque os kms
--                errados formam cadeias (2.140 e 2.240 estão a 100 km um do outro).
--                O trecho fica no ranking, mas quase nunca sobe nele.
--   geom_centro: o centro dos acidentes do trecho com coordenada confiável (BAT, sem o ponto
--                padrão). NULL no trecho que só tem acidente do BR-Brasil ou ponto padrão.
--   municipio_principal: o município (IBGE) onde aconteceu a maior parte dos acidentes do
--                trecho, pela mesma ligação acidente -> município da mart_risco_municipio_ano
--                (int_ocorrencia_municipio). Empate fica com o menor código. Um trecho de 10 km
--                pode cortar dois ou três municípios: é o principal, e não o único.
{{ config(indexes=[{'columns': ['chave_trecho'], 'unique': True}]) }}

with trecho as (
    select
        chave_trecho,
        min(br) as br,
        min(uf) as uf,
        min(floor(km / 10) * 10)::int as km_inicio,
        min(ano) as primeiro_ano,
        max(ano) as ultimo_ano,
        count(*) as acidentes,
        st_centroid(st_collect(geom) filter (where coordenada_confiavel)) as geom_centro
    from {{ ref('fct_ocorrencia') }}
    where chave_trecho is not null
    group by chave_trecho
),

municipio_do_trecho as (
    select distinct on (f.chave_trecho) f.chave_trecho, l.cod_municipio
    from {{ ref('fct_ocorrencia') }} f
    join {{ ref('int_ocorrencia_municipio') }} l using (id_lote, id)
    where f.chave_trecho is not null and l.cod_municipio is not null
    group by f.chave_trecho, l.cod_municipio
    order by f.chave_trecho, count(*) desc, l.cod_municipio
),

com_anterior as (
    select
        *,
        max(case when acidentes > 5 then km_inicio end) over (
            partition by br, uf order by km_inicio
            rows between unbounded preceding and 1 preceding) as km_anterior_cheio
    from trecho
)

select
    c.chave_trecho,
    c.br,
    c.uf::text as uf,
    c.km_inicio,
    c.km_inicio + 10 as km_fim,
    'BR-' || lpad(c.br::text, 3, '0') || '/' || c.uf || ' km ' || c.km_inicio || '–' || (c.km_inicio + 10) as rotulo,
    c.primeiro_ano,
    c.ultimo_ano,
    (c.acidentes <= 5 and c.km_inicio - c.km_anterior_cheio > 100) is true as km_isolado,
    c.geom_centro::geometry(Point, 4674) as geom_centro,
    m.cod_municipio as cod_municipio_principal,
    d.nome as municipio_principal
from com_anterior c
left join municipio_do_trecho m on m.chave_trecho = c.chave_trecho
left join {{ ref('dim_municipio') }} d on d.cod_municipio = m.cod_municipio and d.atual
