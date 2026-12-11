# E-mails do site (modelos do Theo)

Estes arquivos são cópia do que sai de `plannita-v2/emails/` (o Theo edita `textos.md` lá e roda `montar.py`).
Depois de mudar um texto, copie de novo `html/`, `texto/` e `assuntos.json` para esta pasta.

| E-mail | Arquivos | Variáveis | Remetente |
| --- | --- | --- | --- |
| Código para entrar | `codigo` | `{{codigo}}` | ola@ |
| Entrega do planner | `entrega` | `{{nome}}`, `{{titulo}}`, `{{link}}` (link de acesso de uso único, 7 dias) | ola@ |
| Sua prévia está te esperando | `falta-pagar` | `{{nome}}`, `{{titulo}}`, `{{link}}`, `{{link_sair}}` | ola@ |
| Alerta do teto de IA (equipe) | `alerta-teto` | `{{nivel}}`, `{{gasto}}`, `{{teto}}`, `{{dia}}` | alertas@ |

- `html/` e `texto/` vão juntos na Resend (campos `html` e `text`); `assuntos.json` tem o assunto.
- As variáveis são trocadas com escape de HTML (`lib/email.js`). O logo e o coração ficam em `public/email/`.
- `falta-pagar` só vai para quem aceitou a lista e sai com `List-Unsubscribe` e `List-Unsubscribe-Post` (um clique).
  Código e entrega são e-mails de serviço: vão sempre, mesmo para quem saiu da lista.
