# Lead que não esfria — ProfitFlow

Automação de leads para imobiliárias: o lead chega, é registrado, o corretor é avisado na hora e, se ninguém responder no prazo, o fluxo cobra e escala para o gestor. Sem digitação, sem lead esquecido na caixa de entrada.

> Projeto de exemplo da **ProfitFlow** (@profitflowbr), com dados fictícios e notificações simuladas. Em produção, o mesmo desenho liga portal/formulário, CRM e WhatsApp oficial da empresa.

## O problema

Um lead pede informação num portal às 21h. Ninguém vê. Em dez minutos ele já falou com o concorrente, e a imobiliária pagou pelo anúncio que gerou esse lead. O gargalo raramente é falta de lead: é demora entre o lead chegar e alguém responder.

## O fluxo

```mermaid
flowchart TD
    A[Portal / formulário / anúncio] -->|webhook POST /lead| B[Validação]
    B -->|inválido| C[Alerta ao gestor]
    B -->|válido| D[Registro em planilha/CRM]
    D --> E[Aviso imediato ao corretor]
    E --> F{Contato em 15 min?}
    F -->|sim| G[Lead em atendimento]
    F -->|não| H[Follow-up ao corretor]
    H --> I[Escala para o gestor]
```

1. **Entrada:** webhook recebe o lead de portal, formulário ou anúncio.
2. **Validação:** nome e telefone conferidos; lead inválido gera alerta, nunca some em silêncio.
3. **Registro:** lead salvo de forma organizada (aqui, CSV que simula planilha/CRM).
4. **Aviso imediato:** corretor da vez (rodízio) é avisado em segundos (aqui, log que simula WhatsApp/e-mail).
5. **Follow-up e escalação:** sem contato no prazo configurado, o corretor é cobrado e o gestor é avisado.

## Tecnologias

- **Python 3.11+** usando só a biblioteca padrão neste exemplo (sem instalar nada para rodar o webhook).
- Em produção, o mesmo fluxo é orquestrado com **n8n**, **webhooks** e **APIs** (CRM, WhatsApp oficial), com tratamento de erro: se algo falhar, a automação avisa, não quebra em silêncio.

## Como rodar

```bash
python -m app.main
# Lead que não esfria ouvindo em http://localhost:8000
```

Enviar um lead de exemplo:

```bash
curl -X POST http://localhost:8000/lead \
  -H "Content-Type: application/json" \
  -d @examples/payload-lead.json
```

Marcar que o corretor fez contato:

```bash
curl -X POST http://localhost:8000/lead/<id>/contato
```

Configuração por variáveis de ambiente: veja `.env.example` (porta, corretores, gestor, minutos até o follow-up).

Rodar os testes:

```bash
pip install -r requirements-dev.txt
pytest -q
```

## Exemplo de payload

```json
{
  "nome": "Maria Exemplo",
  "telefone": "(11) 99999-8888",
  "email": "maria@exemplo.com",
  "imovel": "Apartamento 2 quartos — Centro",
  "origem": "portal",
  "mensagem": "Quero agendar uma visita no sábado."
}
```

## O que muda na operação

- O lead deixa de depender de alguém abrir a caixa de entrada: o aviso chega em segundos, inclusive à noite e no fim de semana.
- Nenhum lead fica sem dono: rodízio de corretores e registro único, sem digitação manual.
- Lead sem resposta vira cobrança automática e, depois, caso do gestor, antes de esfriar.
- Erro de entrada vira alerta visível, não lead perdido em silêncio.

## Estrutura

```
app/core.py       validação, registro, notificação, follow-up/escalação
app/main.py       webhook HTTP (POST /lead, POST /lead/<id>/contato, GET /saude)
tests/            testes do fluxo
examples/         payload de exemplo com dados fictícios
```

---

**ProfitFlow** — Automatizo o trabalho manual da sua empresa.
Menos tarefa manual. Mais tempo para vender.
Quer esse fluxo na sua operação? Chama **AUTOMATIZAR** no direct do Instagram: [@profitflowbr](https://instagram.com/profitflowbr)
