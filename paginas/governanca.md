---
title: Governança
nav_order: 7
permalink: /governanca/
---

# Governança

Na entrega final, a plataforma passou a ser **governada**: cada número tem uma definição só, o
caminho de cada coluna está descrito da fonte pública até quem a usa, o dado pessoal foi analisado
à luz da LGPD e cada usuário do banco só enxerga o que precisa.

<div class="numeros" markdown="0">
  <div class="numero"><span class="valor">3 métricas</span><span class="rotulo">cada uma com uma regra, uma descrição e um lugar</span></div>
  <div class="numero"><span class="valor">93,1%</span><span class="rotulo">das pessoas reidentificáveis com 4 informações</span></div>
  <div class="numero"><span class="valor">0,0%</span><span class="rotulo">depois de generalizar para ano, UF, sexo e faixa de idade</span></div>
  <div class="numero"><span class="valor">4 papéis</span><span class="rotulo">no banco, com recorte de linha e de coluna</span></div>
</div>

## Métricas num lugar só

Até a E3, "grave" (`mortos > 0 or feridos_graves > 0`) estava escrito em dois modelos, e o painel
fazia o próprio ranking. Se alguém mudasse a regra num lugar, os números deixariam de bater **sem
nenhum teste falhar**. Agora cada métrica tem uma regra, uma descrição e uma forma de agregar, e
cada uma mora num lugar só.

| Métrica | O que é | Onde aparece |
|---|---|---|
| `graves` | acidentes com ao menos um morto ou ferido grave | o fato e os dois marts de risco |
| `graves_por_100_mil` | graves do município no ano por 100 mil habitantes | `mart_risco_municipio_ano` |
| `anos_no_top_50` | em quantos anos o trecho ficou entre os 50 com mais graves | `mart_persistencia_trecho` |

<ol class="fluxo" markdown="0">
  <li><strong>Regra</strong>macro SQL do dbt, que os modelos chamam em vez de repetir</li>
  <li><strong>Descrição</strong>um bloco <code>doc()</code> por métrica, igual em toda coluna</li>
  <li><strong>Agregação</strong><code>semantic_models</code> e <code>metrics</code> do MetricFlow</li>
</ol>

{: .destaque }
A definição **mudou de lugar, e não de valor**. Um teste compara a tabela nova com a conta antiga
do painel, trecho a trecho, e prova que a troca não muda nada do que o painel mostra.

## Catálogo e linhagem

O catálogo e a linhagem ficam no próprio dbt e aparecem no `dbt docs`: toda coluna das tabelas de
consumo tem descrição (também gravada no banco, como `COMMENT`), as fontes dizem quem produz o dado
e qual programa o grava, e as *exposures* põem o painel e o ETL reverso no fim do grafo.

```mermaid
flowchart LR
    PRF["PRF<br/>datatran&lt;ano&gt;.zip"] --> LD["download + carga"] --> SO[("origem<br/>versão vigente")]
    IBGE["APIs do IBGE"] --> IG["ingestão IBGE"] --> SI[("ibge.*")]
    SO --> STG["staging"]
    SI --> STG
    STG --> FCT["fct_ocorrencia"] --> MT["mart_risco_trecho_ano"] --> MP["mart_persistencia_trecho"]
    STG --> MM["mart_risco_municipio_ano"]
    MT --> EP[/"painel"/]
    MP --> EP
    MM --> EP
    MP --> EE[/"ETL reverso"/]
```

**O caminho de um número.** "Anos no top 50", na tela do painel, de trás para a frente:

<ol class="fluxo" markdown="0">
  <li><strong>painel</strong>lê a coluna, não calcula</li>
  <li><strong>persistência</strong>conta os anos no top 50</li>
  <li><strong>risco por ano</strong>posição ≤ 50 pelo número de graves</li>
  <li><strong>fato</strong>grave e chave do trecho, pela macro</li>
  <li><strong>origem</strong>a versão vigente de cada ano</li>
  <li><strong>arquivo da PRF</strong>o ZIP público, com SHA-256</li>
</ol>

## LGPD

A PRF publica os acidentes **sem nome, CPF ou placa**. Mesmo assim, a LGPD considera pessoal o dado
que torna alguém **identificável**, e a medição abaixo mostra que aqui ele torna. Esta é a leitura
da Squad, feita para a disciplina, e não um parecer jurídico.

| Dado | Por que importa |
|---|---|
| idade, sexo, nacionalidade, naturalidade | características da pessoa envolvida |
| **estado físico** (ileso, ferido, óbito) | dado referente à saúde: **dado sensível** |
| data, hora, BR, km, município, coordenada, veículo | não identificam sozinhos, mas permitem achar a pessoa |

### Risco de reidentificação

Quantas pessoas ficam sozinhas quando se cruza o que uma notícia publicaria sobre um acidente?
Medido nas 4,4 milhões de pessoas com sexo e idade informados:

| Combinação | Pessoas únicas |
|---|---|
| dia + município + sexo + idade | **93,1%** |
| mês + município + sexo + faixa de 10 anos | 17,8% |
| ano + município + sexo + faixa de 10 anos | 2,3% |
| ano + UF + sexo + faixa de 10 anos | **0,0%** |

"Homem de 34 anos morre na BR-101 em Palhoça" traz exatamente as quatro informações da primeira
linha. Junto com a base, a notícia revela o estado físico de todos os envolvidos. Das 120 mil
mortes, 94,6% são únicas.

### Base legal, retenção e descarte

| Ponto | Como tratamos |
|---|---|
| **Base legal** | estudo por órgão de pesquisa (art. 7º, IV, e art. 11, II, c, para o dado sensível) e uso do dado público na mesma finalidade em que a PRF o publicou (art. 7º, § 3º) |
| **Finalidade** | a pergunta é sobre trechos e municípios, e não sobre pessoas: nenhuma tabela de consumo tem linha por pessoa |
| **Retenção** | até o fim da disciplina; depois ficam só o código, a documentação e as tabelas de consumo |
| **Descarte** | `docker compose down -v` apaga todos os volumes com dado pessoal; nada disso está no repositório |

{: .atencao }
**Pendência encontrada pela análise:** o tópico do CDC (E2) guarda as mudanças da tabela `pessoa`
com retenção infinita. A recomendação é limitar a 7 dias: o consumidor grava tudo no Delta em cerca
de 1 s.

## Controle de acesso

Até a E3, todos os serviços usavam o mesmo usuário, com acesso total. Agora vale o **privilégio
mínimo**. O mesmo `SELECT` sobre a tabela de ocorrências dá três respostas:

| Papel | Quem usa | Pode ler | Ocorrências que vê |
|---|---|---|---|
| `blackspot` | carga, dbt, orquestração | tudo | 2.256.084, das 27 UFs |
| `analista_df` | quem analisa o DF | a própria UF; `pessoa` sem dado pessoal | 22.647 |
| `analista_sc` | quem analisa SC | a própria UF; `pessoa` sem dado pessoal | 248.563 |
| `painel_leitor` | o painel | só as tabelas de consumo | nenhuma: *permission denied* |

<div class="cartoes" markdown="0">
  <div class="cartao">
    <span class="cartao-titulo">Recorte de linha</span>
    <span class="cartao-texto"><em>Row level security</em> na <code>ocorrencia</code>: a linha só aparece
    se a UF for a do analista. A UF de cada um fica numa tabela que os analistas não conseguem ler.</span>
  </div>
  <div class="cartao">
    <span class="cartao-titulo">Recorte de coluna</span>
    <span class="cartao-texto">Da <code>pessoa</code>, o analista lê só o papel no acidente e o estado
    físico. <code>SELECT idade</code> e <code>SELECT *</code> são recusados.</span>
  </div>
  <div class="cartao">
    <span class="cartao-titulo">Sobrevive ao dbt</span>
    <span class="cartao-texto">O dbt recria as tabelas a cada execução. A permissão é dada por padrão no
    schema, então toda tabela de consumo já nasce legível pelo painel.</span>
  </div>
</div>

Detalhes no repositório: [métricas](https://github.com/cibelinda/Engenharia-Dados-Seguranca-Viaria/blob/main/docs/e4/metricas.md),
[linhagem](https://github.com/cibelinda/Engenharia-Dados-Seguranca-Viaria/blob/main/docs/e4/linhagem.md),
[LGPD](https://github.com/cibelinda/Engenharia-Dados-Seguranca-Viaria/blob/main/docs/e4/lgpd.md) e
[acesso](https://github.com/cibelinda/Engenharia-Dados-Seguranca-Viaria/blob/main/docs/e4/acesso.md).
