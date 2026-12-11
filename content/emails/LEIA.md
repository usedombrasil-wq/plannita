# Textos dos e-mails (para o Theo editar)

Cada arquivo é um e-mail. Edite só o texto: `assunto`, `titulo`, `paragrafos`, `botao` e `rodape`.
Palavras entre chaves duplas são trocadas na hora do envio e precisam continuar lá:

| E-mail | Arquivo | Variáveis |
| --- | --- | --- |
| Código para entrar | `codigo.json` | `{{codigo}}` |
| Entrega do planner | `entrega.json` | `{{nome}}`, `{{titulo}}`, `{{link}}` |
| Falta pagar (1 dia depois da prévia, só para quem aceitou a lista) | `falta-pagar.json` | `{{nome}}`, `{{titulo}}`, `{{link}}` |
| Alerta do teto de IA (para a equipe) | `alerta-teto.json` | `{{nivel}}`, `{{gasto}}`, `{{teto}}`, `{{dia}}` |

Remetentes: `EMAIL_REMETENTE` (ola@) para clientes e `EMAIL_ALERTAS_REMETENTE` (alertas@) para a equipe.
Sem colchetes no texto. Sem emoji (regra do design system).
