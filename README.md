# ⛪ Pastoral dos Coroinhas

Sistema em Streamlit para a Pastoral dos Coroinhas: montar a escala da missa, gerar a arte para WhatsApp, fazer a chamada, acompanhar o ranking, manter o cadastro dos coroinhas e controlar a sacristia e o caixa da pastoral — tudo em um só lugar, funcionando no computador e no celular.

## O que o app faz

| Aba | Função |
|---|---|
| 📅 **Montar Escala & WhatsApp** | Duas sub-abas: **Missa Única** — detecta o **Tempo Litúrgico** da data (selo colorido) e já sugere o fundo da cor litúrgica; escolhe entre **Missa Comum (9 funções)** e **Missa Solene / Festa do Padroeiro (15 funções)**; oculta automaticamente coroinhas indisponíveis na data (com opção de mostrar mesmo assim), alerta quando um **Iniciante** fica sozinho em função complexa e oferece o botão **🪄 Sugerir Escala Automaticamente**; **Responsáveis da Equipe** é um `multiselect` com os coordenadores cadastrados (aceita digitar outros nomes) e, por padrão, **coordenadores não entram no sorteio automático nem nas listas das funções** (use a caixinha **Incluir coordenadores nas funções** para permiti-los); quem tem cargo **🕯️ Cerimoniário(a)** participa normalmente do sorteio e tem **prioridade máxima** nas funções de liderança (**Cerimoniário**, **Missal**, **Turíbulo** e **Portador da comunhão**), atuando como **mentor(a)** nas Missas Solenes; escolhe data, capela, responsáveis e os coroinhas de cada função (mostrando quantas vezes cada um já serviu), personaliza o card (fundo, película, cor do texto, fonte), gera a pré-visualização, salva a escala e baixa a imagem PNG + texto pronto para o WhatsApp; permite **horário e observações** da missa (exibidos no card, no PDF e nas mensagens), **carregar uma escala salva para editar** sem duplicar (pergunta se deseja **Atualizar** a existente da mesma data/capela), baixar a escala em **📆 Calendário (.ics)**, **copiar a mensagem** e gerar **cards individuais para os pais**; logo abaixo mostra a lista **📲 Avisar Pais Individualmente** com link direto para cada responsável, com opção de incluir o **link do Portal Público / Álbum** daquele coroinha. **🗓️ Escala do Mês Inteiro** — escolhe mês/ano, dias da semana das missas e capela, gera todas as missas do mês com as 9 funções respeitando restrições/experiência e rodízio (considerando também a **função específica** e os **últimos 30/60 dias**), permite informar **horário padrão e exceções do mês** (Missa Solene com 15 funções, data sem missa, horário diferente e celebração extra), editar a tabela, salvar todas as escalas de uma vez no banco, baixar a tabela mensal em **PDF** (A4 paisagem) e em **📆 Calendário (.ics)**, copiar a mensagem do mês e gerar o **📲 Aviso Mensal consolidado por coroinha** (com todas as datas/funções e opção de cards individuais PNG e link do Portal Público/Álbum) — também com a opção **Incluir coordenadores nas funções**. |
| ✅ **Chamada / Presença** | Duas sub-abas: **Chamada das Missas** — filtros por **capela**, **período** e **somente chamadas pendentes**; seletor de escala com resumo (presentes, faltas, substituições e status); selos **⏳ Chamada pendente** / **✅ Chamada realizada**; botões **✅ Marcar todos como Presentes**, **🧹 Limpar marcações** (reabre a chamada) e **marcar/reabrir chamada**; marcação automática de Presente, Faltou ou **Substituição** com escolha de substituto disponível (bloqueia quem já está escalado na mesma missa), texto **"Fulano substituiu Beltrano"**, botão **↩️ Desfazer substituição** e atualização da escala; **folha de chamada em PDF** (em branco quando a chamada está pendente) e **CSV**; repete a lista **📲 Avisar Pais Individualmente** para a escala salva selecionada. **📋 Chamada de Reuniões / Ensaios** — formulário com data, tema, observações, **busca por nome**, ativos primeiro e inativos em seção separada, **✅ Marcar todos presentes / ⬜ Desmarcar todos** e **✏️ Editar reunião** (data, tema, observações e presenças já salvas); histórico com **filtro por período**, **busca**, resumo de presentes/ausentes/percentual, **exportação em CSV/PDF**, **convite/lembrete pelo WhatsApp** (grupo e individual aos pais com telefone), exclusão com confirmação e **painel de frequência por pessoa** com quanto falta para a medalha 📚 Coroinha Aplicado. |
| 🏆 **Ranking & Performance** | **Filtro de período** (*Todo o período*, *Este mês*, *Este ano* ou *Personalizado* com datas), pódio com **taxa de assiduidade e medalha principal**, **líderes por categoria** (missas, substituições, reuniões/ensaios, Quiz e assiduidade), seção **"Quase lá"** e **progresso da próxima medalha** na tabela (ex.: *"Faltam 3 missas para 🏆 25 Missas Servidas"*), gráfico com alternância **Top 10/Todos**, barras do pódio em **ouro/prata/bronze** e **linha da média**, **busca por nome**, **filtros por cargo** (coroinhas/cerimoniários), **ordenação por coluna**, tabela com presenças, substituições, faltas, taxa de assiduidade e **medalhas/conquistas** (🏅 10 Missas Servidas, 🏆 25 Missas Servidas, 🔥 Anjo da Guarda, ⭐ 100% Assíduo e 📚 Coroinha Aplicado) — exibindo **coroinhas e cerimoniários** (coordenadores ficam fora da competição de assiduidade); seção **📈 Evolução mensal** (linha mês a mês, sequência de meses seguidos e comparação com o mês anterior); **exportação em CSV e PDF**, **🖼️ Gerar pôster do pódio** (imagem 1080×1350) e mensagem para WhatsApp; seção **📜 Gerar Certificado** com **seletor de 4 modelos**, **pré-visualização visual da folha A4**, seletor que inclui **coroinhas, cerimoniários e coordenadores** (com texto adaptado ao cargo: coordenação ou *"serviu com dedicação como Cerimoniário(a)..."*), campos de **Nome do Pároco**, **Nome do(a) Coordenador(a)** e **Data do Certificado**, upload da **logo/brasão da paróquia** com opção de exibir no certificado, download individual em **PDF** e botão **📦 Baixar Todos os Certificados (ZIP)** para todos os cadastros ativos, seção **🌟 Gerar Pôster: Destaques do Mês** (pôster 1080×1080 com 1 a 6 coroinhas/cerimoniários em grade dinâmica, 3 fundos elegantes, botão **🪄 Sugerir Top 5 do Mês**, pré-visualização, download em PNG e mensagem pronta para o grupo dos pais), além da seção **💾 Backup de Dados** com o botão **📥 Baixar Backup Completo (.xlsx)**. |
| 👦👧 **Cadastro de Coroinhas** | Cadastro com **foto real ou avatar personalizado** (`📷 Enviar Foto Real` ou `🎨 Criar Avatar Personalizado`) em dois estilos: **🎨 Ilustração Rápida (Instantâneo)** (vetorial, offline, com pré-visualização em tempo real) ou **✨ Estilo 3D Animação (Disney/Pixar)** (gerado sob demanda pelo botão **🪄 Gerar Avatar 3D** via Pollinations.ai); **🎖️ Função na Pastoral / Cargo** (`Coroinha`, `Cerimoniário(a)`, `Coordenador(a)`, `Coordenador(a) Geral`), dados dos pais, WhatsApp (validado e padronizado automaticamente para `(DD) XXXXX-XXXX`; nomes duplicados são bloqueados no cadastro e na edição), **👕 tamanho da túnica** no cadastro/edição (também exibido nos cards e na lista), **nível de experiência** (Iniciante / Intermediário / Experiente), **📅 data de ingresso / investidura na pastoral** (opcional, exibe o tempo de pastoral e selos automáticos), **disponibilidade de dias** (Todos os dias / Apenas Domingos / Apenas Sábados) e **em viagem / indisponível até** (data opcional com opção de limpar); **📥 Importação em massa por planilha** Excel/CSV no topo da aba (modelo `.xlsx` com as colunas exatas, prévia dos dados, opção **🔄 Atualizar cadastros existentes pelo nome** preenchendo apenas os campos informados na planilha, download do **relatório CSV das linhas ignoradas** com o motivo e avatar padrão de iniciais para novos); aviso de **cadastro incompleto** (sem telefone dos pais, foto, data de nascimento, data de ingresso, nome do pai ou nome da mãe) com contagem por pendência; galeria em **Cards** ou **Lista compacta** (seletor no topo da lista) com busca rápida por nome do coroinha ou responsável (sem diferenciar acentos), contador separado (`X coroinha(s) • Y cerimoniário(s) • Z coordenador(es)`), **filtro rápido** (`Todos`, `🆕 Novatos (< 6 meses)`, `🎖️ Veteranos (3+ anos)`, `🕯️ Cerimoniários`, `👔 Coordenadores`, `⚠️ Com pendências`, `🎂 Aniversariantes do mês`), filtros por **status** (ativos/inativos), **nível de experiência** e **disponibilidade**, **ordenação** por nome, próximo aniversário, mais recentes ou maior tempo de pastoral, tempo de serviço ao lado da idade (`⛪ 5 anos e 2 meses na pastoral`), selos automáticos de tempo (`🆕 Novato`, `🎖️ Veterano (3+ anos)`, `👑 Veterano Ouro (5+ anos)`), selos destacados de cargo (`🕯️ Cerimoniário(a)` em bordô/dourado, `👔 Coordenador(a)` ou `👑 Coordenador(a) Geral`), etiquetas visuais (ex.: `⭐ Experiente`, `✈️ Indisponível até DD/MM`, `👕 Túnica: M`, `⚠️ Incompleto`), **medalhas conquistadas**, **📥 exportação da lista filtrada em CSV e PDF**, botão **📋 Ver ficha** (frequência em missas e reuniões/ensaios, última e próxima participação, medalhas, posição no ranking, pontos do Quiz, tempo de pastoral, próximo aniversário e contatos), botões **💬 WhatsApp**, **✏️ Editar** (com **🗑️ Excluir cadastro** mediante confirmação — bloqueado quando há histórico em escalas, chamadas ou reuniões, orientando usar Inativar) e **🚫 Inativar / ✅ Ativar**. |
| 📖 **Formação & Quiz** | Três sub-abas internas: **📒 Álbum de 20 Figurinhas & Passaporte** — escolhe o coroinha/cerimoniário (coordenadores ficam fora), mostra a barra **`X de 20 figurinhas conquistadas`** e a grade **5×4** com as **20 figurinhas** da coleção (*Menino Jesus, Anjo da Guarda, Nossa Senhora Aparecida, São Tarcísio, São Sebastião, Santa Teresinha, São José, Nossa Senhora de Fátima, São Bento, São Francisco de Assis, Santa Luzia, Santo Antônio, Nossa Senhora das Graças, São Domingos Sávio, São Carlo Acutis, Santa Clara de Assis, São Miguel Arcanjo, Nossa Senhora Auxiliadora, Sagrado Coração de Jesus* e *Jesus Cristo Rei*), com as **20 artes sacras oficiais** (`album_imagens/`, uma para cada santo) montadas em cartas devocionais com moldura dourada (Pillow); as bloqueadas ficam em sépia com selo *"Faltam 2 missas"*, etc.; progresso automático por **missas servidas, substituições, reuniões/ensaios e pontos no quiz** (a nº 20 libera ao completar as 19 anteriores); botões **Baixar Imagem PNG 1080×1350**, **Enviar no WhatsApp dos Pais** e **Imprimir Passaporte PDF A4** (4 cartões por folha, 20 quadrinhos numerados), **mensagem pronta**, botão para imprimir o passaporte de **todos os coroinhas ativos** e link do **Portal Público do Coroinha**. **❓ Quiz dos Coroinhas** — jogo com **82 perguntas** litúrgicas em **três níveis** (*🌱 Primeiros Passos, 📖 Formação Litúrgica e 🔥 Desafio dos Veteranos / Cerimoniários*) que sorteia **5 por rodada**; o coroinha escolhe o seu nome e o nível no topo, responde às 5 perguntas, vê a nota com explicações, a revisão com **📖 Estudar no Guia** e **🔁 Refazer só as erradas**; cada acerto vale **+1 ponto até o limite de 10 pontos por dia**, com a opção **🧪 Praticar sem valer pontos**, histórico/evolução, taxa por nível e perguntas que mais geram erros, somando no placar `pontos_quiz` (bônus exibido na tabela do ranking, sem alterar a contagem oficial de missas servidas). **📖 Guia de Formação Litúrgica** — **6 categorias** com cartões ilustrados, busca sem acentos, filtro por categoria, progresso dos 45 itens com **✅ Já estudei / 🔁 Quero revisar**, mini-quiz por categoria e PDFs (**Guia Resumido** e **Modo Estudo — 82 perguntas e respostas**): **1. Utensílios para a Eucaristia** (*Cálice, Patena, Âmbula, Cibório, Teca, Hóstia, Galhetas, Corporal/Sanguíneo/Pala, Ostensório/Custódia*); **2. Objetos de Incensação, Purificação e Ritos** (*Turíbulo, Naveta, Lavabo/Manustérgio, Caldeirinha e Asperges, Sineta/Carrilhão, Crucifixo/Cruz Processional, Velas e Castiçais, Vasos dos Santos Óleos*); **3. Vestes Litúrgicas e Paramentos** (*Alva/Túnica, Batina e Sobrepeliz, Amito, Cíngulo, Estola, Casula, Dalmática*); **4. Mobiliário, Livros e Espaços da Igreja** (*Altar e Pedra D'Ara, Credência, Ambão, Lecionário, Evangeliário, Missal Romano, Sacrário, Faldistório, Presbitério e Sacristia*); **5. Partes da Santa Missa e Gestos do Coroinha** (*Ritos Iniciais, Palavra, Ofertório, Consagração, Comunhão e Ritos Finais*); **6. Cores Litúrgicas** (*Verde, Roxo, Branco/Dourado, Vermelho, Rosa e Preto*). O **Portal Público do Coroinha** (`?portal=album&token=<token-opaco>`, sem senha) usa essas mesmas três sub-abas dentro de Formação & Quiz, com link seguro por token que pode ser renovado pela coordenação (o anterior é invalidado), exibindo apenas o álbum público daquele coroinha; a coordenação também tem o **📊 Painel de progresso do Álbum** com exportação em CSV/PDF. |
| ⛪ **Sacristia & Caixa** | Controle interno dos coordenadores em duas sub-abas. **👕 Controle de Vestes (Túnicas e Sobrepelizes)** — três sub-abas: **Tamanhos por Coroinha** (resumo de uso de túnica e sobrepeliz por tamanho e seletores separados salvos automaticamente em `tamanho_tunica` e `tamanho_sobrepeliz`), **Estoque por Tamanho** (quantidade total, em uso, em lavagem, disponível e **faltando** por tipo/tamanho, com alertas de estoque insuficiente) e **Retiradas & Devoluções** (histórico por coroinha com tipo, tamanho, estado de conservação e observações). **💰 Livro-Caixa da Pastoral** — cartões de **Entradas**, **Saídas** e **Saldo** (geral e do filtro), filtros por período, tipo, categoria e busca, lançamento/edição/exclusão com confirmação e **histórico de alterações** de cada movimento, campos de **categoria**, **forma de pagamento**, **comprovante** (link ou anexo PNG/JPG/WEBP/PDF até 8 MB salvo em `comprovantes_caixa/`) e vínculo a **campanha/meta**; sub-aba **🎯 Campanhas & Metas** com progresso do arrecadado; e sub-aba **🧾 Relatórios** com **PDF mensal** (saldo anterior, entradas, saídas, saldo final, movimentações, campanhas e assinaturas), **CSV** e totais por categoria. A **Escala & WhatsApp** e a **Chamada** mostram os tamanhos de vestes necessários da celebração e geram o **checklist imprimível de vestes em PDF**. |

> Para alterar o telefone ou qualquer outro dado de um coroinha já cadastrado, abra a aba **👦👧 Cadastro de Coroinhas**, localize o card e clique em **✏️ Editar**; faça a alteração e clique em **💾 Salvar alterações** (ou **Cancelar** para descartar).

> 🔒 Ao abrir o app, é pedida uma senha em uma tela de login com visual litúrgico (definida em `APP_PASSWORD` nos Secrets; se não existir, usa a senha padrão `coroinhas2026`). No computador e no celular, o formulário fica centralizado na tela, sem imagens laterais. No topo da página há o seletor **🎨 Tema** (10 paletas litúrgicas, começando em **Bordô Litúrgico & Dourado**) e o botão **🚪 Sair / Bloquear**.

> 📥 O backup completo fica na aba **🏆 Ranking & Performance** → seção **💾 Backup de Dados** → **📥 Baixar Backup Completo (.xlsx)**: gera um arquivo Excel com 4 abas (`Coroinhas`, `Escalas`, `Participacoes` e `Caixa`).

> 🎂 No topo da tela aparece o banner **Aniversariantes do mês**, com destaque 🎉 para quem faz aniversário na semana atual. O painel traz o seletor **🎨 Escolha o Modelo do Cartão** com **10 modelos visuais temáticos** (Bordô Festivo & Balões, Azul Mariano & Luzes Douradas, Rosa Pastel & Flores Delicadas, Dourado Real & Marfim, Verde Esperança & Alegria, Céu Azul & Nuvens Acolhedoras, Roxo Litúrgico & Estrelas, Moderno Branco & Confetes Coloridos, Noite Estrelada & Ouro e Terra & Ouro / São Sebastião), o seletor **🙏 Mensagem de Bênção (opcional)** com **8 frases prontas** (Padroeiros / São Tarcísio e São Sebastião, Proteção de Nossa Senhora, Alegria de Servir ao Altar, Gratidão pela Dedicação, Bênção Bíblica de Números 6,24, Luz e Perseverança, Curta e Festiva para Status e Bênção do Anjo da Guarda) ou **✍️ Escrever mensagem personalizada**, e a **pré-visualização ao lado dos seletores**. A arte 1080×1080 mantém a foto/avatar circular de **360×360 px** centralizada no rosto (`centering=(0.5, 0.35)`), com nome, data e a bênção escolhida; junto ficam os botões **📥 Baixar Cartão PNG** e **💬 Enviar Parabéns no WhatsApp** (abre a conversa dos pais com a mensagem pronta de aniversário).

> 🏅 As **medalhas** são calculadas automaticamente a partir do ranking e aparecem no pódio, na tabela do **Ranking & Performance** e nos cards do **Cadastro de Coroinhas** (os coordenadores não participam do pódio nem da competição de assiduidade; os cerimoniários participam normalmente junto com os coroinhas). Na aba de ranking, a seção **📜 Gerar Certificado** permite escolher o **modelo**, visualizar a **prévia da folha A4** ao lado do seletor, personalizar **Pároco**, **Coordenador(a)**, **data** e a **logo/brasão da paróquia**, baixar o **Certificado de Participação e Dedicação em PDF** individual ou o **ZIP com todos os cadastros ativos** (A4 paisagem, com borda litúrgica, foto/avatar, nome da capela, nome completo, total de missas servidas, medalhas, tempo de pastoral e assinaturas do Pároco, do Coordenador Geral da Pastoral e do(a) Coordenador(a) da Pastoral). O seletor inclui **coroinhas, cerimoniários e coordenadores**; para coordenadores, o texto é adaptado ao **serviço de coordenação** (ex.: *serviços de coordenação*), e para cerimoniários menciona *"serviu com dedicação como Cerimoniário(a)..."*.

> 🌟 Na aba **🏆 Ranking & Certificados**, a seção **🌟 Gerar Pôster: Destaques do Mês** monta um pôster **1080×1080** com **1 a 6 coroinhas/cerimoniários** em grade dinâmica (3+2 ou 3+3, 2+2 etc.), fotos/avatares circulares com **borda dupla dourada** e enquadramento focado no rosto, **primeiro nome, segundo nome e último sobrenome**, faixa dourada com a **categoria/motivo** (*Assiduidade*, *Anjo da Guarda*, *Formação & Quiz*, *Zelo Litúrgico* ou título personalizado) e o rodapé *"Parabéns pelo exemplo, alegria e fidelidade no serviço ao altar!"*. Há 3 fundos elegantes (**Bordô & Ouro**, **Azul Mariano & Ouro** e **Dourado & Marfim**), o botão **🪄 Sugerir Top 5 do Mês** (combina **métricas do mês/ano selecionados**: missas servidas, substituições, presença em reuniões e pontos no quiz), `multiselect` para adicionar/remover pessoas, **pré-visualização**, download **📥 Baixar Pôster PNG (WhatsApp / Mural)** e **mensagem pronta** para copiar e colar no grupo dos pais.

> 📊 **Novidades do Ranking & Performance:** escolha o **período** (*Todo o período*, *Este mês*, *Este ano* ou *Personalizado*), busque por nome, ordene por qualquer coluna e filtre por **Coroinhas** ou **Cerimoniários**; veja os **líderes por categoria**, quem está **"Quase lá"** para a próxima medalha e a **evolução mensal** (linha dos meses, meses seguidos servindo e comparação com o mês anterior); alterne o gráfico entre **Top 10 e Todos** (pódio em ouro/prata/bronze e linha da média); exporte a tabela em **CSV/PDF**, gere o **pôster do pódio (1080×1350)** e copie a **mensagem pronta** para o grupo dos pais.

> 📒 Na aba **📖 Formação & Quiz**, na sub-aba **📒 Álbum de 20 Figurinhas & Passaporte**, cada figurinha é conquistada automaticamente conforme o ranking de performance: missas servidas liberam as figurinhas de Jesus, Nossa Senhora e Santos (1 a 20 missas); 1 substituição dá o *Anjo da Guarda* e 3 substituições dão *São Miguel Arcanjo*; 1 e 2 reuniões/ensaios liberam *São José* e *São Domingos Sávio*; 5 e 10 pontos no quiz liberam *Santa Luzia* e *São Carlo Acutis*; e **Jesus Cristo Rei** (nº 20) coroa o álbum quando as 19 anteriores estão conquistadas. As estampas usam as 20 artes sacras oficiais da pasta `album_imagens/`, são montadas pelo servidor (Pillow) e cacheadas, funcionam offline e saem tanto na tela quanto na imagem 1080×1350 para WhatsApp e no passaporte PDF A4.

> 🎨 No **Cadastro de Coroinhas** (no cadastro novo e no **✏️ Editar**) é possível escolher entre **📷 Enviar Foto Real** — com recorte interativo e zoom no rosto (`streamlit-cropper`) e pré-visualização final 400×400 em PNG — ou **🎨 Criar Avatar Personalizado**, e ainda entre **🎨 Ilustração Rápida (Instantâneo)** (avatar vetorial 512×512, com pré-visualização em tempo real e sem internet) ou **✨ Estilo 3D Animação (Disney/Pixar)** (retrato 3D gerado sob demanda pelo botão **🪄 Gerar Avatar 3D** usando a API gratuita do Pollinations.ai). A imagem gerada é salva no bucket `fotos` do Supabase (ou em `fotos_coroinhas/` no modo local) e aparece automaticamente no pódio, no cartão de aniversariantes e no certificado PDF.

## Como os dados são salvos

O sistema escolhe o armazenamento **automaticamente**:

- **Com Supabase configurado** (`SUPABASE_URL` e `SUPABASE_KEY` nos Secrets do Streamlit): tudo fica salvo na nuvem — cadastro, escalas, chamadas, ranking, tamanhos de veste, livro-caixa (com histórico e campanhas), estoque/movimentações de vestes, formação e reuniões/ensaios nas tabelas `coroinhas`, `escalas`, `participacoes`, `caixa_pastoral`, `caixa_historico`, `campanhas`, `estoque_vestes`, `movimentacoes_vestes`, `reunioes`, `presencas_reunioes`, `quiz_tentativas`, `guia_progresso` e `portal_links`; fotos dos coroinhas e fundos enviados no bucket público `fotos` do Storage (a URL pública fica em `foto_path`). É o modo recomendado para usar pelo celular, pois os dados não se perdem quando o app reinicia.
- **Sem Supabase**: usa um banco SQLite local (`pastoral.db`) e a pasta `fotos_coroinhas/` do próprio computador. Perfeito para testar ou usar só offline.

No rodapé do app aparece qual modo está ativo: `💾 Armazenamento: Supabase (nuvem)` ou `💾 Armazenamento: SQLite local`.

## Arquivos do projeto

| Arquivo | Para que serve |
|---|---|
| `app.py` | Aplicativo Streamlit (login por senha + as 6 abas originais; o Álbum de Figurinhas fica nas 3 sub-abas de Formação & Quiz, e o Portal Público do Coroinha é acessado via `?portal=album&token=<token-opaco>`). |
| `album_figurinhas.py` | Coleção oficial das **20 figurinhas** do Álbum de Figurinhas & Passaporte das Missas: título, descrição, critério, cores temáticas, caminho da arte sacra oficial, avaliação por métricas do ranking, resumo (`X de 20`), próxima figurinha e mensagem pronta para os pais. |
| `album_imagens/` | As **20 artes sacras oficiais** das figurinhas (`.jpg` 800×800, uma por número/santo, ex.: `01_menino_jesus.jpg` … `20_jesus_cristo_rei.jpg`), usadas nas cartas, na imagem do álbum 1080×1350 e no passaporte PDF. |
| `passaporte.py` | Geração do **Passaporte das Missões** em PDF A4 retrato (4 cartões por folha), cada cartão com o nome do coroinha e **20 quadrinhos numerados** (5×4) com o nome abreviado de cada santo para colar os adesivos na sacristia. |
| `login_imagens/` | Foto da capela usada no emblema circular da tela de login e do cabeçalho. |
| `database.py` | Acesso aos dados (SQLite local ou Supabase). |
| `supabase_backend.py` | Comunicação com o Supabase (nuvem). |
| `backup.py` | Geração do backup completo em Excel (.xlsx) com as abas `Coroinhas`, `Escalas`, `Participacoes` e `Caixa` (livro-caixa). |
| `cadastro_utils.py` | Funções puras da aba **Cadastro de Coroinhas**: detecção e resumo de pendências do cadastro, busca/filtros combinados (tempo de pastoral, cargo, pendências, aniversariantes do mês, status, nível, disponibilidade), ordenação (nome, próximo aniversário, mais recentes e tempo de pastoral) e resumo da ficha do coroinha (missas, reuniões, última/participação, medalhas, Quiz e aniversário). |
| `relatorio_cadastro.py` | Exportação da lista filtrada de coroinhas em **CSV** (separador `;`, UTF-8 com BOM e neutralização de fórmulas) e **PDF A4 paisagem** (ReportLab) com nome, cargo, nível, datas, responsáveis, telefone, túnica, status e pendências. |
| `importacao_coroinhas.py` | Importação em massa de coroinhas por planilha `.xlsx`/`.csv`: gera o modelo com as colunas exatas, lê e normaliza os dados, valida telefone, ignora nomes vazios/já cadastrados/duplicados (ou atualiza os existentes quando habilitado) e gera o CSV das linhas ignoradas com o motivo. |
| `liturgia.py` | Cálculo da Páscoa (Meeus/Jones/Butcher), do Tempo Litúrgico e da cor litúrgica da data da missa. |
| `escala_inteligente.py` | Regras de disponibilidade (viagem/restrição de dia), alertas de experiência e sugestão automática de escala. |
| `escala_utils.py` | Funções puras da aba **Escala & WhatsApp**: normalização de horário, exceções do mês (Missa Solene, sem missa, horário diferente, celebração extra), histórico recente (30/60 dias) e por função, alertas de conflito (duas missas no mesmo dia ou fins de semana consecutivos), agrupamento das ocorrências por coroinha e geração de arquivos **.ics** (Google/Apple Calendar) da missa e do mês. |
| `escala_mensal.py` | Geração da **Escala do Mês Inteiro** (datas por dia da semana, exceções do mês, horário padrão e por linha, rodízio justo por função e período recente, restrições, validação da tabela editada) e tabela mensal em PDF A4 paisagem (ReportLab) com horário e observações. |
| `formacao.py` | Conteúdo do **Guia de Formação Litúrgica** em 6 categorias: utensílios para a Eucaristia, objetos de incensação/purificação/ritos, vestes e paramentos, mobiliário/livros/espaços, partes da Santa Missa e gestos do coroinha, e cores litúrgicas (com ícones e explicações). |
| `quiz_data.py` | Banco das **82 perguntas** do **Quiz dos Coroinhas** em três níveis (🌱 Primeiros Passos, 📖 Formação Litúrgica e 🔥 Desafio dos Veteranos / Cerimoniários), incluindo perguntas específicas sobre Teca, Cibório, Lavabo, Lecionário, Evangeliário, Missal Romano, Pedra D'Ara, Amito, Vasos dos Santos Óleos e Faldistório. |
| `quiz.py` | Lógica do **Quiz dos Coroinhas**: reexporta as 82 perguntas de `quiz_data.py`, sorteia 5 por rodada (por nível ou de todos os níveis) com alternativas embaralhadas, monta rodadas específicas (`montar_perguntas_por_ids`, para refazer só as erradas) e corrige as respostas. |
| `formacao_utils.py` | Funções puras da aba **Formação & Quiz**: mapeamento das 82 perguntas do Quiz para os itens do Guia, busca sem acentos, filtro por categoria, mini-quiz por categoria (1–3 perguntas), progresso dos 45 itens (`estudei`/`revisar`), limite diário de pontos (`LIMITE_PONTOS_DIA = 10`), cálculo da pontuação da rodada (com prática sem pontos) e estatísticas do histórico (evolução, melhor resultado, taxa por nível e perguntas mais erradas). |
| `relatorio_formacao.py` | Geração dos materiais de estudo em **PDF A4** (ReportLab): Guia de Formação resumido (6 categorias, 45 itens) e **Modo Estudo** com as 82 perguntas, respostas corretas e explicações. |
| `relatorio_album.py` | Painel de progresso do Álbum para a coordenação: reúne todos os coroinhas ativos, figurinhas conquistadas, próxima figurinha de cada um, total coletivo da pastoral e exportação em **CSV** (com neutralização de fórmulas) e **PDF A4 paisagem**. |
| `whatsapp_utils.py` | Mensagens prontas e links `wa.me` (limpeza do telefone, aviso individual aos pais com horário/observações e link do Álbum, **aviso mensal consolidado por coroinha**, mensagem de aniversário e convites/lembretes de reuniões e ensaios para o grupo ou para cada responsável). |
| `birthday_card.py` | Lista de aniversariantes do mês e geração do cartão festivo de aniversário 1080×1080 (Pillow), com 10 modelos visuais temáticos, foto circular de 360×360 e mensagens de bênção prontas ou livres. |
| `avatar_generator.py` | Criador de Avatar de Coroinha: avatar vetorial 512×512 em Pillow (offline) e avatar 3D estilo Disney/Pixar via Pollinations.ai (`gerar_avatar_3d_ia`, com `requests`), com estilo/gênero, tom de pele, cabelo, óculos, vestimenta litúrgica, expressão e cruz. |
| `conquistas.py` | Definição e cálculo das medalhas/conquistas (gamificação) usado pelo SQLite, pelo Supabase e pela interface, incluindo `progresso_medalhas` e `proxima_medalha` (quanto falta para a próxima conquista). |
| `ranking_utils.py` | Funções puras da aba Ranking: resolução do período (mês/ano/personalizado), busca sem acento, filtros por cargo, ordenação, líderes por categoria, "Quase lá", série de evolução mensal e estatísticas do gráfico (Top 10/Todos e média). |
| `relatorio_ranking.py` | Exportação do ranking em **CSV**, relatório **PDF A4 paisagem** (ReportLab) e **mensagem pronta** para o grupo dos pais no WhatsApp. |
| `chamada_utils.py` | Funções puras da aba **Chamada / Presença**: resumo da chamada e da escala, filtros de capela/período/pendentes, substitutos disponíveis, texto "Fulano substituiu Beltrano", resumo de reunião (presentes, ausentes e percentual), filtro de reuniões, busca de coroinhas, divisão ativos/inativos e painel de frequência por pessoa com o progresso da medalha 📚 Coroinha Aplicado. |
| `relatorio_chamada.py` | Exportação da **folha de chamada da missa** (PDF A4 e CSV, com versão em branco para preencher à mão) e da **lista de presença de reuniões/ensaios** (PDF A4 e CSV) com os dados da capela, escala e status. |
| `sacristia_utils.py` | Funções puras da aba **Sacristia & Caixa**: filtros e resumos do livro-caixa (período, tipo, categoria, busca, saldo anterior, resumo mensal, totais por categoria), acompanhamento de campanhas/metas, cálculo do estoque de vestes (total, em uso, lavagem, disponível e faltando) e tamanhos necessários para cada celebração. |
| `relatorio_sacristia.py` | Relatórios da Sacristia & Caixa: **PDF mensal do livro-caixa** (saldo anterior, entradas, saídas, saldo final, movimentações, campanhas e assinaturas), **CSV** (separador `;`, UTF-8 com BOM e neutralização de fórmulas) e **checklist imprimível de vestes em PDF** por celebração. |
| `certificado.py` | Geração do Certificado de Participação e Dedicação em PDF (ReportLab, A4 paisagem) com **4 modelos visuais**, foto/avatar, total de missas, tempo de dedicação à comunidade (quando a data de ingresso está cadastrada), medalhas com **brasões vetoriais 256×256 gerados na hora com Pillow** (dourado metálico e bordô litúrgico, fundo transparente), assinaturas do **Pároco** (ou nome digitado), **Coordenador Geral da Pastoral** e **Coordenador(a) da Pastoral** (ou nome digitado/`Vice-Coordenador(a)`), **logo/brasão opcional centralizada no topo** (com deslocamento automático do cabeçalho), renderização da prévia em PNG via PyMuPDF (`renderizar_certificado_png`) e geração do ZIP de todos os coroinhas ativos (`gerar_zip_certificados`). |
| `card_generator.py` | Geração dos fundos, do card para WhatsApp (com horário e observações quando informados), do **card individual para os pais** (foto/avatar circular, nome, função, data, horário e capela), do pôster **Equipe Destaque do Mês**, do **pôster do pódio do ranking (1080×1350)** e das **cartas das 20 figurinhas** (artes sacras oficiais de `album_imagens/` com moldura, título, número e estado bloqueado em sépia) + imagem **1080×1350** do Álbum de Figurinhas (Pillow), com ajuste automático de fonte e espaçamento na Missa Solene (15 funções), exibição apenas das funções que têm coroinhas escalados e nomes abreviados (primeiro nome + segundo nome + último sobrenome). |
| `supabase_schema.sql` | Script SQL que cria as tabelas e o bucket público `fotos` no Supabase (já inclui os campos e tabelas das migrações v2, v3, v4, v5, v6, v7, v8, v9, v10 e v11). |
| `supabase_migration_v2.sql` | Script SQL para atualizar um projeto Supabase já existente, adicionando `nivel_experiencia`, `restricoes_dias` e `indisponivel_ate` sem apagar dados. |
| `supabase_migration_v3.sql` | Script SQL para atualizar um projeto Supabase já existente, adicionando a coluna `pontos_quiz` (INTEGER DEFAULT 0) na tabela `coroinhas` sem apagar dados. |
| `supabase_migration_v4.sql` | Script SQL para atualizar um projeto Supabase já existente, adicionando a coluna `tamanho_tunica` em `coroinhas` e criando a tabela `caixa_pastoral` (livro-caixa) sem apagar dados. |
| `supabase_migration_v5.sql` | Script SQL para atualizar um projeto Supabase já existente, criando as tabelas `reunioes` e `presencas_reunioes` (reuniões de formação e ensaios) sem apagar dados. |
| `supabase_migration_v6.sql` | Script SQL para atualizar um projeto Supabase já existente, adicionando a coluna `data_ingresso` (data de ingresso / investidura na pastoral) em `coroinhas` sem apagar dados. |
| `supabase_migration_v7.sql` | Script SQL para atualizar um projeto Supabase já existente, adicionando a coluna `cargo` (Função na Pastoral: Coroinha, Cerimoniário(a), Coordenador(a) ou Coordenador(a) Geral) em `coroinhas` sem apagar dados. |
| `supabase_migration_v8.sql` | Script SQL para atualizar um projeto Supabase já existente, adicionando `chamada_realizada` em `escalas` e `substituto_de_id`/`substituto_de_nome` em `participacoes`, com backfill das chamadas já marcadas, sem apagar dados. |
| `supabase_migration_v9.sql` | Script SQL para atualizar um projeto Supabase já existente, criando as tabelas `quiz_tentativas` (histórico do Quiz com limite diário), `guia_progresso` (itens marcados no Guia) e `portal_links` (tokens opacos do Portal Público), com permissões e RLS, sem apagar dados. |
| `supabase_migration_v10.sql` | Script SQL para atualizar um projeto Supabase já existente, adicionando `horario`, `observacoes` e `tipo_celebracao` em `escalas` (usados no card, PDF, avisos do WhatsApp, calendário `.ics` e edição da escala), sem apagar dados. |
| `supabase_migration_v11.sql` | Script SQL para atualizar um projeto Supabase já existente: adiciona `tamanho_sobrepeliz` em `coroinhas`; `categoria`, `forma_pagamento`, `comprovante`, `campanha_id`, `criado_em` e `atualizado_em` em `caixa_pastoral`; e cria as tabelas `caixa_historico`, `campanhas`, `estoque_vestes` e `movimentacoes_vestes`, com permissões e RLS, sem apagar dados. |
| `requirements.txt` | Bibliotecas instaladas pelo Streamlit Cloud (inclui `openpyxl` para o backup e a importação em Excel, `reportlab` para o certificado em PDF, `pymupdf` para gerar a pré-visualização PNG do certificado, `streamlit-cropper` para o recorte de fotos e `requests` para o avatar 3D). |
| `fundos/` | Fundos padrão do card (1080×1080): Verde, Roxo, Branco/Dourado e Vermelho (4 cores litúrgicas) + Litúrgico Dourado Suave e Azul Mariano. |
| `fonts/` | Fontes DejaVu empacotadas (com acentos/cedilha) para o card sair igual no Windows e no Streamlit Cloud. |
| `fotos_coroinhas/` | Fotos dos coroinhas no modo local (não vai para o GitHub). |
| `.streamlit/secrets.example.toml` | Exemplo de como preencher as credenciais. |
| `iniciar_pastoral.bat` e `icone.ico` | Atalho para abrir o app no Windows. |
| `test_*.py` | Testes automáticos. |

> O `.gitignore` já impede o envio de `pastoral.db`, fotos locais, fundos enviados e do arquivo de segredos (`.streamlit/secrets.toml`).

---

## Passo 1 — Criar o banco gratuito no Supabase

O Supabase guarda os dados e as fotos na nuvem. O plano gratuito é suficiente para uma pastoral.

1. Acesse **https://supabase.com** e crie uma conta gratuita (pode entrar com o GitHub).
2. Clique em **New project**:
   - **Name**: `pastoral-coroinhas` (ou o nome que preferir).
   - **Database Password**: crie uma senha forte e guarde (não é usada pelo app, mas o Supabase pede).
   - **Region**: escolha `South America (São Paulo)` se aparecer (ou a mais próxima).
   - Clique em **Create new project** e espere alguns instantes até o projeto ficar pronto.
3. No menu lateral, abra **SQL Editor** → **New query**.
4. Copie **todo o conteúdo** do arquivo `supabase_schema.sql` (está na raiz deste repositório; o conteúdo também está no fim desta seção) e cole no editor.
5. Clique em **Run** (ou `Ctrl + Enter`). Deve aparecer “Success”. Isso cria as tabelas `coroinhas`, `escalas`, `participacoes`, `caixa_pastoral`, `reunioes` e `presencas_reunioes`, com as permissões de acesso para a chave pública do app, e também o **bucket público `fotos`** no Storage (com as políticas de envio/leitura). Se você já tinha rodado uma versão antiga do script, rode novamente esta versão atualizada: ela não apaga dados e cria o bucket. Confira em **Storage** se o bucket `fotos` aparece marcado como **Public**.
6. Agora copie as duas credenciais que o app precisa. No painel do Supabase, abra **Project Settings** (ícone de engrenagem) → **API** (ou **API Keys**):
   - **Project URL**: algo como `https://abcdefgh.supabase.co` → será o `SUPABASE_URL`.
   - **anon public** / **Publishable key**: uma chave pública comprida → será o `SUPABASE_KEY`.
7. **Projeto já existente (atualização v2)**: se as tabelas já foram criadas numa versão anterior, rode também o conteúdo de `supabase_migration_v2.sql` no **SQL Editor** (ou apenas rode novamente o `supabase_schema.sql` atualizado). Ele adiciona as colunas `nivel_experiencia`, `restricoes_dias` e `indisponivel_ate` na tabela `coroinhas` **sem apagar os dados já cadastrados**:

   ```sql
   ALTER TABLE public.coroinhas
       ADD COLUMN IF NOT EXISTS nivel_experiencia TEXT DEFAULT 'Intermediário';

   ALTER TABLE public.coroinhas
       ADD COLUMN IF NOT EXISTS restricoes_dias TEXT;

   ALTER TABLE public.coroinhas
       ADD COLUMN IF NOT EXISTS indisponivel_ate TEXT;

   UPDATE public.coroinhas
       SET nivel_experiencia = 'Intermediário'
       WHERE nivel_experiencia IS NULL OR btrim(nivel_experiencia) = '';
   ```

   **Atualização v3 (pontos do Quiz)**: se o seu projeto Supabase já existia, rode também `supabase_migration_v3.sql` no **SQL Editor** (ou rode novamente o `supabase_schema.sql` atualizado). Ele adiciona a coluna `pontos_quiz` na tabela `coroinhas`, **sem apagar os dados já cadastrados**:

   ```sql
   ALTER TABLE coroinhas
       ADD COLUMN IF NOT EXISTS pontos_quiz INTEGER DEFAULT 0;

   UPDATE public.coroinhas
       SET pontos_quiz = 0
       WHERE pontos_quiz IS NULL;
   ```

   **Atualização v4 (Sacristia & Caixa)**: se o seu projeto Supabase já existia, rode também `supabase_migration_v4.sql` no **SQL Editor** (ou rode novamente o `supabase_schema.sql` atualizado). Ele adiciona a coluna `tamanho_tunica` na tabela `coroinhas` e cria a tabela `caixa_pastoral` (com permissões e RLS), **sem apagar os dados já cadastrados**:

   ```sql
   ALTER TABLE coroinhas
       ADD COLUMN IF NOT EXISTS tamanho_tunica TEXT DEFAULT 'Não informada';

   UPDATE public.coroinhas
       SET tamanho_tunica = 'Não informada'
       WHERE tamanho_tunica IS NULL OR btrim(tamanho_tunica) = '';

   CREATE TABLE IF NOT EXISTS public.caixa_pastoral (
       id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
       data_movimento TEXT NOT NULL,
       tipo TEXT NOT NULL CHECK (tipo IN ('Entrada', 'Saída')),
       descricao TEXT NOT NULL,
       valor REAL NOT NULL,
       responsavel TEXT
   );
   ```

   **Atualização v5 (Reuniões de Formação e Ensaios)**: se o seu projeto Supabase já existia, rode também `supabase_migration_v5.sql` no **SQL Editor** (ou rode novamente o `supabase_schema.sql` atualizado). Ele cria as tabelas `reunioes` e `presencas_reunioes` (com permissões e RLS), **sem apagar os dados já cadastrados**:

   ```sql
   CREATE TABLE IF NOT EXISTS public.reunioes (
       id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
       data_reuniao TEXT NOT NULL,
       tema TEXT NOT NULL,
       observacoes TEXT
   );

   CREATE TABLE IF NOT EXISTS public.presencas_reunioes (
       id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
       reuniao_id BIGINT NOT NULL REFERENCES public.reunioes (id) ON DELETE CASCADE,
       coroinha_id BIGINT NOT NULL REFERENCES public.coroinhas (id) ON DELETE CASCADE,
       presente INTEGER NOT NULL DEFAULT 1 CHECK (presente IN (0, 1)),
       UNIQUE (reuniao_id, coroinha_id)
   );
   ```

   **Atualização v6 (Data de Ingresso / Investidura)**: se o seu projeto Supabase já existia, rode também `supabase_migration_v6.sql` no **SQL Editor** (ou rode novamente o `supabase_schema.sql` atualizado). Ele adiciona a coluna `data_ingresso` na tabela `coroinhas` (opcional, formato `AAAA-MM-DD`), **sem apagar os dados já cadastrados**:

   ```sql
   ALTER TABLE public.coroinhas
       ADD COLUMN IF NOT EXISTS data_ingresso TEXT;

   NOTIFY pgrst, 'reload schema';
   ```

   **Atualização v7 (Função / Cargo na Pastoral)**: se o seu projeto Supabase já existia, rode também `supabase_migration_v7.sql` no **SQL Editor** (ou rode novamente o `supabase_schema.sql` atualizado). Ele adiciona a coluna `cargo` na tabela `coroinhas` (padrão `Coroinha`, aceitando `Cerimoniário(a)`, `Coordenador(a)` e `Coordenador(a) Geral`), **sem apagar os dados já cadastrados**:

   ```sql
   ALTER TABLE public.coroinhas
       ADD COLUMN IF NOT EXISTS cargo TEXT DEFAULT 'Coroinha';

   UPDATE public.coroinhas
       SET cargo = 'Coroinha'
       WHERE cargo IS NULL OR btrim(cargo) = '';

   NOTIFY pgrst, 'reload schema';
   ```

   **Atualização v8 (Chamada / Presença)**: se o seu projeto Supabase já existia, rode também `supabase_migration_v8.sql` no **SQL Editor** (ou rode novamente o `supabase_schema.sql` atualizado). Ele adiciona a coluna `chamada_realizada` em `escalas` e as colunas `substituto_de_id`/`substituto_de_nome` em `participacoes`, marcando como realizada a chamada das escalas que já tinham faltas ou substituições registradas, **sem apagar os dados**:

   ```sql
   ALTER TABLE public.escalas
       ADD COLUMN IF NOT EXISTS chamada_realizada INTEGER NOT NULL DEFAULT 0;

   ALTER TABLE public.participacoes
       ADD COLUMN IF NOT EXISTS substituto_de_id INTEGER;
   ALTER TABLE public.participacoes
       ADD COLUMN IF NOT EXISTS substituto_de_nome TEXT;

   UPDATE public.escalas e
      SET chamada_realizada = 1
    WHERE e.chamada_realizada = 0
      AND EXISTS (
          SELECT 1 FROM public.participacoes p
           WHERE p.escala_id = e.id AND p.status <> 'Presente'
      );

   NOTIFY pgrst, 'reload schema';
   ```

   **Atualização v9 (Formação & Quiz / Portal com token)**: se o seu projeto Supabase já existia, rode também `supabase_migration_v9.sql` no **SQL Editor** (ou rode novamente o `supabase_schema.sql` atualizado). Ele cria as tabelas `quiz_tentativas` (cada tentativa do Quiz com data, nível, acertos, total, erros e pontos creditados), `guia_progresso` (marcações `estudei`/`revisar` por item do Guia) e `portal_links` (token aleatório/opaco por coroinha para o Portal Público), com permissões e RLS, **sem apagar os dados já cadastrados**:

   ```sql
   CREATE TABLE IF NOT EXISTS public.quiz_tentativas (
       id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
       coroinha_id BIGINT NOT NULL REFERENCES public.coroinhas (id) ON DELETE CASCADE,
       data_hora TEXT NOT NULL,
       data_iso TEXT NOT NULL,
       nivel TEXT,
       acertos INTEGER NOT NULL DEFAULT 0,
       total INTEGER NOT NULL DEFAULT 0,
       vale_pontos INTEGER NOT NULL DEFAULT 1 CHECK (vale_pontos IN (0, 1)),
       pontos_creditados INTEGER NOT NULL DEFAULT 0,
       erros_json TEXT
   );

   CREATE TABLE IF NOT EXISTS public.guia_progresso (
       id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
       coroinha_id BIGINT NOT NULL DEFAULT 0,
       item_id TEXT NOT NULL,
       status TEXT NOT NULL CHECK (status IN ('estudei', 'revisar')),
       atualizado_em TEXT NOT NULL,
       UNIQUE (coroinha_id, item_id)
   );

   CREATE TABLE IF NOT EXISTS public.portal_links (
       id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
       coroinha_id BIGINT NOT NULL UNIQUE REFERENCES public.coroinhas (id) ON DELETE CASCADE,
       token TEXT NOT NULL UNIQUE,
       criado_em TEXT NOT NULL
   );

   NOTIFY pgrst, 'reload schema';
   ```

   No modo SQLite local (sem Supabase) não é preciso rodar nada: o app acrescenta as colunas e cria as tabelas novas automaticamente ao abrir, preservando os dados.

   **Atualização v10 (horário, observações e tipo de celebração da escala)**: se o seu projeto Supabase já existia, rode também `supabase_migration_v10.sql` no **SQL Editor** (ou rode novamente o `supabase_schema.sql` atualizado). Ele acrescenta as colunas `horario`, `observacoes` e `tipo_celebracao` na tabela `escalas` **sem apagar os dados**:

   ```sql
   ALTER TABLE public.escalas ADD COLUMN IF NOT EXISTS horario TEXT;
   ALTER TABLE public.escalas ADD COLUMN IF NOT EXISTS observacoes TEXT;
   ALTER TABLE public.escalas ADD COLUMN IF NOT EXISTS tipo_celebracao TEXT;

   NOTIFY pgrst, 'reload schema';
   ```

   **Atualização v11 (Sacristia & Caixa completo)**: se o seu projeto Supabase já existia, rode também `supabase_migration_v11.sql` no **SQL Editor** (ou rode novamente o `supabase_schema.sql` atualizado). Ele acrescenta `tamanho_sobrepeliz` em `coroinhas`, os novos campos de `caixa_pastoral` (`categoria`, `forma_pagamento`, `comprovante`, `campanha_id`, `criado_em`, `atualizado_em`) e cria as tabelas `caixa_historico`, `campanhas`, `estoque_vestes` e `movimentacoes_vestes`, com permissões e RLS, **sem apagar os dados**:

   ```sql
   ALTER TABLE public.coroinhas
       ADD COLUMN IF NOT EXISTS tamanho_sobrepeliz TEXT DEFAULT 'Não informada';

   ALTER TABLE public.caixa_pastoral ADD COLUMN IF NOT EXISTS categoria TEXT DEFAULT 'Geral';
   ALTER TABLE public.caixa_pastoral ADD COLUMN IF NOT EXISTS forma_pagamento TEXT DEFAULT '';
   ALTER TABLE public.caixa_pastoral ADD COLUMN IF NOT EXISTS comprovante TEXT DEFAULT '';
   ALTER TABLE public.caixa_pastoral ADD COLUMN IF NOT EXISTS campanha_id BIGINT;
   ALTER TABLE public.caixa_pastoral ADD COLUMN IF NOT EXISTS criado_em TEXT;
   ALTER TABLE public.caixa_pastoral ADD COLUMN IF NOT EXISTS atualizado_em TEXT;

   CREATE TABLE IF NOT EXISTS public.caixa_historico (
       id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
       movimento_id BIGINT,
       acao TEXT NOT NULL CHECK (acao IN ('criado', 'editado', 'excluido')),
       data_hora TEXT NOT NULL,
       dados_anteriores TEXT,
       dados_novos TEXT
   );

   CREATE TABLE IF NOT EXISTS public.campanhas (
       id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
       nome TEXT NOT NULL,
       descricao TEXT,
       meta REAL NOT NULL DEFAULT 0,
       data_inicio TEXT,
       data_fim TEXT,
       ativo INTEGER NOT NULL DEFAULT 1 CHECK (ativo IN (0, 1)),
       criado_em TEXT
   );

   CREATE TABLE IF NOT EXISTS public.estoque_vestes (
       id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
       tipo_veste TEXT NOT NULL CHECK (tipo_veste IN ('Túnica', 'Sobrepeliz')),
       tamanho TEXT NOT NULL,
       quantidade INTEGER NOT NULL DEFAULT 0,
       em_lavagem INTEGER NOT NULL DEFAULT 0,
       UNIQUE (tipo_veste, tamanho)
   );

   CREATE TABLE IF NOT EXISTS public.movimentacoes_vestes (
       id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
       coroinha_id BIGINT REFERENCES public.coroinhas (id) ON DELETE SET NULL,
       coroinha_nome TEXT,
       tipo_veste TEXT NOT NULL CHECK (tipo_veste IN ('Túnica', 'Sobrepeliz')),
       tamanho TEXT NOT NULL,
       acao TEXT NOT NULL CHECK (acao IN ('Retirada', 'Devolução')),
       data_movimento TEXT NOT NULL,
       estado_conservacao TEXT,
       observacoes TEXT,
       criado_em TEXT
   );

   -- Permissões, RLS e políticas: veja o arquivo supabase_migration_v11.sql.
   NOTIFY pgrst, 'reload schema';
   ```

> ⚠️ Use a chave **pública** (`anon` / `publishable`). **Nunca** use a chave `service_role` / `secret` no app.

> 🔐 **Sobre a segurança no Supabase:** o app não tem login de usuário final no Supabase e usa a chave pública (`anon`/`publishable`) direto do Streamlit; por isso as políticas de RLS liberam o acesso à chave do projeto (inclusive nas tabelas novas `quiz_tentativas`, `guia_progresso` e `portal_links`). Mantenha a chave apenas nos Secrets e não a divulgue; quem tiver acesso à chave consegue ler/gravar pela API REST. O token do Portal Público é aleatório e opaco, e o link pode ser renovado a qualquer momento pela coordenação, mas o Portal é um recurso sem senha (o Quiz e o progresso do Guia só gravam no coroinha daquele link).

<details>
<summary><b>Ver o conteúdo de <code>supabase_schema.sql</code> (para copiar e colar)</b></summary>

```sql
-- ============================================================================
-- Pastoral dos Coroinhas - esquema para o Supabase (PostgreSQL + Storage)
-- Execute este script UMA VEZ no SQL Editor do seu projeto Supabase:
--   Supabase Dashboard > SQL Editor > New query > colar tudo > Run
-- Pode ser executado novamente com segurança (não apaga dados existentes).
-- ============================================================================

-- 1) Tabelas -----------------------------------------------------------------

create table if not exists public.coroinhas (
    id bigint generated by default as identity primary key,
    nome text not null,
    data_nascimento text,
    data_ingresso text,
    nome_pai text,
    nome_mae text,
    telefone_pais text,
    foto_path text,
    ativo integer not null default 1 check (ativo in (0, 1)),
    nivel_experiencia text default 'Intermediário',
    restricoes_dias text,
    indisponivel_ate text,
    pontos_quiz integer default 0,
    tamanho_tunica text default 'Não informada',
    tamanho_sobrepeliz text default 'Não informada',
    cargo text default 'Coroinha'
);

-- Atualiza bancos criados antes da migração v2 (não apaga dados).
alter table public.coroinhas
    add column if not exists nivel_experiencia text default 'Intermediário';
alter table public.coroinhas
    add column if not exists restricoes_dias text;
alter table public.coroinhas
    add column if not exists indisponivel_ate text;

-- Atualiza bancos criados antes da migração v3 (pontos do quiz).
alter table public.coroinhas
    add column if not exists pontos_quiz integer default 0;

-- Atualiza bancos criados antes da migração v4 (tamanho da veste).
alter table public.coroinhas
    add column if not exists tamanho_tunica text default 'Não informada';

-- Atualiza bancos criados antes da migração v6 (data de ingresso/investidura).
alter table public.coroinhas
    add column if not exists data_ingresso text;

-- Atualiza bancos criados antes da migração v7 (função/cargo na pastoral:
-- Coroinha, Cerimoniário(a), Coordenador(a) ou Coordenador(a) Geral).
alter table public.coroinhas
    add column if not exists cargo text default 'Coroinha';

-- Atualiza bancos criados antes da migração v11 (sobrepeliz separada da túnica).
alter table public.coroinhas
    add column if not exists tamanho_sobrepeliz text default 'Não informada';

update public.coroinhas
    set nivel_experiencia = 'Intermediário'
    where nivel_experiencia is null or btrim(nivel_experiencia) = '';

update public.coroinhas
    set tamanho_tunica = 'Não informada'
    where tamanho_tunica is null or btrim(tamanho_tunica) = '';

update public.coroinhas
    set cargo = 'Coroinha'
    where cargo is null or btrim(cargo) = '';

update public.coroinhas
    set tamanho_sobrepeliz = 'Não informada'
    where tamanho_sobrepeliz is null or btrim(tamanho_sobrepeliz) = '';

create table if not exists public.escalas (
    id bigint generated by default as identity primary key,
    data_missa text not null,
    dia_semana text,
    capela text,
    responsaveis text,
    funcoes_json text,
    criado_em timestamptz not null default now(),
    chamada_realizada integer not null default 0,
    horario text,
    observacoes text,
    tipo_celebracao text
);

create table if not exists public.participacoes (
    id bigint generated by default as identity primary key,
    escala_id bigint not null references public.escalas (id) on delete cascade,
    coroinha_id bigint not null references public.coroinhas (id) on delete cascade,
    funcao text not null,
    status text not null default 'Presente'
        check (status in ('Presente', 'Faltou', 'Substituido')),
    substituto_de_id bigint,
    substituto_de_nome text
);

-- Atualiza bancos criados antes da migração v8 (dados da substituição).
alter table public.participacoes
    add column if not exists substituto_de_id bigint;
alter table public.participacoes
    add column if not exists substituto_de_nome text;

-- Atualiza bancos criados antes da migração v8 (chamada realizada/pendente).
-- O backfill só roda quando a coluna é recém-criada, preservando chamadas
-- reabertas manualmente (mesma regra de supabase_migration_v8.sql).
do $$
begin
    if not exists (
        select 1
        from information_schema.columns
        where table_schema = 'public'
          and table_name = 'escalas'
          and column_name = 'chamada_realizada'
    ) then
        alter table public.escalas
            add column chamada_realizada integer not null default 0;

        update public.escalas e
            set chamada_realizada = 1
            where exists (
                select 1
                from public.participacoes p
                where p.escala_id = e.id
                  and p.status <> 'Presente'
            );
    end if;
end
$$;

-- Atualiza bancos criados antes da migração v10 (horário, observações e tipo
-- de celebração da escala; ver também supabase_migration_v10.sql).
alter table public.escalas
    add column if not exists horario text;
alter table public.escalas
    add column if not exists observacoes text;
alter table public.escalas
    add column if not exists tipo_celebracao text;

create index if not exists idx_participacoes_escala
    on public.participacoes (escala_id);
create index if not exists idx_participacoes_coroinha
    on public.participacoes (coroinha_id);

create table if not exists public.caixa_pastoral (
    id bigint generated by default as identity primary key,
    data_movimento text not null,
    tipo text not null check (tipo in ('Entrada', 'Saída')),
    descricao text not null,
    valor real not null,
    responsavel text,
    categoria text default 'Geral',
    forma_pagamento text default '',
    comprovante text default '',
    campanha_id bigint,
    criado_em text,
    atualizado_em text
);

alter table public.caixa_pastoral
    add column if not exists categoria text default 'Geral';
alter table public.caixa_pastoral
    add column if not exists forma_pagamento text default '';
alter table public.caixa_pastoral
    add column if not exists comprovante text default '';
alter table public.caixa_pastoral
    add column if not exists campanha_id bigint;
alter table public.caixa_pastoral
    add column if not exists criado_em text;
alter table public.caixa_pastoral
    add column if not exists atualizado_em text;

create index if not exists idx_caixa_pastoral_data
    on public.caixa_pastoral (data_movimento);

create table if not exists public.caixa_historico (
    id bigint generated by default as identity primary key,
    movimento_id bigint,
    acao text not null check (acao in ('criado', 'editado', 'excluido')),
    data_hora text not null,
    dados_anteriores text,
    dados_novos text
);

create index if not exists idx_caixa_historico_movimento
    on public.caixa_historico (movimento_id);

create table if not exists public.campanhas (
    id bigint generated by default as identity primary key,
    nome text not null,
    descricao text,
    meta real not null default 0,
    data_inicio text,
    data_fim text,
    ativo integer not null default 1 check (ativo in (0, 1)),
    criado_em text
);

create table if not exists public.estoque_vestes (
    id bigint generated by default as identity primary key,
    tipo_veste text not null check (tipo_veste in ('Túnica', 'Sobrepeliz')),
    tamanho text not null,
    quantidade integer not null default 0,
    em_lavagem integer not null default 0,
    unique (tipo_veste, tamanho)
);

create table if not exists public.movimentacoes_vestes (
    id bigint generated by default as identity primary key,
    coroinha_id bigint references public.coroinhas (id) on delete set null,
    coroinha_nome text,
    tipo_veste text not null check (tipo_veste in ('Túnica', 'Sobrepeliz')),
    tamanho text not null,
    acao text not null check (acao in ('Retirada', 'Devolução')),
    data_movimento text not null,
    estado_conservacao text,
    observacoes text,
    criado_em text
);

create index if not exists idx_movimentacoes_vestes_coroinha
    on public.movimentacoes_vestes (coroinha_id);

create table if not exists public.reunioes (
    id bigint generated by default as identity primary key,
    data_reuniao text not null,
    tema text not null,
    observacoes text
);

create index if not exists idx_reunioes_data
    on public.reunioes (data_reuniao);

create table if not exists public.presencas_reunioes (
    id bigint generated by default as identity primary key,
    reuniao_id bigint not null references public.reunioes (id) on delete cascade,
    coroinha_id bigint not null references public.coroinhas (id) on delete cascade,
    presente integer not null default 1 check (presente in (0, 1)),
    unique (reuniao_id, coroinha_id)
);

create index if not exists idx_presencas_reunioes_reuniao
    on public.presencas_reunioes (reuniao_id);
create index if not exists idx_presencas_reunioes_coroinha
    on public.presencas_reunioes (coroinha_id);

-- Histórico de tentativas do Quiz (migração v9)
create table if not exists public.quiz_tentativas (
    id bigint generated by default as identity primary key,
    coroinha_id bigint not null references public.coroinhas (id) on delete cascade,
    data_hora text not null,
    data_iso text not null,
    nivel text,
    acertos integer not null default 0 check (acertos >= 0),
    total integer not null default 0,
    vale_pontos integer not null default 1 check (vale_pontos in (0, 1)),
    pontos_creditados integer not null default 0,
    erros_json text,
    constraint quiz_tentativas_acertos_total check (acertos <= total)
);

create index if not exists idx_quiz_tentativas_coroinha
    on public.quiz_tentativas (coroinha_id);
create index if not exists idx_quiz_tentativas_data
    on public.quiz_tentativas (coroinha_id, data_iso);

-- Progresso de estudo do Guia (migração v9; coroinha_id = 0 é o progresso geral)
-- Sem FK em coroinha_id porque 0 representa o progresso geral da coordenação;
-- a exclusão de um coroinha é limpa pela aplicação (database/supabase_backend).
create table if not exists public.guia_progresso (
    id bigint generated by default as identity primary key,
    coroinha_id bigint not null default 0,
    item_id text not null,
    status text not null check (status in ('estudei', 'revisar')),
    atualizado_em text not null,
    unique (coroinha_id, item_id)
);

-- Links públicos do Álbum com token aleatório/opaco (migração v9)
create table if not exists public.portal_links (
    id bigint generated by default as identity primary key,
    coroinha_id bigint not null unique references public.coroinhas (id) on delete cascade,
    token text not null unique,
    criado_em text not null
);

-- O índice de ``token`` é criado implicitamente pela restrição unique.

-- 2) Permissões das tabelas --------------------------------------------------

grant usage on schema public to anon, authenticated;
grant select, insert, update, delete
    on public.coroinhas, public.escalas, public.participacoes, public.caixa_pastoral,
       public.caixa_historico, public.campanhas, public.estoque_vestes,
       public.movimentacoes_vestes, public.reunioes, public.presencas_reunioes,
       public.quiz_tentativas, public.guia_progresso, public.portal_links
    to anon, authenticated;
grant usage, select on all sequences in schema public to anon, authenticated;

-- 3) Row Level Security das tabelas ------------------------------------------
-- O app usa a chave pública (anon/publishable) guardada apenas nos Secrets do
-- Streamlit Cloud (ou em .streamlit/secrets.toml local, que não vai para o Git).

alter table public.coroinhas enable row level security;
alter table public.escalas enable row level security;
alter table public.participacoes enable row level security;
alter table public.caixa_pastoral enable row level security;
alter table public.reunioes enable row level security;
alter table public.presencas_reunioes enable row level security;
alter table public.quiz_tentativas enable row level security;
alter table public.guia_progresso enable row level security;
alter table public.portal_links enable row level security;
alter table public.caixa_historico enable row level security;
alter table public.campanhas enable row level security;
alter table public.estoque_vestes enable row level security;
alter table public.movimentacoes_vestes enable row level security;

drop policy if exists "acesso_total_coroinhas" on public.coroinhas;
create policy "acesso_total_coroinhas" on public.coroinhas
    for all to anon, authenticated using (true) with check (true);

drop policy if exists "acesso_total_escalas" on public.escalas;
create policy "acesso_total_escalas" on public.escalas
    for all to anon, authenticated using (true) with check (true);

drop policy if exists "acesso_total_participacoes" on public.participacoes;
create policy "acesso_total_participacoes" on public.participacoes
    for all to anon, authenticated using (true) with check (true);

drop policy if exists "acesso_total_caixa_pastoral" on public.caixa_pastoral;
create policy "acesso_total_caixa_pastoral" on public.caixa_pastoral
    for all to anon, authenticated using (true) with check (true);

drop policy if exists "acesso_total_caixa_historico" on public.caixa_historico;
create policy "acesso_total_caixa_historico" on public.caixa_historico
    for all to anon, authenticated using (true) with check (true);

drop policy if exists "acesso_total_campanhas" on public.campanhas;
create policy "acesso_total_campanhas" on public.campanhas
    for all to anon, authenticated using (true) with check (true);

drop policy if exists "acesso_total_estoque_vestes" on public.estoque_vestes;
create policy "acesso_total_estoque_vestes" on public.estoque_vestes
    for all to anon, authenticated using (true) with check (true);

drop policy if exists "acesso_total_movimentacoes_vestes" on public.movimentacoes_vestes;
create policy "acesso_total_movimentacoes_vestes" on public.movimentacoes_vestes
    for all to anon, authenticated using (true) with check (true);

drop policy if exists "acesso_total_reunioes" on public.reunioes;
create policy "acesso_total_reunioes" on public.reunioes
    for all to anon, authenticated using (true) with check (true);

drop policy if exists "acesso_total_presencas_reunioes" on public.presencas_reunioes;
create policy "acesso_total_presencas_reunioes" on public.presencas_reunioes
    for all to anon, authenticated using (true) with check (true);

drop policy if exists "acesso_total_quiz_tentativas" on public.quiz_tentativas;
create policy "acesso_total_quiz_tentativas" on public.quiz_tentativas
    for all to anon, authenticated using (true) with check (true);

drop policy if exists "acesso_total_guia_progresso" on public.guia_progresso;
create policy "acesso_total_guia_progresso" on public.guia_progresso
    for all to anon, authenticated using (true) with check (true);

drop policy if exists "acesso_total_portal_links" on public.portal_links;
create policy "acesso_total_portal_links" on public.portal_links
    for all to anon, authenticated using (true) with check (true);

-- 4) Bucket público de fotos -------------------------------------------------
-- As fotos dos coroinhas e os fundos enviados ficam no bucket "fotos"
-- (pastas "coroinha/" e "fundo/") e a URL pública é gravada em foto_path.
-- Alternativa pelo painel: Storage > New bucket > nome "fotos" > Public.
-- As políticas abaixo também podem ser criadas em Storage > Policies.

insert into storage.buckets (id, name, public)
values ('fotos', 'fotos', true)
on conflict (id) do update set public = true;

drop policy if exists "fotos_leitura_publica" on storage.objects;
create policy "fotos_leitura_publica" on storage.objects
    for select to public using (bucket_id = 'fotos');

drop policy if exists "fotos_envio_publico" on storage.objects;
create policy "fotos_envio_publico" on storage.objects
    for insert to anon, authenticated with check (bucket_id = 'fotos');

drop policy if exists "fotos_atualizacao_publica" on storage.objects;
create policy "fotos_atualizacao_publica" on storage.objects
    for update to anon, authenticated
    using (bucket_id = 'fotos') with check (bucket_id = 'fotos');

drop policy if exists "fotos_remocao_publica" on storage.objects;
create policy "fotos_remocao_publica" on storage.objects
    for delete to anon, authenticated using (bucket_id = 'fotos');

-- 5) Recarregar o cache do PostgREST (opcional; o Supabase costuma fazer sozinho)
notify pgrst, 'reload schema';
```

</details>

---

## Passo 2 — Testar no computador (opcional, mas recomendado)

1. Instale as dependências (uma vez só), na pasta do projeto:

   ```powershell
   python -m pip install -r requirements.txt
   ```

2. Para usar o Supabase também no computador, copie `.streamlit/secrets.example.toml` para `.streamlit/secrets.toml` e preencha com a URL e a chave pública do seu projeto:

   ```toml
   SUPABASE_URL = "https://SEU-PROJETO.supabase.co"
   SUPABASE_KEY = "SUA-CHAVE-ANON-OU-PUBLISHABLE"
   APP_PASSWORD = "sua-senha-do-app"
   ```

   O arquivo `.streamlit/secrets.toml` **não** vai para o GitHub (está no `.gitignore`). Se preferir testar sem Supabase, pule esta etapa: o app usará o SQLite local. O `APP_PASSWORD` é opcional: sem ele, o login usa a senha padrão `coroinhas2026`.

3. Rode o app:

   ```powershell
   streamlit run app.py
   ```

   (Ou dê dois cliques no atalho `iniciar_pastoral.bat` / atalho da Área de Trabalho.)

4. Confira no rodapé da página: deve aparecer `💾 Armazenamento: Supabase (nuvem)...` se as credenciais estiverem corretas, ou `SQLite local` caso contrário. Cadastre um coroinha de teste e veja se ele aparece no **Table Editor** do Supabase, na tabela `coroinhas`.

---

## Passo 3 — Subir o projeto para o GitHub

O GitHub guarda o código do app (sem os dados nem segredos — o `.gitignore` cuida disso). Se ainda não tem conta, crie uma gratuita em **https://github.com**.

### Opção A — Pelo terminal (recomendado)

Se o Git ainda não estiver instalado, baixe em https://git-scm.com/download/win. Depois, na pasta do projeto, execute:

```powershell
cd "C:\Users\ADM\Desktop\PASTORAL DE COROINHAS"
git init
git add .
git commit -m "Pastoral dos Coroinhas - app Streamlit"
git branch -M main
```

Crie um repositório vazio no GitHub: **+** (canto superior direito) → **New repository** → nome `pastoral-coroinhas` → escolha **Private** (recomendado) ou Public → **Create repository** (não marque para adicionar README ou .gitignore). Copie o endereço do repositório e rode:

```powershell
git remote add origin https://github.com/SEU-USUARIO/pastoral-coroinhas.git
git push -u origin main
```

> Antes do `git commit`, rode `git status` e confirme que **não** aparecem `pastoral.db`, `.streamlit/secrets.toml`, arquivos `SENHA*.txt`, `Novo Documento de Texto.txt` nem fotos em `fotos_coroinhas/` (todos já estão no `.gitignore`).

### Opção B — Pelo site do GitHub (sem instalar nada)

1. Crie o repositório como acima e, na página dele, clique em **uploading an existing file**.
2. Arraste para a área de upload os arquivos e pastas do projeto: `app.py`, `album_figurinhas.py`, `passaporte.py`, `avatar_generator.py`, `backup.py`, `birthday_card.py`, `cadastro_utils.py`, `certificado.py`, `conquistas.py`, `card_generator.py`, `chamada_utils.py`, `database.py`, `escala_inteligente.py`, `escala_mensal.py`, `escala_utils.py`, `formacao.py`, `importacao_coroinhas.py`, `quiz.py`, `quiz_data.py`, `liturgia.py`, `ranking_utils.py`, `relatorio_cadastro.py`, `relatorio_chamada.py`, `relatorio_ranking.py`, `supabase_backend.py`, `whatsapp_utils.py`, `supabase_schema.sql`, `supabase_migration_v2.sql`, `supabase_migration_v3.sql`, `supabase_migration_v4.sql`, `supabase_migration_v5.sql`, `supabase_migration_v6.sql`, `supabase_migration_v7.sql`, `supabase_migration_v8.sql`, `supabase_migration_v9.sql`, `supabase_migration_v10.sql`, `supabase_migration_v11.sql`, `relatorio_sacristia.py`, `sacristia_utils.py`, `requirements.txt`, `README.md`, `.gitignore`, `icone.ico`, `iniciar_pastoral.bat`, todos os `test_*.py`, a pasta `fundos/` (os fundos padrão `.png`, incluindo as 4 cores litúrgicas), a pasta `fonts/` (as 3 fontes `.ttf` e a licença), a pasta `album_imagens/` (as 20 artes sacras das figurinhas) e `.streamlit/secrets.example.toml`.
3. **Não envie**: `pastoral.db`, a pasta `fotos_coroinhas/`, `.streamlit/secrets.toml`, `__pycache__/` e fundos `upload_*`.
4. Clique em **Commit changes**.

---

## Passo 4 — Publicar gratuitamente no Streamlit Community Cloud

1. Acesse **https://share.streamlit.io** e entre com a sua conta do GitHub (**Continue with GitHub**) e autorize o acesso aos seus repositórios.
2. Clique em **Create app** (ou **New app**) → **Deploy a public app from GitHub**.
3. Preencha:
   - **Repository**: `SEU-USUARIO/pastoral-coroinhas`
   - **Branch**: `main`
   - **Main file path**: `app.py`
   - **App URL** (opcional): algo como `pastoral-coroinhas` → o endereço final será `https://pastoral-coroinhas.streamlit.app`
4. Abra **Advanced settings** (ou, depois do deploy, entre no app → **⋮** → **Settings**) e, no campo **Secrets**, cole:

   ```toml
   SUPABASE_URL = "https://SEU-PROJETO.supabase.co"
   SUPABASE_KEY = "SUA-CHAVE-ANON-OU-PUBLISHABLE"
   APP_PASSWORD = "sua-senha-do-app"
   ```

   O `APP_PASSWORD` é a senha pedida na tela de login. Se você não colocar, o app usa a senha padrão `coroinhas2026` — troque para uma senha só sua.

5. Clique em **Save** e depois em **Deploy!**
6. Aguarde o build (cerca de 1 a 2 minutos na primeira vez). O app abrirá no navegador e já estará disponível no endereço `https://SEU-APP.streamlit.app`.
7. Abra o app e confirme no rodapé: `💾 Armazenamento: Supabase (nuvem) — dados e fotos salvos online`.

> Se você publicou sem configurar os Secrets, adicione-os depois em **share.streamlit.io** → app → **⋮** → **Settings** → **Secrets** → **Save**, e faça **Reboot app** (⋮ → Reboot app) para o app passar a usar o Supabase. Sem Supabase, o app funciona, mas os dados ficam em um SQLite temporário do servidor e **se perdem** quando o app reinicia.

---

## Passo 5 — Acessar pelo celular

1. Abra o endereço do app (ex.: `https://pastoral-coroinhas.streamlit.app`) no navegador do celular (Chrome no Android, Safari no iPhone).
2. Adicione à tela de início para abrir como se fosse um aplicativo:
   - **Android (Chrome)**: menu **⋮** → **Adicionar à tela inicial** / **Instalar aplicativo**.
   - **iPhone (Safari)**: botão **Compartilhar** → **Adicionar à Tela de Início**.
3. Pronto: o ícone abre o app direto no navegador, e tudo o que for cadastrado no celular ou no computador fica sincronizado pelo Supabase.

> No plano gratuito, o app “dorme” depois de um tempo sem uso. Ao abrir o link, ele acorda sozinho em cerca de 30 segundos — se aparecer a tela de hibernação, aguarde e recarregue a página.

## 🔒 Login e senha

- Ao abrir o app, aparece uma tela de login moderna e centralizada, com identidade litúrgica (fundo em gradiente, cartão translúcido com detalhes dourados e botão dourado) pedindo a senha antes de carregar qualquer dado. As cores acompanham o tema selecionado (inicialmente **Bordô Litúrgico & Dourado**).
- A senha é lida de `APP_PASSWORD` em **Secrets** (`st.secrets`). Se não estiver definida, o app usa a senha padrão `coroinhas2026`.
- Depois de entrar, o visual normal do app é restaurado, com o seletor **🎨 Tema** e o botão **🚪 Sair / Bloquear** no topo da página, ao lado do título; ao clicar em sair, o app volta para a tela de login (com o tema escolhido) e limpa a sessão.
- Para trocar a senha no Streamlit Cloud: **⋮ → Settings → Secrets**, altere `APP_PASSWORD`, **Save** e **Reboot app**.

## 🎨 Temas visuais

No topo do banner institucional, ao lado de **🚪 Sair / Bloquear**, o seletor **🎨 Tema** troca as cores de toda a interface em tempo real (banner, abas, botões, cartões, tabelas e tela de login). A escolha fica em `st.session_state["tema_atual"]` e começa em **1. Bordô Litúrgico (Padrão)**. Paletas disponíveis:

1. **Bordô Litúrgico (Padrão)** — bordô com dourado
2. **Azul Mariano** — azul-marinho com dourado
3. **Verde Tempo Comum** — verde com amarelo
4. **Roxo Advento / Quaresma** — roxo com dourado
5. **Dourado & Marfim (Solenidade)** — dourado/marrom com marfim
6. **Vermelho Mártires / Pentecostes** — vermelho com dourado claro
7. **Azul Petróleo Moderno** — verde-petróleo com dourado
8. **Grafite & Ouro (Minimalista)** — grafite com dourado
9. **Terracota Acolhedor** — terracota com dourado
10. **Rosa Gaudete / Laetare** — rosa com dourado

## 📥 Backup completo em Excel

- Abra a aba **🏆 Ranking & Performance** e desça até **💾 Backup de Dados**.
- Clique em **📥 Baixar Backup Completo (.xlsx)**. O arquivo gerado tem 4 abas:
  - **Coroinhas** — todos os dados do cadastro, incluindo `nivel_experiencia`, `restricoes_dias`, `indisponivel_ate`, `data_ingresso` (coluna **Data de Ingresso**), pontos do Quiz, `tamanho_tunica`, `tamanho_sobrepeliz` (**Tamanho da Sobrepeliz**) e `cargo` (coluna **Cargo**).
  - **Escalas** — data, dia, capela, responsáveis e as funções de cada escala.
  - **Participacoes** — coroinha, função, data/capela da escala e status de presença.
  - **Caixa** — livro-caixa completo (data, tipo, descrição, categoria, forma de pagamento, responsável, valor, comprovante, campanha e timestamps).
- O backup funciona tanto no modo Supabase quanto no SQLite local. Anexos de comprovante salvos em `comprovantes_caixa/` não entram no `.xlsx`; faça cópia separada dessa pasta se precisar guardá-los.

## 📥 Importação em Massa por Planilha (Excel/CSV)

No topo da aba **👦👧 Cadastro de Coroinhas**, o expansor **📥 Importar Vários Coroinhas por Planilha** permite cadastrar vários coroinhas de uma vez:

- Clique em **📄 Baixar Planilha Modelo (.xlsx)**: o arquivo vem com as colunas exatas `nome`, `data_nascimento`, `nome_pai`, `nome_mae`, `telefone_pais`, `nivel_experiencia`, `restricoes_dias`, `tamanho_tunica`, `data_ingresso` e `cargo` (além de uma aba **Instruções** com orientações de preenchimento).
- Preencha a planilha e envie no campo de upload (**.xlsx** ou **.csv**). A data de nascimento aceita `DD/MM/AAAA` ou `AAAA-MM-DD`; a data de ingresso aceita `DD/MM/AAAA`, `AAAA-MM-DD` ou apenas o ano `AAAA` (interpretado como 1º de janeiro daquele ano). O campo `cargo` aceita `Coroinha`, `Cerimoniário(a)`, `Coordenador(a)` ou `Coordenador(a) Geral`. Campos opcionais em branco usam os padrões do cadastro (`Intermediário`, `Todos os dias`, `Não informada`, data de ingresso vazia, `Coroinha`).
- Antes de cadastrar, o app mostra a **Prévia dos dados lidos** com a situação de cada linha. São **ignorados automaticamente**: nomes vazios, nomes já cadastrados (comparação sem diferenciar maiúsculas, acentos ou espaços extras), nomes repetidos na própria planilha e linhas com data de nascimento, data de ingresso, nível de experiência, tamanho de túnica ou cargo inválidos.
- Clique em **✅ Confirmar Importação** para cadastrar todos os coroinhas válidos no banco (Supabase ou SQLite local). Cada novo coroinha recebe um **avatar padrão com as iniciais**, salvo no bucket `fotos` do Supabase (ou em `fotos_coroinhas/` no modo local).

## 🕯️ Tempo Litúrgico e Missa Solene

- Ao escolher a **Data da Missa** na aba **📅 Montar Escala & WhatsApp**, o app calcula a Páscoa do ano e mostra um selo colorido com o Tempo Litúrgico:
  - **Quaresma** (Quarta-feira de Cinzas até Sábado Santo) e **Advento** (4 domingos antes do Natal) → **Roxo**.
  - **Tempo Pascal** (Páscoa até Pentecostes) e **Tempo do Natal** (25/12 até o Batismo do Senhor) → **Branco/Dourado**.
  - **Domingo de Ramos**, **Sexta-feira Santa**, **Pentecostes** e **Festa de São Sebastião (20/01)** → **Vermelho**.
  - Demais datas → **Verde** (Tempo Comum).
- O fundo correspondente à cor litúrgica é sugerido e selecionado automaticamente (você ainda pode trocar manualmente na galeria). Se a data mudar para outro Tempo Litúrgico, a sugestão é atualizada.
- Em **Tipo de Celebração**, escolha:
  - **Missa Comum (9 funções)** — Procissão, Cruciferário, Microfone, Librífero, Intenções, Ceruferários (Entrada / Evangelho), Credência, Portador da comunhão e Ofertório.
  - **Missa Solene / Festa do Padroeiro (15 funções)** — libera também **Turiferário**, **Naveteiro**, **2º Librífero**, **Báculo**, **Mitra** e **Cerimoniário**.
- Na Missa Solene, o card em PNG ajusta automaticamente o espaçamento vertical e o tamanho da fonte para as 15 funções caberem inteiras na imagem 1080×1080, e o texto do WhatsApp também lista as funções extras.
- **Somente funções com coroinhas escalados aparecem no convite**: funções deixadas vazias (sem ninguém selecionado) são omitidas automaticamente tanto do card em PNG quanto da mensagem pronta para o WhatsApp, e as que ficam são reorganizadas com melhor aproveitamento do espaço.
- **Nomes abreviados na escala**: o card em PNG, a mensagem do WhatsApp e o PDF da escala mensal mostram o **primeiro nome + segundo nome + último sobrenome** (ex.: `Amanda Maria Nuscitelli Gaça` → `Amanda Maria Gaça`; `Gabriele Moreira Santos da Silva` → `Gabriele Moreira da Silva`; `Ana Luiza Leal Kotchi` → `Ana Luiza Kotchi`). Nomes com até três palavras aparecem completos; partículas como `da`, `das` e `de` são mantidas junto ao nome seguinte (`José da Silva`, `Maria das Graças Oliveira`). Se duas pessoas diferentes ficarem com a mesma abreviação, as duas aparecem com o nome completo na escala. O cadastro, o banco, a chamada, o ranking e o certificado continuam usando o nome completo.
- **Nível de experiência e tempo de pastoral na escolha**: na lista de seleção de cada função aparecem o total de vezes que o coroinha já serviu, o nível (ex.: `Ana Clara (0x) · 🌱 Iniciante`, `Bruno Souza (0x) · ✨ Intermediário`, `Carla Dias (0x) · ⭐ Experiente`) e, quando a data de ingresso está cadastrada, o tempo de pastoral e o selo automático (`⛪ 5 anos e 2 meses na pastoral`, `🆕 Novato`, `🎖️ Veterano (3+ anos)` ou `👑 Veterano Ouro (5+ anos)`), facilitando escolher a função adequada.

## ⏳ Tempo de Pastoral (Data de Ingresso / Investidura)

- No cadastro de um novo coroinha e no formulário **✏️ Editar** existe o campo opcional **📅 Data de Ingresso / Investidura na Pastoral**: digite a data completa (`DD/MM/AAAA`), no formato `AAAA-MM-DD` ou apenas o ano (`AAAA`, interpretado como 1º de janeiro daquele ano); também pode ficar vazio. Na edição, a opção **Limpar data de ingresso** remove a data quando marcada.
- O tempo de pastoral é calculado automaticamente até hoje (ex.: `5 anos e 2 meses`, `3 meses`, `menos de 1 mês`) e aparece na tela de **Cards** e na **Lista** ao lado da idade (`⛪ 5 anos e 2 meses na pastoral`), além dos rótulos de seleção na aba **Montar Escala & WhatsApp**.
- **Selos automáticos** exibidos nos cards, na lista e nos rótulos da escala:
  - menos de **6 meses** → `🆕 Novato`;
  - de **3 a 4 anos** (36 a 59 meses) → `🎖️ Veterano (3+ anos)`;
  - **5 anos ou mais** (60+ meses) → `👑 Veterano Ouro (5+ anos)`.
- Na barra de busca de **Coroinhas cadastrados** há o **filtro rápido**: `Todos`, `🆕 Novatos (< 6 meses)`, `🎖️ Veteranos (3+ anos)`, `🕯️ Cerimoniários` e `👔 Coordenadores`, que pode ser combinado com a busca por nome/responsável e com os modos **Cards** ou **Lista**.
- Na seção **📜 Gerar Certificado** (aba **🏆 Ranking & Performance**), quando o coroinha tem data de ingresso cadastrada, o PDF inclui a frase de dedicação (ex.: *“servindo fielmente há 5 anos e 2 meses nesta comunidade,”*).
- A data também é importada pela planilha (`data_ingresso`), sai no backup em Excel (coluna **Data de Ingresso**) e é gravada na coluna `data_ingresso` do banco (no Supabase, rode **`supabase_migration_v6.sql`** se o projeto for antigo).

## 🎖️ Função / Cargo na Pastoral (Coroinhas, Cerimoniários e Coordenadores)

- No cadastro de um novo integrante e no formulário **✏️ Editar** existe o seletor **🎖️ Função na Pastoral / Cargo** com as opções `Coroinha` (padrão), `Cerimoniário(a)`, `Coordenador(a)` e `Coordenador(a) Geral`. A coluna `cargo` é gravada no banco (no Supabase, rode **`supabase_migration_v7.sql`** se o projeto for antigo); cadastros antigos continuam como `Coroinha` sem perder dados.
- Nos **Cards** e na **Lista**, cerimoniários e coordenadores recebem selo destacado (`🕯️ Cerimoniário(a)` em bordô/dourado, `👔 Coordenador(a)` ou `👑 Coordenador(a) Geral`). O contador do topo de **Coroinhas cadastrados** mostra separadamente `X coroinha(s) • Y cerimoniário(s) • Z coordenador(es)` e o filtro rápido tem as opções **`🕯️ Cerimoniários`** e **`👔 Coordenadores`**.
- **Montagem da Escala**: por padrão, coordenadores **não entram no sorteio automático** (`🪄 Sugerir Escala Automaticamente`), **nem nas listas das funções litúrgicas** (Missa Única e Escala do Mês Inteiro). Para incluí-los nas funções, marque a caixinha **Incluir coordenadores nas funções**. Em **Responsáveis da Equipe** (Missa Única), o campo virou um `multiselect` com os nomes dos coordenadores cadastrados como opções — é possível selecionar vários e também digitar outros nomes.
- **Cerimoniário(a)**: participa normalmente das escalas e do sorteio automático, com **prioridade máxima** para assumir funções de liderança e responsabilidade (**Cerimoniário**, **Missal**, **Turíbulo** e **Portador da comunhão**), mesmo que tenha servido mais vezes; nas **Missas Solenes** também atua como **mentor(a)**, tendo prioridade nas funções extras da celebração.
- **Ranking & Performance**: o pódio, o gráfico e a tabela de assiduidade exibem **coroinhas e cerimoniários**; coordenadores não competem na taxa de assiduidade. Todos continuam disponíveis no seletor de **📜 Gerar Certificado** (com texto adaptado ao **serviço de coordenação** ou ao cargo de **Cerimoniário(a)** no PDF e no ZIP) e nos **Aniversariantes do Mês**.
- A função/cargo também é lida na **importação por planilha** (coluna `cargo` ou cabeçalhos como `funcao`/`funcao_na_pastoral`), sai no **backup em Excel** (coluna **Cargo**) e é exportada no modelo `.xlsx`.

## 🌟 Equipe Destaque do Mês (Pôster)

- Na aba **🏆 Ranking & Certificados**, a seção **🌟 Gerar Pôster: Destaques do Mês** gera uma imagem **1080×1080** pronta para o **WhatsApp** ou para o **mural** da igreja.
- Escolha o **Mês**, o **Ano** e um dos **3 fundos elegantes**: **Bordô & Ouro**, **Azul Mariano & Ouro** ou **Dourado & Marfim**.
- O botão **🪄 Sugerir Top 5 do Mês** pré-seleciona até 5 coroinhas/cerimoniários ativos com melhor desempenho, combinando **missas servidas**, **substituições feitas**, **presença em reuniões/ensaios** e **pontos do quiz**; você pode adicionar ou remover pessoas livremente no `multiselect` (de **1 a 6** destaques).
- Para cada pessoa selecionada, escolha o **título/categoria** que aparece na faixa dourada abaixo da foto (*Assiduidade*, *Anjo da Guarda*, *Formação & Quiz*, *Zelo Litúrgico*, *Exemplo de Fé*, *Alegria no Altar* ou um título personalizado).
- O pôster traz o cabeçalho **PASTORAL DOS COROINHAS • CAPELA SÃO SEBASTIÃO**, o título **DESTAQUES DE [MÊS/ANO]** em dourado, **grade dinâmica** de fotos/avatares circulares com **borda dupla dourada** e enquadramento focado no rosto (3 em cima e 2 ou 3 embaixo, ajustando o tamanho dos círculos conforme a quantidade), o **primeiro nome, segundo nome e último sobrenome** de cada um, a **faixa dourada com a categoria** e o rodapé *"Parabéns pelo exemplo, alegria e fidelidade no serviço ao altar!"*.
- A **pré-visualização** aparece ao lado dos controles; use **📥 Baixar Pôster PNG (WhatsApp / Mural)** para salvar o arquivo e copie a **mensagem pronta** exibida abaixo para parabenizar toda a equipe no grupo dos pais.

## 🧠 Disponibilidade e Sugestão Automática de Escala

- No **Cadastro de Coroinhas**, cada coroinha recebe etiquetas visuais no card, como `⭐ Experiente`, `🌱 Iniciante`, `📆 Apenas Domingos`, `✈️ Indisponível até DD/MM` e os selos de tempo de pastoral (`🆕 Novato`, `🎖️ Veterano (3+ anos)`, `👑 Veterano Ouro (5+ anos)`).
- O campo **Em viagem / Indisponível até** é uma data opcional; no cadastro e na edição há a opção **Limpar data (estou disponível)** para remover a indisponibilidade.
- Na aba **📅 Montar Escala & WhatsApp**, ao escolher a **Data da Missa**, o app verifica:
  - `indisponivel_ate >= data_missa` (em viagem até essa data, inclusive);
  - restrição de dia da semana incompatível (ex.: `Apenas Domingos` numa missa de sábado).
- Coroinhas indisponíveis ficam **ocultos por padrão** nas funções; marque **Mostrar indisponíveis mesmo assim** para exibi-los e forçar a escolha (o app avisa quando um indisponível for escalado).
- Se um coroinha **Iniciante** ficar **sozinho** em uma função complexa (**Librífero**, **Turiferário** ou **Cerimoniário**), aparece um **alerta amarelo** sugerindo trocar por alguém Intermediário/Experiente ou adicionar outro coroinha.
- O botão **🪄 Sugerir Escala Automaticamente** preenche as funções (9 na Missa Comum ou 15 na Missa Solene) com os coroinhas **disponíveis que menos serviram** (por padrão, **excluindo coordenadores**; marque **Incluir coordenadores nas funções** para permiti-los), **sem repetir a mesma pessoa** em duas funções da mesma missa e garantindo que **Librífero**, **Turiferário** e **Cerimoniário** recebam apenas coroinhas **Intermediário ou Experiente**. Quem tem cargo **🕯️ Cerimoniário(a)** tem prioridade máxima nas funções de liderança (**Cerimoniário**, **Missal**, **Turíbulo** e **Portador da comunhão**) e atua como mentor(a) nas Missas Solenes. Nas funções com vários coroinhas, **Ceruferários (Entrada / Evangelho)** recebe **4 coroinhas** e **Ofertório** recebe **3** (as demais continuam com 1). Os coroinhas **Iniciantes** são colocados **sempre primeiro nos Ceruferários e no Ofertório**; só quando sobram Iniciantes além dessas vagas eles completam outras funções simples (nunca as complexas). Se faltar gente disponível/qualificada, o app informa quais funções ficaram sem sugestão.

## 🗓️ Escala do Mês Inteiro

Na aba **📅 Montar Escala & WhatsApp**, a sub-aba **🗓️ Escala do Mês Inteiro** monta a escala de todas as missas do mês de uma só vez:

- Escolha o **Mês**, o **Ano**, os **Dias da Semana das Missas** (ex.: apenas `Domingo`, ou `Sábado` e `Domingo`) e a **Capela** (padrão `Capela São Sebastião`).
- Clique em **🪄 Gerar Escala de Todo o Mês**: o app lista todas as datas do mês nos dias escolhidos e preenche as **9 funções** de cada missa com os coroinhas **ativos** (por padrão, **excluindo coordenadores**; marque **Incluir coordenadores nas funções** para permiti-los) — **Ceruferários (Entrada / Evangelho)** com **4 coroinhas** e **Ofertório** com **3** (as demais com 1) — respeitando:
  - restrições de dia da semana e **em viagem / indisponível até** (inclusive), com as mesmas regras da aba de disponibilidade;
  - experiência: **Iniciante** nunca fica em função complexa (**Librífero**, **Turiferário**, **Cerimoniário**), que são preenchidas primeiro por quem é Intermediário/Experiente, e os **Iniciantes** são colocados **sempre primeiro nos Ceruferários e no Ofertório** (se sobrarem além dessas vagas, completam outras funções simples);
  - cargo: **🕯️ Cerimoniário(a)** participa normalmente e tem prioridade máxima nas funções de liderança (**Librífero/Missal**, **Turiferário/Turíbulo** e **Portador da comunhão**);
  - prioridade dos Iniciantes: os coroinhas de nível **Iniciante** ocupam as vagas de **Ceruferários (Entrada / Evangelho)** e **Ofertório** antes dos demais níveis (respeitando o rodízio entre eles); só vão para outras funções simples quando há mais Iniciantes do que vagas nessas duas funções, e nunca para funções complexas;
  - rodízio: evita repetir a mesma pessoa em **fins de semana consecutivos** (sábado e domingo do mesmo fim de semana contam juntos) e distribui quem serviu menos vezes no histórico e no próprio mês; se faltar gente disponível, a repetição é usada apenas como última opção e o app mostra os avisos.
- A tabela gerada fica **editável** (`Data`, `Dia` e as 9 funções): troque qualquer coroinha ou escolha `—` para deixar uma função vazia; em **Ceruferários** e **Ofertório**, separe vários nomes com ` / ` (ex.: `Ana / Bia / Caio / Duda`). O app valida cada nome da célula e mostra alertas (pessoa repetida na mesma missa, Iniciante em função complexa, indisponível/inativo, fim de semana consecutivo, nome não cadastrado).
- **💾 Salvar Todas as Escalas do Mês no Banco** grava cada missa do mês de uma vez (elas aparecem na aba **✅ Chamada / Presença**); datas que já têm escala salva para a mesma capela são ignoradas para evitar duplicidade.
- **📄 Baixar Tabela Mensal em PDF (Mural / WhatsApp)** gera um PDF **A4 paisagem** com a tabela completa do mês (data, dia da semana e as 9 funções por missa), com cabeçalho da capela, tema de cores litúrgico, paginação e fonte com acentos — pronto para imprimir no mural ou enviar no grupo do WhatsApp.

## ✨ Escala & WhatsApp: horário, exceções, edição, calendário e avisos

- **Horário e observações da missa**: na **Missa Única** informe o horário (ex.: `19:30`) e observações (ex.: *Chegar 20 min antes*). Eles são salvos no banco (`escalas.horario`, `escalas.observacoes`, `escalas.tipo_celebracao`), aparecem no card PNG, no PDF mensal e nas mensagens do WhatsApp. Na **Escala do Mês Inteiro** dá para definir um **horário padrão** para todas as missas e ajustar por exceção.
- **Exceções do mês**: na aba do mês, a tabela **Exceções do mês** aceita datas específicas para **Missa Solene (15 funções)**, **Sem missa (cancelada)**, **Horário diferente** ou **Celebração extra** (por exemplo, uma missa em outro dia da semana), com horário e observações próprios.
- **Editar escala salva sem duplicar**: na **Missa Única**, escolha uma escala já salva em **Carregar escala salva** para editar; ao salvar uma escala da mesma data/capela, o app pergunta se deseja **Atualizar** a existente em vez de criar outra.
- **Rodízio mais justo**: a sugestão automática (Missa Única e Mês Inteiro) considera a **função específica** e quem serviu nos **últimos 30/60 dias**, além do total histórico, e mostra alertas quando alguém fica em **duas missas no mesmo dia** ou em **fins de semana consecutivos**.
- **Calendário (.ics)**: baixe a escala da missa ou o mês inteiro em `.ics` para importar no **Google Calendar** ou **Apple Calendar** (com alarme de 1 hora antes quando há horário; dia inteiro quando não há).
- **Copiar mensagem**: além do botão do WhatsApp, há **📋 Copiar mensagem** (escala da missa e resumo do mês) para colar em qualquer conversa ou grupo.
- **Card individual para os pais**: na lista **📲 Avisar Pais Individualmente**, gere um **PNG 1080×1080** por coroinha com nome, foto/avatar circular, função, data, horário e capela para enviar no WhatsApp.
- **Aviso mensal consolidado**: no fim da **Escala do Mês Inteiro**, cada coroinha aparece com todas as suas datas e funções do mês e o botão **📲 Avisar no WhatsApp** (uma única mensagem para os pais), com opção de gerar também os cards individuais do mês.
- **Integração com o Álbum**: tanto no aviso individual quanto no mensal é possível incluir o **link do Portal Público daquele coroinha** (gerado com token em `portal_links`; requer a migração v9) para os pais verem o álbum de figurinhas.

## 📲 Aviso Individual aos Pais e Cartão de Aniversariantes

### Avisar os pais pelo WhatsApp com 1 clique
- Na aba **📅 Montar Escala & WhatsApp**, logo abaixo da pré-visualização e do texto da escala, aparece a seção **📲 Avisar Pais Individualmente**.
- Para cada coroinha escalado, a lista mostra o **nome**, a **função** e o **nome do pai/mãe** (além do telefone cadastrado) e o botão **📲 Avisar no WhatsApp**.
- O botão abre `https://wa.me/55...` (telefone limpo, só dígitos, com DDI 55 quando necessário) já com a mensagem pronta:
  > Olá [Nome do Pai/Mãe]! A paz de Cristo e o amor de Maria 🙏. O(a) [Nome do Coroinha] está escalado(a) para servir na [Capela] no dia [DD/MM] ([Dia da Semana]) na função de [Função]. Podemos confirmar a presença?
- A mesma lista aparece na aba **✅ Chamada / Presença** ao selecionar uma escala salva.
- Se o coroinha não tiver telefone cadastrado, o app avisa e não gera link quebrado.

### Aniversariantes do mês e cartão de parabéns
- No topo da tela inicial, o banner **🎂 Aniversariantes de [mês]** lista os coroinhas que fazem aniversário no mês atual, ordenados pelo dia; quem faz aniversário na semana atual ganha o destaque **🎉** e a etiqueta **esta semana**.
- O botão **🎂 Gerar Cartão de Parabéns** ao lado de cada aniversariante usa o Pillow para montar uma arte festiva **1080×1080** com:
  - foto do coroinha (ou avatar com as iniciais) em destaque circular no centro;
  - nome e data de aniversário;
  - a frase: *“Feliz Aniversário! Que São Tarcísio e São Sebastião abençoem sempre a sua vida e o seu serviço ao altar!”*
- Depois de gerar, aparecem a pré-visualização, o botão **⬇️ Baixar Cartão PNG** e o botão **📲 Enviar no WhatsApp** (abre a conversa do responsável ou o compartilhamento do WhatsApp com a mensagem de parabéns pronta; basta anexar o PNG baixado).

## 🏅 Medalhas e Conquistas

As medalhas são calculadas automaticamente a partir do desempenho de cada coroinha no ranking (funcionam igual no Supabase e no SQLite local) e aparecem no pódio, na tabela do **Ranking & Performance** e nos cards do **Cadastro de Coroinhas**:

| Medalha | Como conquistar |
|---|---|
| 🏅 **10 Missas Servidas** | Servir em pelo menos **10 missas** (`serviu >= 10`). |
| 🏆 **25 Missas Servidas** | Servir em pelo menos **25 missas** (`serviu >= 25`) — cumulativa com a de 10. |
| 🔥 **Anjo da Guarda** | Fazer pelo menos **3 substituições** (`substituicoes >= 3`). |
| ⭐ **100% Assíduo** | Ter pelo menos **3 participações** registradas e **nenhuma falta** (`faltas == 0`). |
| 📚 **Coroinha Aplicado** | Participar de pelo menos **3 reuniões de formação ou ensaios** (`presente = 1` em `presencas_reunioes`). |

Na aba **🏆 Ranking & Performance**, o quadro **🏅 Como conquistar as medalhas** mostra esses critérios na tela. Cada pessoa também vê o **progresso da próxima medalha** na tabela e na seção **"Quase lá"** (ex.: *“Faltam 3 missas para 🏆 25 Missas Servidas”*), com barra de progresso e ordenação de quem está mais perto.

## 🏆 Ranking & Performance

- **Período do ranking**: seletor no topo com **Todo o período**, **Este mês**, **Este ano** ou **Personalizado** (datas inicial/final). O filtro vale para o pódio, líderes por categoria, gráfico, tabela, evolução mensal e exportações; as missas e reuniões/ensaios entram pelo filtro de datas no SQLite e no Supabase. **Medalhas e próxima medalha** continuam sendo calculadas sobre o **histórico completo**, e os **certificados** (individual e ZIP) também usam sempre o total histórico, mesmo com um período filtrado. O antigo toggle **"Mostrar apenas coroinhas ativos"** virou **"Mostrar apenas coroinhas e cerimoniários ativos"**.
- **Pódio**: exibe **taxa de assiduidade** e **medalha principal** (ou a próxima medalha) de cada colocado, além das medalhas conquistadas.
- **Líderes por categoria**: cartões com o primeiro lugar em **mais missas servidas**, **mais substituições**, **mais presenças em reuniões/ensaios**, **mais pontos no Quiz** e **melhor assiduidade** (esta exige pelo menos uma participação registrada).
- **Gráfico**: alterna entre **Top 10** e **Todos**, destaca o pódio com barras em **ouro, prata e bronze**, mostra a **linha tracejada da média** de missas do ranking e a legenda de quantos participantes estão visíveis.
- **Tabela**: colunas de missas servidas, substituições, faltas, assiduidade, **reuniões/ensaios** e pontos do Quiz; busca por nome (ignora acentos), filtro por cargo (**Todos**, **Coroinhas**, **Cerimoniários**), ordenação por qualquer uma dessas colunas (crescente ou decrescente) e barra de progresso da próxima medalha em cada linha.
- **Evolução mensal**: mini-gráfico de linha (missas servidas e faltas nos últimos 6 ou 12 meses), filtro por pessoa ou todos juntos, cartões com **meses seguidos servindo**, **missas no mês atual**, **comparação percentual com o mês anterior** e frase de tendência (subiu/caiu/manteve).
- **Exportar e compartilhar**: download da tabela filtrada/ordenada em **CSV** (separador `;`, UTF-8 com BOM para o Excel) e **PDF A4 paisagem** (mantendo a **posição original** no ranking de cada pessoa), botão **🖼️ Gerar pôster do pódio** (imagem **1080×1350** com 1º/2º/3º lugares, média geral de todos os participantes e demais colocados até o 10º, em 3 fundos) e **mensagem pronta** para o grupo dos pais no WhatsApp (apenas quem tem missas servidas).
- **Destaques do Mês**: a sugestão **🪄 Sugerir Top 5 do Mês** e o pôster agora usam de fato as métricas do **mês/ano selecionados** (missas, substituições e reuniões daquele período), e não mais o ranking acumulado; os pontos do Quiz continuam sendo o total do cadastro.

## 📖 Formação & Quiz

A aba **📖 Formação & Quiz** tem três sub-abas internas (nessa ordem), logo abaixo do subtítulo:

1. **📒 Álbum de 20 Figurinhas & Passaporte**:
   - Seletor do coroinha/cerimoniário (coordenadores ficam fora) com a barra **`X de 20 figurinhas conquistadas`** e a grade **5×4** das 20 figurinhas (desbloqueadas coloridas; bloqueadas em sépia com selo do que falta, ex.: *"Faltam 2 missas"*). No celular, a grade se adapta a **3 colunas** sem largura mínima fixa (sem rolagem horizontal).
   - Progresso automático por missas servidas, substituições, reuniões/ensaios e pontos no quiz; a figurinha nº 20 (**Jesus Cristo Rei**) libera ao completar as 19 anteriores.
   - Botões **📲 Baixar Imagem do Álbum (WhatsApp) — 1080×1350**, **💬 Enviar no WhatsApp dos Pais** (abre a conversa com a mensagem pronta; usa o telefone cadastrado ou o compartilhamento geral do WhatsApp) e **🖨️ Imprimir Passaporte PDF (A4 — 4 cartões por folha)**, além da mensagem pronta e do expander para imprimir o passaporte de todos os coroinhas ativos.
   - **📊 Painel de progresso do Álbum (coordenação)**: mostra todos os coroinhas/cerimoniários ativos com as figurinhas conquistadas e o percentual, quem está parado na próxima figurinha (e quanto falta), o **total coletivo da pastoral** e os botões **📥 Exportar Painel em CSV** e **🖨️ Exportar Painel em PDF**.
   - **Portal Público do Coroinha com link seguro**: o endereço agora usa um **token aleatório e opaco** (`?portal=album&token=<token>`), sem expor o ID sequencial do cadastro. A coordenação pode clicar em **🔄 Gerar novo link** a qualquer momento — o link anterior é invalidado e um novo token é criado. O portal abre sem senha e usa as mesmas três sub-abas de Formação & Quiz, mostrando apenas o álbum e o progresso daquele coroinha (o Quiz e o progresso do Guia ficam restritos ao próprio coroinha do link), sem dados privados.
2. **❓ Quiz dos Coroinhas**: o coroinha escolhe o seu nome e o **nível** no topo — **🎲 Todos os níveis**, **🌱 Primeiros Passos**, **📖 Formação Litúrgica** ou **🔥 Desafio dos Veteranos / Cerimoniários** — e joga uma rodada de **5 perguntas** sorteadas entre as **82 perguntas** litúrgicas do banco `quiz_data.py` (as alternativas também são embaralhadas a cada rodada). A cada resposta o app mostra se acertou, qual era a alternativa certa e uma explicação; no final aparece a nota, a revisão da rodada e os botões **🔁 Jogar Novamente** e **🔁 Refazer só as erradas**.
   - **Pontuação mais justa e histórica**: cada tentativa é guardada na tabela `quiz_tentativas` (data, nível, acertos, total, erros e pontos creditados) e os acertos valem **+1 ponto até o limite de 10 pontos por dia** por coroinha. O checkbox **🧪 Praticar sem valer pontos** registra a rodada no histórico e nas estatísticas sem alterar o placar. Os pontos creditados continuam somando na coluna `pontos_quiz` do cadastro (SQLite local ou Supabase — no Supabase, rode `supabase_migration_v9.sql` se o projeto for antigo).
   - **Histórico, evolução e erros**: no topo/rodapé do Quiz aparecem as estatísticas do coroinha e da turma — total de tentativas, média de acertos, melhor resultado, gráfico de evolução, taxa de acerto por nível, histórico detalhado das rodadas e as **perguntas que mais geram erros**. Em cada erro (na revisão da rodada ou na lista de mais erradas) há o botão **📖 Estudar no Guia**, que abre o Guia de Formação já destacando o item que explica aquela pergunta.
   - O nível **🔥 Desafio dos Veteranos / Cerimoniários** (35 perguntas) cobre termos específicos como **Teca, Cibório, Lavabo, Lecionário, Evangeliário, Missal Romano, Pedra D'Ara, Amito, Vasos dos Santos Óleos e Faldistório**, além de detalhes das vestes, dos livros e das partes da Santa Missa.
   - Na tabela da aba **🏆 Ranking & Performance**, os pontos aparecem na coluna **🎯 Pontos Quiz (bônus)**. Eles são apenas um bônus visível: **não alteram** o total oficial de missas servidas, a taxa de assiduidade, as medalhas nem a ordem do ranking.
3. **📖 Guia de Formação Litúrgica**: organizado em **6 categorias** com cartões ilustrados (foto em `guia_imagens/` — 33 imagens 600×400 px — para os objetos, utensílios, vestes e espaços; ícone nas partes da Missa e nas cores; nome, explicação e, nas cores, amostra visual):
   - **📥 Materiais de estudo para imprimir/compartilhar**: **📄 Baixar Guia Resumido (PDF)** com as 6 categorias e os 45 itens, e **📝 Baixar Modo Estudo — 82 perguntas e respostas (PDF)** com alternativas, resposta correta e explicação para estudar em casa.
   - **🔍 Busca e filtro**: campo de busca que ignora acentos e maiúsculas (ex.: *calice*, *credencia*) e seletor de categoria para mostrar apenas um grupo de itens.
   - **✅ Progresso de estudo dos 45 itens**: barra de progresso com itens já estudados, para revisar e percentual, por coroinha ou geral da coordenação; cada item tem os botões **✅ Já estudei** e **🔁 Quero revisar** (salvos na tabela `guia_progresso`, com borda/etiqueta visual no cartão). O destaque vindo do Quiz abre o item correspondente no topo do Guia.
   - **🎯 Mini-quiz por categoria**: botão **Testar esta categoria** sorteia de 1 a 3 perguntas rápidas daquela categoria do Guia, com correção e explicações.
   - **1. Utensílios para a Eucaristia (9 itens)**: Cálice, Patena, Âmbula, Cibório, Teca, Hóstia, Galhetas, Corporal/Sanguíneo/Pala e Ostensório (Custódia).
   - **2. Objetos de Incensação, Purificação e Ritos (8 itens)**: Turíbulo, Naveta, Lavabo (com Manustérgio), Caldeirinha e Asperges, Sineta/Carrilhão, Crucifixo/Cruz Processional, Velas e Castiçais e Vasos dos Santos Óleos.
   - **3. Vestes Litúrgicas e Paramentos (7 itens)**: Alva ou Túnica, Batina e Sobrepeliz, Amito, Cíngulo, Estola, Casula e Dalmática.
   - **4. Mobiliário, Livros e Espaços da Igreja (9 itens)**: Altar e Pedra D'Ara, Credência, Ambão, Lecionário (Semanal, Dominical e Santoral), Evangeliário, Missal Romano, Sacrário (Tabernáculo), Faldistório e Presbitério e Sacristia.
   - **5. Partes da Santa Missa e Gestos do Coroinha**: passo a passo prático dos Ritos Iniciais, Liturgia da Palavra, Ofertório, Consagração, Comunhão e Ritos Finais.
   - **6. Cores Litúrgicas (6 cores)**: **Verde** (Tempo Comum), **Roxo** (Advento e Quaresma), **Branco/Dourado** (Natal, Páscoa e festas), **Vermelho** (Paixão, Pentecostes e mártires), **Rosa** (Gaudete e Laetare) e **Preto** (Sexta-feira Santa e exéquias).

## ✅ Chamada das Missas

A chamada das missas fica na aba **✅ Chamada / Presença**, na sub-aba **Chamada das Missas**:

- **Filtros**: no topo, selecione a **capela**, o **período** das missas (*Todo o período*, *Este mês*, *Este ano* ou *Personalizado* com datas) e ligue **Somente chamadas pendentes** para esconder as escalas cuja chamada já foi realizada.
- **Seletor de escalas**: cada opção mostra data, dia da semana, capela, resumo (`X presentes, Y faltas, Z substituições`) e o status **✅ Chamada realizada** ou **⏳ Chamada pendente**. A escala escolhida aparece no título com um selo de status.
- **Ações da chamada**:
  - **✅ Marcar todos como Presentes**: marca como Presente quem ainda está pendente ou faltou, preservando as substituições já registradas.
  - **🧹 Limpar marcações**: pede confirmação e reabre a chamada — desfaz substituições, volta todos para Presente e deixa a chamada como pendente.
  - **✅ Marcar chamada realizada / ↩️ Reabrir chamada (pendente)**: carimba ou reabre a chamada sem apagar as presenças já marcadas.
- **Chamada individual**: ao marcar **Presente**, **Faltou** ou **Substituição**, a alteração é salva na hora e marca automaticamente a chamada como realizada. Em **Substituição**, escolha o substituto entre os coroinhas ativos **não escalados na mesma missa** e confirme; a vaga passa a mostrar **"Fulano substituiu Beltrano"** e o botão **↩️ Desfazer substituição** devolve a vaga ao coroinha original, restaurando a escala.
- **Exportar / imprimir**: **📄 Baixar folha de chamada (PDF)** (A4 pronta para imprimir; sai em branco com `[ ] Presente [ ] Faltou` quando a chamada está pendente e sem marcações) e **📥 Exportar chamada (CSV)** (separador `;`, UTF-8 com BOM para abrir no Excel).
- A lista **📲 Avisar Pais Individualmente** continua disponível logo abaixo dos cartões de ação.
- No modo local (SQLite), as colunas novas são adicionadas automaticamente ao abrir o app. No Supabase, rode **`supabase_migration_v8.sql`** se o projeto for antigo.

## 📋 Reuniões de Formação e Ensaios

A chamada de reuniões fica na aba **✅ Chamada / Presença**, na sub-aba **📋 Chamada de Reuniões / Ensaios**:

- No formulário **➕ Nova Reunião / Ensaio**, escolha a **Data da reunião**, informe o **Tema** (ex.: *Ensaio Festa de São Sebastião*, *Formação Mensal*), uma **Observação** opcional e marque nas **caixas de seleção** os coroinhas que compareceram.
- **Busca e organização**: há um campo **🔍 Buscar coroinha pelo nome**; os coroinhas **ativos** aparecem primeiro e os **inativos** em seção separada. Os botões **✅ Marcar todos presentes** e **⬜ Desmarcar todos** respeitam a busca exibida.
- **Editar reunião**: em qualquer encontro do histórico, clique em **✏️ Editar reunião** para carregar data, tema, observações e presenças no formulário; altere e clique em **💾 Salvar alterações** (ou **Cancelar edição**). A atualização substitui as presenças do encontro sem criar duplicatas.
- Clique em **💾 Salvar Reunião / Ensaio**: a reunião é gravada na tabela `reunioes` e cada coroinha marcado é registrado em `presencas_reunioes` com `presente = 1`.
- O histórico **📜 Reuniões e Ensaios Registrados** lista os encontros mais recentes primeiro, com **filtro por período** e **busca** (tema, observação ou data), e cada expander mostra:
  - resumo com **presentes**, **ausentes** (coroinhas ativos não marcados) e **% de presença**;
  - nomes dos presentes e dos ausentes;
  - botões **✏️ Editar reunião** e **🗑️ Excluir reunião** (com confirmação);
  - **📤 Exportar lista ou enviar convite aos pais**: download da lista em **CSV** e **PDF A4** (presentes e ausentes, com espaço para assinatura) e **convite/lembrete pelo WhatsApp** — mensagem pronta para o grupo dos pais e links individuais para os responsáveis que têm telefone cadastrado, com data, tema e observações.
- **Frequência por Pessoa**: painel com o histórico completo de reuniões/ensaios, total frequentado, total registrado, percentual de presença e quanto falta (ou se já conquistou) para a medalha **📚 Coroinha Aplicado** (meta de 3 participações).
- Cada coroinha que comparecer a **3 ou mais reuniões/ensaios** conquista automaticamente a medalha **📚 Coroinha Aplicado**, que aparece no card do perfil (aba **👦👧 Cadastro de Coroinhas**), na tabela e no pódio do **🏆 Ranking & Performance** e no **📜 Certificado em PDF**. As reuniões **não alteram** o total oficial de missas servidas.
- No Supabase, se o projeto for antigo, rode **`supabase_migration_v5.sql`** para criar as tabelas `reunioes` e `presencas_reunioes`.

## ⛪ Sacristia & Caixa

A aba **⛪ Sacristia & Caixa** é a área interna dos coordenadores para cuidar das vestes e do dinheiro da pastoral. Ela tem duas sub-abas:

### 👕 Controle de Vestes (Túnicas e Sobrepelizes)
- **Tamanhos por Coroinha**: resumos separados de **Túnicas** e **Sobrepelizes** mostram quantos coroinhas ativos usam cada tamanho (`PP`, `P`, `M`, `G`, `GG`, `Própria` e `Não informada`). Em cada card há dois seletores independentes — **Tamanho da túnica** (`tamanho_tunica`) e **Tamanho da sobrepeliz** (`tamanho_sobrepeliz`) — salvos automaticamente ao escolher.
- **Estoque por Tamanho**: informe o estoque físico por tipo e tamanho e quantas unidades estão **em lavagem**. O sistema calcula **em uso** (coroinhas ativos com aquele tamanho), **disponível** (`estoque − em uso − lavagem`) e **faltando**, exibindo alertas quando falta veste para o tamanho cadastrado. `Própria` e `Não informada` não entram na contagem do estoque.
- **Retiradas & Devoluções**: registre retirada ou devolução de túnica/sobrepeliz para qualquer coroinha, com data, tamanho, estado de conservação (`Ótimo`, `Bom`, `Regular` ou `Ruim`) e observações; o histórico fica disponível na mesma sub-aba.
- Na **Escala & WhatsApp** e na **Chamada**, abaixo dos coroinhas da celebração, o app mostra os **tamanhos necessários para separar** (contagem por tipo/tamanho, vestes próprias e quem está sem tamanho cadastrado) e oferece o **🖨️ Baixar Checklist de Vestes (PDF)** com colunas de conferência e assinaturas.
- O backup `.xlsx` inclui os tamanhos cadastrados (túnica e sobrepeliz); o estoque físico e o histórico de retiradas/devoluções ficam no banco (no Supabase, rode `supabase_migration_v11.sql` se o projeto for antigo).

### 💰 Livro-Caixa da Pastoral
- No topo, cartões mostram **Entradas**, **Saídas** e **Saldo** gerais (saldo negativo em vermelho).
- **📒 Movimentos**: filtros por **período** (De/Até, com opção *Ver todo o período*), **tipo**, **categoria** e **busca** (descrição, responsável, categoria, forma de pagamento, comprovante), com cartões de **Entradas/Saídas/Saldo do filtro** e contagem de lançamentos. O formulário **➕ Lançar Movimento** registra data, tipo, valor, descrição, **categoria**, **forma de pagamento**, **campanha/meta**, responsável e **comprovante** (texto/link ou upload PNG/JPG/WEBP/PDF até 8 MB, salvo em `comprovantes_caixa/`, pasta ignorada pelo Git). Cada lançamento pode ser **editado** ou **excluído com confirmação**; toda criação, edição e exclusão guarda **versão anterior e nova** no histórico (`caixa_historico`), consultável por lançamento.
- **🎯 Campanhas & Metas**: crie campanhas com nome, meta em reais, descrição e período opcional, encerre/reative ou exclua (os lançamentos vinculados são mantidos sem campanha). O progresso soma as **entradas** vinculadas, mostrando valor arrecadado, percentual, quanto falta e se a meta foi atingida.
- **🧾 Relatórios**: escolha **ano e mês** para ver **saldo anterior**, **entradas**, **saídas**, **saldo final**, movimentações do mês e **totais por categoria**; baixe o **📄 Relatório Mensal (PDF)** com movimentações, campanhas ativas e campos de assinatura do coordenador e do tesoureiro/conferência, e o **📊 CSV** das movimentações do mês (separador `;`, UTF-8 com BOM e neutralização de fórmulas).
- Os dados ficam em `caixa_pastoral` (SQLite local ou Supabase) e nas tabelas `caixa_historico`, `campanhas`, `estoque_vestes` e `movimentacoes_vestes`; no Supabase, rode `supabase_migration_v11.sql` (ou o `supabase_schema.sql` atualizado).

## 📜 Certificado em PDF

- Na aba **🏆 Ranking & Performance**, na seção **📜 Gerar Certificado**, escolha o **Modelo do certificado** no seletor: **Clássico Litúrgico (Bordô e Dourado)**, **Solene Azul Mariano**, **Festa do Padroeiro (Verde e Ouro)** ou **Festa do Padroeiro Mártir (Vermelho e Ouro)**.
- Logo ao lado aparece a **pré-visualização visual da folha A4 em paisagem** (primeira página do PDF renderizada em PNG com **PyMuPDF**, instalado via `pymupdf` no `requirements.txt`), atualizada automaticamente conforme o coroinha, o modelo, as assinaturas, a logo e a data — antes mesmo de clicar em baixar.
- Escolha o coroinha em **Coroinha do certificado**, preencha opcionalmente **Nome do Pároco** (ex.: *Pe. João Paulo*) e **Nome do(a) Coordenador(a)** (ex.: *Maria de Fátima* ou *Vice-Coordenador(a)*), e selecione a **Data do Certificado** (padrão: hoje; pode ser a data da festa do padroeiro, ex.: *20 de janeiro de 2027*).
- Os textos abaixo das linhas de assinatura no rodapé são: **esquerda — "Pároco"** (ou o nome digitado no campo de Pároco); **centro — "Coordenador Geral da Pastoral"**; **direita — "Coordenador(a) da Pastoral"** (ou o nome digitado no campo de Coordenador(a), como *Vice-Coordenador(a)* ou outro nome personalizado). Quando há um nome digitado, ele aparece em destaque e o cargo fica logo abaixo em letra menor.
- **Logo/brasão da paróquia (opcional):** envie no campo **⛪ Logo / Brasão da Paróquia (Opcional - PNG ou JPG)**. A imagem é convertida para PNG (mantendo transparência) e salva em **`config/logo_paroquia.png`** (pasta ignorada pelo Git), ficando memorizada entre recarregamentos da página. Quando existir uma logo salva, aparece a caixinha **Exibir logo da paróquia no certificado** (marcada por padrão); desmarque para emitir sem a logo. Com a logo ativa aparecem também os controles **Posição da Logo** (*Topo Centralizado (Acima do Título)*, *Canto Superior Esquerdo*, *Canto Superior Direito* ou *Rodapé Centralizado (Acima da Data)*), **Tamanho da Logo (pt)** (de 35 a 140 pt, padrão 75 pt, mantendo a proporção original da imagem) e **Ajuste Fino Vertical (pt)** (de -30 a +30 pt, padrão 0 pt). No topo centralizado, o título **"PASTORAL DOS COROINHAS"** desce dinamicamente conforme a altura da logo para nunca encavalar nas letras — em todos os 4 modelos.
- O PDF é gerado com **ReportLab** em **A4 paisagem**, com borda litúrgica decorada nas cores do modelo, foto circular do coroinha (ou avatar com as iniciais) com **210 pt de diâmetro**, **borda dupla dourada de 4 pt**, centralizada em **x = 75 pt** e verticalmente entre o cabeçalho e o rodapé; o bloco de texto à direita (**"Certificamos que"**, nome, dedicação, selo de missas/serviços e medalhas) fica centralizado em **x = 545 pt** e alinhado ao centro da foto, sem deixar espaço vazio antes da data. O texto adapta o cargo (**Cerimoniário**, coordenação ou coroinha), mostra o nome da **Capela São Sebastião**, o tempo de dedicação à comunidade quando a data de ingresso está cadastrada (ex.: *“servindo fielmente há 5 anos e 2 meses nesta comunidade,”*) e as **medalhas conquistadas** com **brasões vetoriais 256×256 gerados na hora via Pillow** (fundo transparente, aro dourado metálico com borda dupla, campo esmaltado bordô ou azul-celeste e fita litúrgica bordô) e o título de cada medalha centralizado logo abaixo da insígnia: **10** com cruz, **25** com coroa de louros, **Anjo da Guarda** com asas estilizadas e auréola dourada, **100% Assíduo** com escudo e estrela brilhante, e **Coroinha Aplicado** com Missal aberto e cruz dourada. A data por extenso, as linhas de assinatura e, opcionalmente, a logo/brasão completam o certificado. Quando o nome ocupa duas linhas ou há muitas medalhas, o bloco é compactado proporcionalmente para caber sem encostar na data.
- Clique em **📜 Baixar Certificado PDF** para baixar o arquivo individual (`certificado_<nome>.pdf`) ou em **📦 Baixar Todos os Certificados (ZIP)** para gerar, de uma só vez, um `.zip` (`certificados_<modelo>_<AAAAMMDD>.zip`) com os PDFs individuais de **todos os coroinhas ativos** no modelo, data, assinaturas e logo selecionados — ideal para enviar de uma vez para a gráfica imprimir. O ZIP é gerado sob demanda ao clicar (com cache), e nomes duplicados recebem sufixo `_2`, `_3` etc. para não se sobrescreverem.
- Nomes muito longos são ajustados automaticamente para caberem no certificado.

## 🎨 Criador de Avatar de Coroinha

- No **Cadastro de Coroinhas**, tanto no **Novo coroinha** quanto ao clicar em **✏️ Editar** em um card, escolha entre **📷 Enviar Foto Real** ou **🎨 Criar Avatar Personalizado**.
- No modo **📷 Enviar Foto Real**, use a ferramenta interativa de recorte e enquadramento (`streamlit-cropper`):
  - ao enviar uma foto no **Novo coroinha** ou uma **nova foto** na edição, arraste o quadrado de corte e use as alças para dar **zoom no rosto** (proporção 1:1, borda âmbar `#f59e0b`); ao lado aparece a **pré-visualização quadrada final 400 × 400 px em PNG**;
  - na edição, marque **✂️ Ajustar / dar zoom na foto atual** para recortar/aproximar o rosto de uma foto já salva no cadastro (baixada da URL do Supabase ou da pasta local `fotos_coroinhas/`);
  - a foto enquadrada é salva em formato quadrado (JPEG 480 × 480, otimizada) no bucket `fotos` do Supabase ou em `fotos_coroinhas/` no modo local.
- No modo avatar, escolha o **Estilo do avatar**:
  - **🎨 Ilustração Rápida (Instantâneo)**: avatar vetorial desenhado com Pillow, gerado na hora, sem internet, com **pré-visualização em tempo real** dos controles ao lado;
  - **✨ Estilo 3D Animação (Disney/Pixar)**: retrato 3D gerado pela API pública e gratuita do **Pollinations.ai** (`gerar_avatar_3d_ia`, usando `requests`). A imagem só é pedida ao servidor quando você clica em **🪄 Gerar Avatar 3D** — mudar as opções ou recarregar a página não repete a chamada. Se as opções mudarem depois de gerar, o app avisa para clicar novamente; ao salvar sem gerar, ele pede para gerar o avatar 3D (ou usar a Ilustração Rápida).
- Opções disponíveis nos dois estilos:
  - **Estilo / Gênero**: Menino (Coroinha) ou Menina (Cerimoniária/Coroinha);
  - **Tom de pele**: Claro, Médio Claro, Pardo, Moreno ou Negro;
  - **Estilo do cabelo**: Curto, Comprido Liso, Comprido Encaracolado, Cacheado Médio, Com Tranças ou Preso/Coque;
  - **Cor do cabelo**: Preto, Castanho Escuro, Castanho Claro, Loiro ou Ruivo;
  - **Túnica / Vestimenta Litúrgica**: Batina Vermelha com Sobrepeliz Branca, Batina Preta com Sobrepeliz Branca, Túnica Branca com Cordão Dourado, Túnica Branca com Cordão Verde ou Túnica Branca com Cordão Roxo;
  - **Expressão**: Sorriso alegre ou Sorriso sereno;
  - **👓 Usa óculos** e **Adicionar pequena cruz dourada no peito**.
- O avatar rápido é gerado em **PNG 512×512** com fundo circular suave, estilo ilustração infantil limpa e simpática; o avatar 3D é entregue em **512×512** (recortado/redimensionado automaticamente) e convertido em PNG pelo app.
- Ao salvar o cadastro ou a edição, o PNG é enviado diretamente para o bucket público **`fotos`** do Supabase Storage (pasta `coroinha/`, `image/png`) ou, no modo offline, salvo em **`fotos_coroinhas/`**. O caminho/URL fica em `foto_path`, então o avatar aparece automaticamente no pódio e na tabela do ranking, nos cards do cadastro, nos cartões de aniversário e nos certificados em PDF.
- **Internet e privacidade no modo 3D**: a geração 3D depende do serviço externo Pollinations.ai (tempo limite de 30 segundos; se falhar ou demorar, o app sugere tentar novamente ou usar a Ilustração Rápida). Apenas as características escolhidas nos seletores (gênero, pele, cabelo, vestimenta, expressão, óculos e cruz) são enviadas no prompt — nenhum nome, foto real ou dado de contato do coroinha é enviado. No Streamlit Cloud, a biblioteca `requests` é instalada automaticamente pelo `requirements.txt`.

### Como atualizar o app depois

Alterou algum arquivo no computador? Envie para o GitHub:

```powershell
git add .
git commit -m "Descrição da alteração"
git push
```

O Streamlit Cloud detecta o envio e atualiza o app automaticamente (se precisar, use **⋮** → **Reboot app**). Alterações nos **Secrets** também pedem um **Reboot app**.

---

## Solução de problemas

| O que aparece | Causa provável | Como resolver |
|---|---|---|
| “Tabela não encontrada no Supabase… Execute o script supabase_schema.sql” | As tabelas ainda não foram criadas. | Faça o **Passo 1** (SQL Editor → colar o script → Run). Se acabou de criar, aguarde alguns segundos e recarregue o app. |
| “Bucket público 'fotos' não encontrado no Supabase Storage…” ao cadastrar foto ou enviar fundo | O bucket `fotos` ainda não existe no projeto. | Rode o `supabase_schema.sql` atualizado no **SQL Editor** (ele cria o bucket e as políticas) ou crie manualmente em **Storage → New bucket**: nome `fotos`, marque **Public**, e crie as políticas de leitura/envio/atualização para `anon`. |
| “O Supabase recusou a chave (SUPABASE_KEY inválida…)” | Chave errada, com espaços extras ou é a chave `service_role`. | Copie novamente a chave **anon public / publishable** em Project Settings → API e salve nos Secrets. |
| “Configuração do Supabase incompleta…” | Só uma das duas variáveis foi preenchida. | Preencha `SUPABASE_URL` **e** `SUPABASE_KEY`. |
| O rodapé mostra `SQLite local` mesmo no Streamlit Cloud | Os Secrets não foram salvos ou o app não reiniciou depois de salvar. | Confira em Settings → Secrets e clique em **Reboot app**. |
| O app demora para abrir no celular | Hibernação do plano gratuito. | Aguarde ~30 s e recarregue. |
| `StreamlitSecretNotFoundError` ao rodar no computador | Não existe `.streamlit/secrets.toml` local. | Normal: o app usa o SQLite. Para testar com Supabase, crie o arquivo do **Passo 2**. |
| Build falhou no Streamlit Cloud | Faltou `requirements.txt` ou algum arquivo `.py`. | Confira no GitHub se todos os arquivos do projeto foram enviados. |
| Fotos ou fundos enviados sumiram no Streamlit Cloud | O app estava em modo SQLite (sem Supabase), cujo disco é temporário. | Configure os Secrets do Supabase e faça Reboot. |
| “Coluna não encontrada no Supabase… Execute os scripts supabase_migration_v2.sql, supabase_migration_v3.sql, supabase_migration_v4.sql, supabase_migration_v6.sql, supabase_migration_v7.sql, supabase_migration_v8.sql, supabase_migration_v9.sql, supabase_migration_v10.sql e supabase_migration_v11.sql” | O projeto Supabase foi criado numa versão antiga, sem os campos novos de `coroinhas`, `escalas`, `participacoes` e `caixa_pastoral` (inclusive `pontos_quiz`, `tamanho_tunica`, `tamanho_sobrepeliz`, `data_ingresso`, `cargo`, `chamada_realizada`, `horario`, `observacoes`, `tipo_celebracao`, categoria/forma de pagamento/comprovante/campanha do caixa e os dados de substituição). | No **SQL Editor**, rode o conteúdo de `supabase_migration_v2.sql`, `supabase_migration_v3.sql`, `supabase_migration_v4.sql`, `supabase_migration_v6.sql`, `supabase_migration_v7.sql`, `supabase_migration_v8.sql`, `supabase_migration_v9.sql`, `supabase_migration_v10.sql` e `supabase_migration_v11.sql` (não apagam dados) e clique em **Reboot app** no Streamlit Cloud. |
| “Tabela não encontrada no Supabase… caixa_pastoral / reunioes / presencas_reunioes / quiz_tentativas / guia_progresso / portal_links” | O projeto Supabase foi criado antes das abas **Sacristia & Caixa**, **Reuniões de Formação e Ensaios** ou das melhorias de **Formação & Quiz / Portal**. | No **SQL Editor**, rode `supabase_migration_v4.sql`, `supabase_migration_v5.sql`, `supabase_migration_v9.sql` e `supabase_migration_v11.sql` (ou o `supabase_schema.sql` atualizado) e clique em **Reboot app**. |
| “Tabela não encontrada no Supabase… caixa_historico / campanhas / estoque_vestes / movimentacoes_vestes” | O projeto Supabase foi criado antes das melhorias de **Sacristia & Caixa** (histórico do caixa, campanhas, estoque e retirada/devolução de vestes). | No **SQL Editor**, rode `supabase_migration_v11.sql` (ou o `supabase_schema.sql` atualizado) e clique em **Reboot app**. |
| Não sei qual é a senha / quero trocar a senha | A senha vem de `APP_PASSWORD` nos Secrets; sem ela, vale `coroinhas2026`. | Veja **Settings → Secrets** no Streamlit Cloud (ou `.streamlit/secrets.toml` no computador), ajuste `APP_PASSWORD` e faça **Reboot app**. |
| O avatar 3D demorou ou deu erro (“servidor de avatares 3D…”) | A API gratuita do Pollinations.ai pode ficar lenta/ocupada ou sem internet. | Clique em **🪄 Gerar Avatar 3D** novamente em instantes ou use **🎨 Ilustração Rápida (Instantâneo)**, que funciona offline. |

---

## Privacidade e segurança

- O app tem uma **tela de login com senha única** (definida em `APP_PASSWORD` nos Secrets; padrão `coroinhas2026` se não configurada). Isso é uma proteção simples de acesso, não contas individuais: use uma senha forte em `APP_PASSWORD` e compartilhe apenas com os coordenadores da pastoral. Ainda assim, evite divulgar o link publicamente (há nomes, fotos e telefones de crianças e responsáveis). A única exceção é o **Portal Público do Coroinha** (`?portal=album&token=<token>`), que não pede a senha e usa as mesmas 3 sub-abas de **Formação & Quiz**: o álbum mostra somente o nome, o progresso, as métricas do álbum e a grade 5×4 daquele coroinha (sem telefone, endereço, foto, responsáveis ou qualquer outro dado pessoal); o Quiz e o progresso do Guia ficam restritos ao coroinha do link (sem listar os demais nomes); o conteúdo do Guia é público de formação. O link usa um token aleatório e opaco (sem o ID sequencial do cadastro), pode ser renovado pela coordenação (**🔄 Gerar novo link** invalida o anterior) e só funciona para coroinhas ativos e não coordenadores.
- O repositório pode ser **Private** no GitHub — o Streamlit Community Cloud funciona normalmente com repositórios privados autorizados.
- Nunca faça commit de `.streamlit/secrets.toml`; no Streamlit Cloud as credenciais ficam somente no campo **Secrets**. Use sempre a chave pública (`anon` / `publishable`), nunca a `service_role` / `secret`.
- As fotos dos coroinhas e os fundos enviados ficam no bucket público `fotos` do Supabase Storage (a URL pública gerada é salva em `foto_path`); quem tiver o link direto da imagem consegue abri-la. Evite divulgar o bucket.
- O **avatar 3D** envia somente as opções selecionadas (características visuais genéricas) para a API pública do Pollinations.ai — nomes, fotos reais e telefones não saem do app. Se preferir não usar serviço externo, utilize a **🎨 Ilustração Rápida (Instantâneo)**, gerada 100% no próprio app.
- Para backup, use o botão **📥 Baixar Backup Completo (.xlsx)** na aba de ranking (4 abas: Coroinhas, Escalas, Participacoes e Caixa) e, se quiser, também o **Table Editor** / backups do Supabase e a pasta `fotos` do **Storage**; no modo local, copie o arquivo `pastoral.db`, a pasta `fotos_coroinhas/` e, se houver anexos de comprovante, a pasta `comprovantes_caixa/` (ignorada pelo Git).

---

## Testes automáticos (opcional)

```powershell
python -m unittest test_database test_card_generator test_supabase_backend test_backup test_importacao_coroinhas test_liturgia test_escala_inteligente test_escala_mensal test_formacao_quiz test_formacao_quiz_melhorias test_whatsapp_utils test_birthday_card test_conquistas test_certificado test_avatar_generator test_temas test_tempo_pastoral test_recorte_foto test_cargos test_destaques_mes test_album_figurinhas test_ranking_utils test_relatorio_ranking test_chamada_utils test_relatorio_chamada test_cadastro_utils test_relatorio_cadastro test_sacristia
```

Os testes usam bancos temporários e um Supabase simulado em memória — não alteram o `pastoral.db` nem precisam de internet.

