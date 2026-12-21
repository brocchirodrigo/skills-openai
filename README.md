# Skills para Codex e ChatGPT

Catálogo pesquisável, em português, das skills para Codex e ChatGPT publicadas nos repositórios oficiais do GitHub.

**Acesse:** https://brocchirodrigo.github.io/skills-openai/

Cada skill aparece com um resumo em português, a área de uso, o link para a pasta no GitHub, o comando de instalação no Codex e o que ela instala ou executa (conectores, pacotes e scripts).

> Projeto pessoal e independente, sem vínculo com a OpenAI. As skills, as descrições originais e os direitos sobre elas pertencem aos respectivos repositórios de origem.

## O que tem no catálogo

O levantamento de 21/12/2026 reuniu 823 arquivos em **775 skills** com 733 nomes distintos em 28 repositórios. Consulte [o relatório](data/report.json) para os números da última atualização.

## Como usar a página

1. **Busque** por nome, descrição, área, plugin ou conector.
2. **Filtre** por finalidade, área, repositório, autoria, conectores e se a skill roda comandos no terminal.
3. **Copie para o chat.** O botão copia uma solicitação para o Codex desktop ou ChatGPT. Em “Como usar e instalar”, os comandos de terminal ficam separados das instruções de chat. A disponibilidade varia conforme conta e produto.
4. **Monte uma seleção:** marque várias skills com "Acrescentar seleção". A seleção fica salva no navegador e o botão "Copiar pedido para o Codex" gera um texto que pede ao Codex para baixar cada skill em `~/.agents/skills/<nome>/`, sem instalar conectores nem pacotes sem perguntar antes.
5. **Confira antes de instalar:** cada skill tem os blocos "O que instala e executa", "Como usar e instalar" e "Descrição original (inglês)".

A página é um único arquivo HTML estático. Não chama nenhuma API, não usa rastreamento e só carrega a fonte do Google Fonts.

## Quem entra no catálogo

1. A coleta inclui os dois manifestos de openai/plugins, as pastas de plugins referenciadas em repositórios externos, os marketplaces adicionais e os pacotes diretos de [config/sources.json](config/sources.json). A coleção openai/skills é legada. Os projetos da organização OpenAI em `projects` incluem exemplos e rotinas de manutenção com SKILL.md, identificados por finalidade. Fixtures e plugins exclusivos de outras plataformas ficam de fora. Uma skill pode ter mais de uma finalidade conforme a origem. A presença no GitHub não garante instalação pelo diretório do ChatGPT. O catálogo não representa toda a oferta privada ou personalizada do ChatGPT.
2. Autoria segue, em ordem, o nome em SKILL.md, no marketplace e no manifesto do plugin. Endereço de e-mail, desenvolvedor, nome da pasta e proprietário do repositório não determinam o autor.
3. As categorias são OpenAI, OpenAI + parceiro (declaração conjunta explícita), Parceiros (autores externos, equipes e comunidade) e Sem autor declarado. Uma origem sem autor pode aproveitar a declaração de outra cópia idêntica. Declarações conflitantes ficam sem classificação. O autor informado pela fonte aparece no catálogo.
   Quando falta o autor, o histórico de publicação pode comprovar a origem de uma contribuição parceira. Registre a pasta e o commit em `partner_evidence`. Mostre a organização publicadora separadamente quando a autoria continuar sem declaração.

   Use avisos explícitos de descontinuação e desatualização por origem. Não use idade, nome semelhante ou a simples ausência de atualização como prova. Mantenha o link para a evidência e dê preferência a fontes sem aviso quando houver várias cópias.

4. Nome e descrição idênticos geram uma entrada com todas as origens. O relatório registra revisões, arquivos, plugins sem skills, quantidades por origem e totais deduplicados. Uma entrada pode pertencer a mais de um repositório.
5. Antes de publicar uma nova fonte, confira o manifesto, a pasta de distribuição, o autor e as instruções de instalação. No GitHub, pesquise por arquivos marketplace.json em .agents/plugins e por SKILL.md na organização openai. A descoberta de repositórios ainda não cadastrados exige revisão manual.

## Como atualizar

Requisitos: Python 3.9 ou mais novo e git. Não há dependências externas.

```bash
python3 scripts/catalog.py update   # clona os repositórios em .cache/ e atualiza data/skills.json e data/report.json
python3 scripts/catalog.py check    # lista skills novas, descrições alteradas e resumos ou áreas faltando
python3 -B scripts/test_catalog.py  # compara a coleta com as árvores Git em cache
python3 scripts/catalog.py build    # gera o index.html a partir de src/template.html e data/skills.json
```

Entre o `check` e o `build`, as pendências são resolvidas à mão em `data/skills.json`: escrever o resumo em português (`pt`), conferir a área (`a`) e apagar os campos `status` e `en_anterior` das entradas revisadas. O `build` falha enquanto houver skill sem resumo ou sem área.

O `update` aceita `--no-fetch` para reaproveitar o que já está em `.cache/` sem baixar de novo.

Depois do commit na branch `main`, o GitHub Pages republica a página em um ou dois minutos.

O passo a passo completo, as regras de escrita dos resumos e a lista de áreas estão no [`AGENTS.md`](AGENTS.md).

## Estrutura do repositório

```
.
├── index.html            página publicada (gerada pelo build, não editar à mão)
├── src/template.html     HTML, CSS e JavaScript da página
├── data/
│   ├── skills.json       base do catálogo, uma entrada por skill
│   └── report.json       relatório da última atualização
├── config/
│   ├── sources.json      marketplaces lidos, pastas de terceiros e ruídos conhecidos
│   └── areas.json        área padrão por plugin e por skill
├── scripts/catalog.py    script de atualização (update, check, build)
├── .github/              modelos de issue e de pull request
├── CONTRIBUTING.md       guia de contribuição
├── AGENTS.md             instruções de manutenção
└── LICENSE               licença MIT
```

A pasta `.cache/`, criada pelo `update`, guarda os clones dos repositórios de origem e não vai para o git.

### Campos de `data/skills.json`

| Campo | Conteúdo | Origem |
| --- | --- | --- |
| `n` | nome da skill | script |
| `pt` | resumo em português | à mão |
| `en` | descrição original em inglês | script |
| `a` | área | à mão ou `config/areas.json` |
| `loc` | lugares onde a skill está (repositório, plugin, marketplace, autor, coautoria) | script |
| `con` | conectores (servidores MCP) que o plugin adiciona | script |
| `pkg` | pacotes citados nas instruções | script |
| `cmd` | scripts que acompanham a skill | script |
| `sh` | se as instruções trazem comandos de terminal | script |
| `dep` | dependências de fora da pasta da skill | script |

## Limitações

1. Conectores são lidos por plugin: todas as skills de um plugin mostram a mesma lista, mesmo que cada uma use só parte dela.
2. A detecção de pacotes e comandos é heurística e pode ter falsos positivos.
3. Instalar só a pasta de uma skill pode não bastar quando ela depende de arquivos do plugin. O pedido gerado pela página orienta o Codex a instalar o plugin inteiro nesses casos.
4. O script parte dos marketplaces listados em `config/sources.json`. Um marketplace oficial novo precisa ser acrescentado lá para entrar no catálogo.

## Como contribuir

Contribuições são bem-vindas. Encontrou uma skill faltando, um resumo errado ou um problema na página? [Abra uma issue](https://github.com/brocchirodrigo/skills-openai/issues/new/choose) escolhendo um dos modelos:

1. Erro na página
2. Skill faltando ou incluída por engano
3. Correção de resumo ou área
4. Sugestão de melhoria

Para mandar um pull request, leia antes o [guia de contribuição](CONTRIBUTING.md). Ele explica como preparar o ambiente, as regras dos resumos e o checklist de cada tipo de mudança.

Problemas no conteúdo de uma skill (instruções ou scripts com erro) devem ser relatados no repositório de origem dela.

## Licença

O código e os resumos em português deste repositório estão sob a [licença MIT](LICENSE).

As skills, as descrições originais em inglês e os demais arquivos dos repositórios de origem seguem as licenças desses repositórios.

## Autor

Feito por [Rodrigo Brocchi](https://rodrigobrocchi.com.br).
