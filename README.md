# OFICINA DE FÁBRICAS

**Projeto independente — candidato de desenvolvimento (P06). Não instalado, não homologado como produto final.**

## Escopo funcional e arquitetura

Natureza: Programa de planejamento de fábrica civil, oficina especializada.

Design e fluxo: Mapa de espaço, entrada/saída, biblioteca de estações, layout 2D/3D, simulação de fluxo e gargalos, relatórios de recursos. Cenário de reciclagem plástico/filamento como fixture de simulação.

Arquitetura de código e contratos: fconstrutor/layout/{modelo,restricoes}; flow/{eventos,filas,capacidade}; catalogo/estacoes; sim/runner; report; ui. Modelar materiais e fluxo sem acionar equipamentos físicos.

Motores, reuso e integrações: OFICINA/ROBOFICINA, METRON, ANATOMIA INDUSTRIAL, MATÉRIA e BIM; simulação primeiro e contratos de estações.

Etapas/dependências de execução futura: Planta virtual simples > simulação de eventos > comparação layouts > relatório e revisão industrial.

Testes e critério de aceite: Conservação de fluxo, lotes, fila/gargalo, estação ausente, mudança de área e rollback. Operação real somente após revisão técnica, segurança e requisitos aplicáveis.

Vistas propostas: P06-T01 Mapa de fábrica  |  P06-T02 Estações & fluxo  |  P06-T03 Simulação & relatórios  |  Índice

## Evidência anterior e limites

Inventário R3 v6, 31/12/2026: R1.2 63 testes; rollback 53; launcher recorte fonte verificado; 38 base +8 overlay

DES/cena virtual, sem hardware ou motor 3D industrial homologado; candidato fonte.

Arquivo ZIP candidato original verificado por SHA256; seleção não destrutiva de texto..

## Publicação e dependências

Esta seleção preserva apenas fontes textuais próprias revisadas, testes e fixtures sintéticas identificadas. Exclui executáveis, imagens, dados privados, capturas, provas locais, backups e fornecedores com aprovação pública pendente. Não equivale ao pacote executável completo; executar apenas em ambiente de desenvolvimento auditado. Nenhuma nova suíte foi executada nesta triagem.

- Reuso interno de outros motores e/ou ativos não redistribuído: verificar direitos antes de compor publicação executável.

## R13 — execução pública independente e experimento de capacidade
A distribuição textual agora executa sem os fornecedores não redistribuídos. A validação
local própria cobre AABB de estações retangulares e DAG de ligações; quando os dois
fornecedores estão presentes, as verificações originais continuam adicionais. A interface e o campo
`validation_backend` do comparativo distinguem os caminhos; não é evidência de homologação ARGOS/SENTINELA.

Na bancada 02 selecione a estação; na bancada 03 use **+1 capacidade (estação selecionada)**.
O sistema compara o mesmo layout e a mesma demanda/semente, mudando apenas capacidade
virtual. O relatório mostra deltas emparelhados de concluídos e descartes, intervalo
observado de deltas, contagens de vitórias/empates/derrotas e espera p95 quando todas
as sementes têm conclusão. Ausência de espera observada não é zero. Não se propõe uma
escolha econômica: custo marginal da estação é desconhecido, portanto o experimento
mantém custos declarados e suspende recomendação Pareto. Nenhum equipamento comandado.

Testes: `python -m unittest discover -s tests -q`; `python qa.py`; smoke Tk Windows
(`PYTHONPATH=.`): `python tests/smoke_capacity_r13.py`.
