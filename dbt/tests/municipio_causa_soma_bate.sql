-- As causas de um município num ano somam os mesmos acidentes graves do ranking de municípios.
with causas as (
    select cod_municipio, ano, sum(graves) as graves
    from {{ ref('mart_causa_municipio_ano') }} group by 1, 2
),
ranking as (
    select cod_municipio, ano, graves
    from {{ ref('mart_risco_municipio_ano') }} where graves > 0
)
select coalesce(c.cod_municipio, r.cod_municipio) as cod_municipio,
       coalesce(c.ano, r.ano) as ano, c.graves as nas_causas, r.graves as no_ranking
from causas c
full join ranking r using (cod_municipio, ano)
where c.graves is distinct from r.graves
