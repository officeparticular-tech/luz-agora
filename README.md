# Luz agora

Preço da eletricidade em tempo real para o tarifário indexado Coopérnico (bi-horário, ciclo semanal), calculado a partir dos preços OMIE de Portugal.

- `index.html` — a app (abre no telemóvel e pode ser adicionada ao ecrã principal).
- `scripts/omie.py` — descarrega os preços do OMIE e grava `precos.json`.
- `.github/workflows/precos.yml` — corre o script todos os dias, entre as 11h e as 15h e à meia-noite.

## Ativar

1. Settings → Pages → Source: *Deploy from a branch* → `main` / `(root)`.
2. Actions → *Preços OMIE* → *Run workflow* (primeira execução).
3. Abrir `https://<utilizador>.github.io/luz-agora/` no Chrome → menu ⋮ → *Adicionar ao ecrã principal*.
