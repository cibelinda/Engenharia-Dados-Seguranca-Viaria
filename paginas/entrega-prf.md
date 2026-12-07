---
title: Entrega à PRF
nav_order: 8
permalink: /entrega-prf/
---

# Entrega à PRF: o ETL reverso

O painel mostra os pontos negros a quem abre o painel. O **ETL reverso** leva a resposta a quem
age sobre eles: a **superintendência da PRF em cada UF**, que decide todo mês onde pôr viatura e
fiscalização e em que trechos pedir radar ou obra ao DNIT.

<div class="numeros" markdown="0">
  <div class="numero"><span class="valor">135</span><span class="rotulo">trechos críticos, no top 50 em pelo menos um ano completo</span></div>
  <div class="numero"><span class="valor">21 UFs</span><span class="rotulo">com trecho crítico, de 1 a 18 por UF</span></div>
  <div class="numero"><span class="valor">20 ms</span><span class="rotulo">para gerar e publicar todos os arquivos</span></div>
  <div class="numero"><span class="valor">18 KB</span><span class="rotulo">uma geração inteira</span></div>
</div>

## O que a PRF ganha

Hoje a superintendência vê os acidentes do ano. O que a lista acrescenta é a **persistência**: o
trecho que fica entre os 50 mais graves do país ano após ano é um ponto negro de verdade, e não o
azar de um ano.

{: .destaque }
**Exemplo, MG:** a BR-381, do km 480 ao 490, ficou entre os 50 trechos mais graves do país em
**todos os 19 anos completos** (2007 a 2025), com 1.068 acidentes graves nesses anos. Em 2025 foi o
8º trecho mais grave do país, com 67 acidentes graves e 9 mortos.

## Como chega

<ol class="fluxo" markdown="0">
  <li><strong>dbt build</strong>todo dia às 03:00, no Dagster</li>
  <li><strong>ETL reverso</strong>lê dois marts e separa por UF, sem calcular nada</li>
  <li><strong>Geração nova</strong>um CSV por UF e um manifesto com SHA-256</li>
  <li><strong>Link "atual"</strong>trocado só no fim, de uma vez</li>
</ol>

- **Um arquivo por UF**, em `;` e UTF-8 com BOM, para abrir no Excel em português sem configurar
  nada. A permissão da pasta de cada UF decide quem lê: Minas não precisa ver a lista de São Paulo.
- **Só escreve quando o dado muda.** Sem mudança, a execução termina sem gravar nada.
- **Troca atômica.** A geração nova é escrita numa pasta própria, e o link `atual` só aponta para
  ela no fim: a PRF nunca abre um arquivo pela metade.
- **Não calcula métrica.** Se a definição de "grave" ou do top 50 mudar, muda na camada de
  métricas, e o arquivo acompanha.

| Coluna | O que é |
|---|---|
| `trecho` | BR, UF e faixa de 10 km (ex.: BR-381/MG km 480–490) |
| `anos_completos_no_top_50` | em quantos anos completos ficou entre os 50 mais graves do país |
| `primeiro_ano_no_top_50`, `ultimo_ano_no_top_50` | desde quando e até quando |
| `graves_nos_anos_no_top_50` | acidentes graves somados nesses anos |
| `graves_ano_referencia`, `mortos_ano_referencia` | o trecho no último ano completo |
| `posicao_ano_referencia` | posição no ranking nacional desse ano (1 = o pior) |

## A decisão: CSV, tabela ou API (ADR 0006)

Três formas de levar o dado, medidas com o banco carregado, para o consumidor de MG:

| | **A. CSV agendado** | B. Tabela no banco | C. API |
|---|---|---|---|
| Entregar a lista de uma UF | **20,0 ms** (gerar tudo) | 15,5 ms | 17,5 ms |
| Serviço a mais no ar | **nenhum** | nenhum | 35 MiB |
| Consumidor precisa de | **abrir uma planilha** | rede, credencial e SQL | rede e um cliente HTTP |
| **Destino fora do ar** | **falha em 18 ms; a PRF continua com a geração anterior** | espera 3,2 s e fica sem nada | o mesmo que B |

{: .destaque }
**O desempenho não decidiu:** com 135 linhas, as três opções custam o mesmo. Decidiu o que
acontece quando algo cai. Com o CSV, a PRF continua com a última lista; consultando o banco, ela
fica sem nada. A opção nula ganhou.

**O que se perde:** o dado tem a idade da última geração (até um dia depois do `dbt build`, e até
um mês depois da PRF), e não há volta: a PRF não consegue dizer pelo mesmo caminho "fizemos operação
neste trecho".

Detalhes no repositório: [ETL reverso](https://github.com/cibelinda/Engenharia-Dados-Seguranca-Viaria/blob/main/docs/e4/etl-reverso.md)
e [ADR 0006](https://github.com/cibelinda/Engenharia-Dados-Seguranca-Viaria/blob/main/docs/adr/0006-trechos-criticos-entregues-por-csv-agendado.md).
