#!/bin/zsh
# Guarda a OPENAI_API_KEY no gerador/.env sem mostrar na tela (o que você digita não aparece).
# O .env fica só no seu computador (está no .gitignore) e só você lê (chmod 600).
ENV="$(cd "$(dirname "$0")/.." && pwd)/.env"
print -n "Cole a chave da OpenAI e aperte Enter (não vai aparecer nada): "
read -rs CHAVE; print
CHAVE="${CHAVE//[[:space:]]/}"
if [[ "$CHAVE" != sk-* || ${#CHAVE} -lt 30 ]]; then print "Isso não parece uma chave da OpenAI (começa com sk-). Nada foi salvo."; exit 1; fi
touch "$ENV"; chmod 600 "$ENV"
grep -v '^OPENAI_API_KEY=' "$ENV" > "$ENV.tmp" 2>/dev/null; mv "$ENV.tmp" "$ENV"; chmod 600 "$ENV"
print "OPENAI_API_KEY=$CHAVE" >> "$ENV"
unset CHAVE
print "Pronto: chave salva em gerador/.env (termina em ...$(grep '^OPENAI_API_KEY=' "$ENV" | tail -c 5)). Pode fechar esta aba."
