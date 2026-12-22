# IBGE Aprovação

Plataforma independente de preparação para a seleção de Recenseador do 12º Censo Agropecuário, Florestal e Aquícola.

## Informações oficiais da seleção

- Edital: nº 03/2026.
- Banca organizadora: Fundação Cesgranrio.
- Data prevista da prova: 31 de janeiro de 2027, das 13h às 17h (horário de Brasília).
- Duração: 4 horas.
- Estrutura: 60 questões de múltipla escolha, com cinco alternativas.
- Língua Portuguesa: 15 questões.
- Matemática: 15 questões.
- Conhecimentos Técnicos: 30 questões.

**Fontes oficiais:** [Edital nº 03/2026](https://ftp.ibge.gov.br/edital/PSS_Censo_Agro/2026_03/EDITAL_03_2026_PSS_RECENSEADOR_IBGE.pdf) e [apostila técnica do 12º Censo](https://ftp.ibge.gov.br/edital/PSS_Censo_Agro/2026_02/Edital_2_2026_AC_ACQ_Apostila_de_Estudo_dos_conhecimentos_tecnicos.pdf), ambos no FTP oficial do IBGE. Como referência histórica de estilo, também é disponibilizada a [prova de Recenseador IBGE/Cesgranrio de 2010](https://arquivos.qconcursos.com/prova/arquivo_prova/2770/cesgranrio-2010-ibge-recenseador-prova.pdf); ela tinha 50 questões, quatro alternativas e disciplinas diferentes, portanto não deve ser confundida com o formato do edital atual.

## Recursos

- Banco com **216 questões autorais**: 55 de Português, 60 de Matemática e 101 de Conhecimentos Técnicos.
- Simulado completo no quantitativo do edital.
- Desafio diário de 20 questões (5 de Português, 5 de Matemática e 10 Técnicas), com seleção estável por dia e sequência de dias concluídos.
- Caderno automático de erros: questões erradas ou deixadas em branco são guardadas para revisão; ao acertá-las na revisão, saem da lista.
- Treino rápido, prova surpresa, treino por matéria e revisão automática dos erros.
- Questões embaralhadas para gerar novas combinações.
- Resultado por disciplina e verificação dos critérios mínimos do edital no simulado completo (18 pontos no total e ao menos 1 ponto em cada disciplina).
- Cronômetro, navegação, correção comentada e histórico local.
- Interface responsiva para celular e computador.
- Sem cadastro: o histórico fica salvo no navegador do próprio dispositivo.

## Publicação pelo GitHub Pages

O repositório contém um workflow em `.github/workflows/deploy.yml` para publicar pelo GitHub Actions.

1. Abra **Settings → Pages**.
2. Em **Build and deployment**, selecione **GitHub Actions**.
3. Confirme que o workflow `Deploy IBGE Aprovação to GitHub Pages` executou com sucesso na aba **Actions**.
4. O endereço esperado do site é [https://vertyms.github.io/IBGE/](https://vertyms.github.io/IBGE/). Confirme em **Settings → Pages** se a publicação foi concluída e se esse é o endereço exibido.

O repositório está público para permitir a publicação gratuita pelo GitHub Pages. Não armazene senhas, tokens, dados pessoais ou arquivos privados nele.

## Importante

As questões do banco são **autorais e não oficiais**; servem para treino e revisão, não reproduzem questões da Cesgranrio. As questões técnicas autorais foram ampliadas com base na apostila oficial disponibilizada pelo IBGE, mas não substituem sua leitura integral. O conteúdo programático deve seguir o edital e eventuais retificações. Confira o edital e eventuais retificações nos canais oficiais.

O histórico de desempenho é armazenado apenas no `localStorage` do navegador: não sincroniza entre aparelhos e pode ser apagado ao limpar os dados do navegador.
