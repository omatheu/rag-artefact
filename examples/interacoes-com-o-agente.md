# Exemplos de interação com o agente

As quatro conversas abaixo foram executadas com o agente e a API do Gemini em sessões independentes.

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
