---
title: Por que ali
nav_order: 9
permalink: /pontos-negros/
---

# Por que ali: o que os pontos negros têm de diferente

O ranking diz **onde** estão os pontos negros. Depois da apresentação de 18/11, a pergunta passou a
ser **por quê**. Três partes independentes responderam: um mapa no painel, o perfil dos acidentes
de cada trecho e o relevo do IBGE.

**Ponto negro**, aqui, é o trecho que ficou **3 anos ou mais entre os 50 mais graves**: 96 trechos,
que são 1,3% dos trechos e concentram 17,4% dos acidentes graves.

<div class="numeros" markdown="0">
  <div class="numero"><span class="valor">87%</span><span class="rotulo">dos graves dos pontos negros em área urbana, contra 35%</span></div>
  <div class="numero"><span class="valor">24%</span><span class="rotulo">em pista simples, contra 70% nos demais trechos</span></div>
  <div class="numero"><span class="valor">4,6×</span><span class="rotulo">mais pontos negros em planícies do que o esperado</span></div>
  <div class="numero"><span class="valor">48%</span><span class="rotulo">dos pontos negros têm a colisão traseira como tipo principal</span></div>
</div>

## O mapa

O painel ganhou uma aba nova, **Mapa dos pontos negros**, que é a primeira. Filtros de ano e UF.

<div class="cartoes" markdown="0">
  <div class="cartao">
    <span class="cartao-titulo">Círculos</span>
    <span class="cartao-texto">Um por trecho de 10 km com acidente grave no ano. O tamanho é o número de
    graves; a cor, em quantos anos o trecho ficou no top 50.</span>
  </div>
  <div class="cartao">
    <span class="cartao-titulo">Mancha de densidade</span>
    <span class="cartao-texto">Os 134 mil acidentes graves com coordenada confiável, só com o ano e o
    ponto: sem data, hora nem pessoa.</span>
  </div>
  <div class="cartao">
    <span class="cartao-titulo">Municípios</span>
    <span class="cartao-texto">Graves por 100 mil habitantes, em cinza quando o município teve menos de
    10 graves no ano. Contornos simplificados: de 100 MB para 3 MB.</span>
  </div>
  <div class="cartao">
    <span class="cartao-titulo">Ficha do trecho</span>
    <span class="cartao-texto">Graves e mortos no ano, anos no top 50, o perfil dos acidentes e o relevo
    de cada trecho.</span>
  </div>
</div>

Só há coordenada desde 2017. De 2019 a 2024, metade das coordenadas é um ponto padrão da PRF, e não
o local do acidente: esses pontos ficam fora do mapa.

## O perfil: a travessia urbana

Com o que a PRF já registra em cada acidente (traçado, pista, uso do solo, luz, tempo, causa e
tipo), comparamos os acidentes graves dos pontos negros com os dos demais trechos.

| Atributo | Pontos negros | Demais trechos |
|---|---|---|
| Área urbana | **87,4%** | 34,9% |
| Noite | 40,0% | 40,9% |
| Chuva | 9,3% | 13,0% |
| Declive (2017+) | 5,5% | 9,8% |
| Curva | 9,8% | 22,4% |
| Pista simples | **23,8%** | 70,4% |

- **O ponto negro típico é a travessia urbana em pista dupla ou múltipla, em reta**, e não a serra
  nem a pista simples.
- **O tipo de acidente confirma:** a colisão traseira é o tipo principal de 48% dos pontos negros
  (12% dos demais); o atropelamento, de 19% (6%). Nos demais trechos, lidera a colisão frontal.
- **A noite não separa os dois grupos.**
- **A conclusão não depende do corte:** o sentido é o mesmo com 1 ou 10 anos no top 50, sem o ano
  parcial de 2026 e em cada sistema da PRF separado.

## O relevo: o litoral, e não a serra

A geomorfologia do IBGE (120 mil polígonos, escala 1:250.000) diz em que relevo fica cada trecho.

| Relevo | Pontos negros | Demais trechos |
|---|---|---|
| Planícies | **27,4%** | 6,0% |
| Tabuleiros | **23,2%** | 8,6% |
| Depressões | 7,4% | 32,4% |
| Serras | 5,3% | 4,6% |

Planícies e tabuleiros, no Brasil, são sobretudo o **litoral**, onde ficam as regiões metropolitanas
cortadas pela BR-101 e pela BR-116. A hipótese, ainda não verificada, é que o relevo esteja medindo
urbanização e tráfego, e não o terreno.

## O retrato

<ol class="fluxo" markdown="0">
  <li><strong>Persistente</strong>7 trechos no top 50 em todos os 19 anos</li>
  <li><strong>Urbano</strong>87% dos graves em área urbana</li>
  <li><strong>Pista dupla, em reta</strong>e não a serra</li>
  <li><strong>No litoral</strong>planícies e tabuleiros</li>
  <li><strong>Traseira e atropelamento</strong>e não a colisão frontal</li>
</ol>

O ponto negro é a **rodovia federal virando avenida numa região metropolitana**.

{: .atencao }
**É comparação, e não causa.** Os pontos negros são escolhidos pelo **número** de acidentes graves,
e não pelo risco por veículo. Travessia urbana tem mais tráfego, e o volume de tráfego não está nos
dados da PRF. Nada aqui diz que a pista dupla é mais perigosa.

Detalhes no repositório: [mapa](https://github.com/cibelinda/Engenharia-Dados-Seguranca-Viaria/blob/main/docs/e4/mapa.md)
e [perfil](https://github.com/cibelinda/Engenharia-Dados-Seguranca-Viaria/blob/main/docs/e4/perfil.md).
