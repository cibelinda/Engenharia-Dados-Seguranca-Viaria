-- Por que acontecem os acidentes graves de cada município. Uma linha por município, ano e
-- causa harmonizada (dim_causa). Lida pelo painel (ficha do município, ao clicar no mapa).
-- O acidente é ligado ao município como em mart_risco_municipio_ano (int_ocorrencia_municipio),
-- então a soma de graves de um município num ano é a mesma das duas tabelas.
{{ config(indexes=[{'columns': ['cod_municipio', 'ano']}]) }}

select
    l.cod_municipio,
    f.ano,
    coalesce(c.grupo, 'Sem causa') as grupo,
    coalesce(c.causa, 'Sem causa') as causa,
    count(*) as graves,
    sum(f.mortos) as mortos
from {{ ref('int_ocorrencia_municipio') }} l
join {{ ref('fct_ocorrencia') }} f using (id_lote, id)
left join {{ ref('dim_causa') }} c using (id_causa)
where l.cod_municipio is not null
  and f.grave
group by 1, 2, 3, 4
