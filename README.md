# Empório da Música

[English](README.en.md)

Protótipo de atendimento em português brasileiro para o desafio de AI Engineer da Artefact. O agente consulta instrumentos, preços, estoque, promoções, pedidos e o manual da loja. A conversa mantém as preferências da sessão e o agente pede detalhes quando precisa deles.

## Como executar

### Com Docker

Com Docker e Docker Compose instalados, copie `.env.example` para `.env` se o arquivo ainda não existir. Preencha `GEMINI_API_KEY` e execute:

```bash
docker compose up --build
```

Abra <http://localhost:8501>. O contêiner roda na CPU e faz a ingestão automaticamente no primeiro início. O banco, o índice e os modelos baixados ficam em volumes que são reutilizados nas próximas execuções. Se alterar os CSVs ou o PDF, reconstrua a imagem e rode `docker compose run --rm app python -m src.ingestion.pipeline` antes de iniciar novamente.

### Sem Docker

Use Python 3.12 e SQLite 3.37 ou posterior. Os seis CSVs fornecidos e o PDF do manual estão em `data/`, com os nomes originais. O carregador espera arquivos no padrão `desafio_tecnico_ai_eng - products.csv` e o manual `políticas_da_loja.pdf`.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m src.ingestion.pipeline
```

A primeira ingestão baixa os modelos do Docling e do Sentence Transformers. Os índices e o SQLite são reconstruídos localmente. Em máquinas sem GPU, é possível instalar primeiro a distribuição CPU de PyTorch usando o índice oficial `https://download.pytorch.org/whl/cpu`.

Defina as variáveis no ambiente antes de iniciar o Streamlit. O arquivo `.env.example` lista os nomes aceitos. Para carregar uma cópia preenchida em Bash, use `set -a`, `source .env` e `set +a`.

| Variável | Uso |
|---|---|
| `GEMINI_API_KEY` | Chave da API do Gemini. Obrigatória para conversar. |
| `GEMINI_MODEL` | Modelo com function calling. O padrão é `gemini-3.5-flash-lite`. |
| `MAX_TOOL_CALLS` | Máximo de chamadas por mensagem, entre 1 e 30. O padrão é 10. |
| `DEMO_CUSTOMER_ID` | ID simulado definido no servidor. Sem essa variável, a ferramenta de pedidos fica indisponível. Para testar o pedido 1 da amostra, configure o cliente 3. |

```bash
streamlit run app.py
python -m pytest -q
```

Execute a ingestão antes dos testes. Os testes de similaridade usam o modelo local já baixado e os testes do orquestrador simulam a API.

## Arquitetura

![Fluxo do agente com orquestração, busca vetorial, consultas SQL e funções Python](architecture.png)

1. A ingestão lê os CSVs com Pandas, normaliza tipos e carrega um SQLite com chaves estrangeiras e restrições. O Docling converte o manual para Markdown usando a camada de texto e valida a estrutura extraída. Depois, a ingestão gera um índice de produtos e seções do manual. Os três artefatos ficam em `data/processed/`. A preparação ocorre em arquivos temporários e só publica saídas após as etapas terminarem.
2. A recuperação usa consultas parametrizadas e conexões SQLite somente leitura. Para recomendações, filtra o catálogo por categoria, faixa de preço de catálogo, disponibilidade e promoções antes de ranquear os candidatos pelo significado da consulta. O preço final promocional vem da ferramenta de cotação.
3. O agente usa o SDK Python da OpenAI com o endpoint compatível do Gemini e um conjunto de ferramentas com parâmetros validados. O prompt define a persona, instrui o modelo a consultar fontes para fazer afirmações e a encaminhar informações ausentes ou ambíguas. A ferramenta de pedidos aplica a titularidade em código, usando o contexto definido pelo servidor.
4. O Streamlit mantém o histórico em memória durante a sessão. O orquestrador usa até as 20 mensagens anteriores para acompanhar o contexto da conversa.

| Caminho | Responsabilidade |
|---|---|
| `src/ingestion/` | Carga e validação dos CSVs, conversão do PDF e construção dos artefatos. |
| `src/retrieval/` | Consultas no SQLite e similaridade semântica local. |
| `src/tools/` | Operações de catálogo, pedidos, políticas, preços e frete. |
| `src/agent/` | Prompt, registro de ferramentas, contexto e interação com a API do Gemini. |
| `app.py` | Interface de chat e histórico da sessão. |
| `tests/`, `evaluation/` | Testes automatizados e cenários com critérios de avaliação manual. |

### Decisões técnicas

| Ponto | Decisão |
|---|---|
| Framework e abordagem do agente | **RAG híbrido com function calling.** Um orquestrador em Python usa o SDK da OpenAI para chamar a API compatível do Gemini. As ferramentas consultam o SQLite com queries parametrizadas e usam embeddings locais para ranquear produtos e recuperar políticas. |
| Modelo e provedor | **Gemini 3.5 Flash-Lite** (`gemini-3.5-flash-lite`), pela API do **Google Gemini**. O modelo padrão pode ser configurado em `GEMINI_MODEL`. |
| Interface de interação | **Chat web em Streamlit**, com painel de auditoria e download do JSON de cada consulta. |
| Persistência do histórico | **Histórico em memória por sessão** no Streamlit. O agente usa até 20 mensagens anteriores por turno. O histórico se perde quando a sessão é encerrada. |
| Tratamento dos dados | **Pandas** normaliza e valida os seis CSVs antes da carga no **SQLite**. **Docling** extrai o manual em Markdown. **MiniLM multilíngue** gera os embeddings do catálogo e das políticas, armazenados em um índice **NumPy**. Pedidos e dados pessoais ficam fora do índice vetorial. |

### Limitações e regras de negócio

- SQLite é a fonte dos preços, status, promoções e estoques. Para os 65 produtos do desafio, vetores normalizados em arquivo NumPy permitem busca por similaridade sem serviço externo. O MiniLM multilíngue oferece embeddings locais para consultas em português. O índice contém catálogo e manual. Pedidos e informações pessoais ficam fora dele.
- O modelo padrão foi escolhido pelo suporte a function calling na API do Gemini e pela proposta de latência e custo de um modelo compacto. Os resultados necessários para responder são enviados ao provedor. Dados permitidos de pedidos devem ser tratados como informações da conta mesmo durante a demonstração.
- O cálculo usa centavos, pontos-base e arredondamento explícito. As faixas específicas de parcelamento da seção 3.1 prevalecem sobre a tabela geral. Em caso de centavos indivisíveis, algumas parcelas recebem um centavo extra. Se houver várias promoções ativas para o mesmo produto, vale a de maior desconto. O PIX não acumula com a promoção.
- O manual é ambíguo quanto ao WhatsApp e ao frete local em exatamente R$ 500. O agente encaminha esses casos para confirmação. Entregas fora da região local dependem de cotação externa.
- A autenticação é simulada. O ID configurado vale para todas as sessões da instância, portanto a opção de pedidos deve permanecer desligada em instâncias públicas. Não há integração para alterar pedidos ou efetuar reembolsos. Para uso real, é necessário autenticar cada sessão e associá-la no servidor ao cliente correto.
- Uma evolução possível é validar mais casos de recuperação e ajustar o ranking com base em perguntas reais. A busca textual no catálogo aceita nomes parciais, e a busca semântica complementa recomendações. As promoções refletem o indicador presente na base local.

## Auditoria da consulta

Abra **Auditoria da consulta (JSON)** abaixo da resposta no Streamlit para ver ou baixar os dados daquela mensagem. O JSON inclui a mensagem do usuário, a resposta e as chamadas das ferramentas em ordem. No catálogo, `sql_filters` registra os filtros efetivos, `sql_candidates` lista todos os produtos que passaram pelo SQLite e `embedding_ranking` mostra a ordem completa e a similaridade de cosseno quando a busca semântica é usada. `output` registra o resultado efetivamente enviado ao Gemini, incluindo o limite habitual de cinco recomendações.

Na busca de políticas, o ranking indica quais trechos foram incluídos no retorno. Nas consultas de pedidos, o registro contém apenas o nome e o ID da chamada da ferramenta. O JSON fica na sessão do navegador e pode conter o texto da conversa.

## Exemplos de interação com o agente

As quatro conversas abaixo foram executadas com o agente e a API do Gemini em sessões independentes. As transcrições também estão no [arquivo de exemplos](examples/interacoes-com-o-agente.md).

### 1. Violões disponíveis até R$ 1.000

A ferramenta `search_catalog` filtrou por categoria, disponibilidade e preço antes de ordenar por similaridade.

**Cliente** — Quais opções de violões disponíveis custando até R$ 1.000?

**Agente**

> Olá! Temos ótimas opções de violões disponíveis por até R$ 1.000, atendendo a diferentes gostos (cordas de nylon ou aço, acústicos ou elétricos):
>
> 1. **Rozini RC-104 Nylon Estudante**
>    - **Preço:** R$ 459,90
>    - **Descrição:** Violão clássico de estudo com madeiras nacionais, ótimo acabamento e preço acessível. Cordas de nylon, ideal para iniciantes.
>
> 2. **Shelby SN-100 Folk Aço Preto**
>    - **Preço:** R$ 549,00
>    - **Descrição:** Violão folk com cordas de aço e visual moderno em preto. Muito versátil.
>
> 3. **Yamaha C40 Nylon Natural**
>    - **Preço:** R$ 599,90
>    - **Descrição:** Um clássico excelente para estudantes, com cordas de nylon e ótima projeção sonora da Yamaha.
>
> 4. **Giannini GN-15 Nylon Cedr Natural**
>    - **Preço:** R$ 689,00
>    - **Descrição:** Violão clássico com tampo em cedro, oferecendo sonoridade quente e encorpada para quem busca um degrau a mais nos estudos.
>
> 5. **Shelby SGD-195E Elétrico Aço Sunburst**
>    - **Preço:** R$ 799,00
>    - **Descrição:** Violão eletroacústico tipo dreadnought com captação e afinador integrado, perfeito para quem já precisa tocar plugado.
>
> Se quiser saber mais detalhes sobre algum deles, calcular o frete ou ver as condições de pagamento e parcelamento, é só me avisar!

### 2. Endereço da loja

A primeira busca não trouxe o endereço. O agente consultou o manual completo com `get_policies` antes de responder.

**Cliente** — Qual o endereço da loja?

**Agente**

> Nossa loja física fica na **Rua 14 de Maio, 3200 - Centro, Campo Grande - MS (CEP 79202-333)**.
>
> Funcionamos de segunda a sexta-feira, das 09:00 às 18:00, e aos sábados, das 09:00 às 13:00 (conforme a **Seção 2 - Horário de Funcionamento** do nosso manual).
>
> Se precisar de mais alguma coisa ou quiser dar uma olhada em algum instrumento antes de passar por aqui, é só falar!

### 3. Preço do Takamine GD20

O agente consultou o catálogo e usou `quote_product` duas vezes para confirmar o valor no PIX e as parcelas no cartão.

**Cliente** — Quanto custa o Takamine GD20?

**Agente**

> O **Takamine GD20 Dreadnought Natural** sai por **R$ 2.199,00** no preço de catálogo.
>
> Olha só as condições de pagamento pra ele:
> * **No PIX:** Fica por **R$ 2.089,05** (com 5% de desconto).
> * **No cartão de crédito:** Você pode parcelar em até **12x de R$ 183,25** sem juros (ou em outras quantidades de parcelas, como em até 10x de R$ 219,90, por exemplo).
>
> Temos ele disponível aqui na loja. Quer aproveitar para garantir o seu?

### 4. Devolução de uma compra on-line

O agente consultou a seção 4.1 do manual e usou a informação do segundo turno para verificar o prazo e aplicar a regra do frete de devolução.

**Cliente** — Comprei um violão pela internet e me arrependi. Posso devolver meu pedido?

**Agente**

> Sim, você pode devolver o seu violão! De acordo com a seção **4.1 Direito de Arrependimento (Compras Online)** da nossa política de trocas e devoluções, você tem até **7 (sete) dias corridos** após o recebimento do produto para solicitar a devolução, sem precisar dar justificativa.
>
> Para que dê tudo certo, o violão precisa estar na embalagem original, sem sinais de uso, acompanhado de todos os acessórios e manuais. Além disso, o frete de devolução por arrependimento fica por conta da loja, e o reembolso é feito na mesma forma de pagamento original em até 10 dias úteis.
>
> Caso queira iniciar o processo ou tenha alguma dúvida sobre os próximos passos, é só me avisar!

**Cliente** — Recebi o violão há cinco dias. Preciso pagar o frete de devolução?

**Agente**

> Não, você não precisa pagar o frete! Como você recebeu o violão há cinco dias, ainda está dentro do prazo de 7 dias corridos do direito de arrependimento.
>
> De acordo com a seção **4.1 Direito de Arrependimento (Compras Online)**, o frete de devolução fica por conta da loja nesses casos. Se precisar de ajuda para iniciar o procedimento de devolução, é só me avisar!

## Uso de assistentes de código

O Codex auxiliou na inspeção das fontes, implementação da ingestão e do agente e execução dos testes. Os critérios de avaliação foram definidos a partir dos dados e das políticas do desafio.
