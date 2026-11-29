# FSportIN · Türne Fest

Quadro de jogos da equipa FSportIN no Re-Active Türne Fest ALL IN (Winter Edition), 28/11 a 08/12/2026, D'Ouro Padel.

- `index.html`: página (calendário embebido). Lê os resultados de `data.json`.
- `data.json`: resultados, actualizados de hora a hora a partir do padelteams.pt.
- `assets/`: logos FSportIN e Türne (versão branca) e ícone do lobo.
- `CNAME`: domínio `fsportin.ocd.pt` (GitHub Pages).

Mantido pela OCD Studio.

## Sincronização automática

- `.github/workflows/sync-padelteams.yml` corre `scripts/sync_padelteams.py` de 15 em 15 minutos (só entre 26/11 e 08/12) e faz commit do `data.json` e do `others.json` (ranking geral: jogos de grupo terminados das outras equipas, 19 categorias) quando o padelteams muda. Também se pode correr à mão em Actions → "Sincronizar padelteams" → Run workflow.
- O script tem uma guarda de competição: recusa uma categoria se a página não disser "Türne Fest", se trouxer outra categoria, se tiver datas fora do torneio ou se a lista vier vazia ou encolhida. Se mais de metade das categorias for recusada, não grava nada e a execução fica a vermelho (o GitHub envia um email).
- A rotina Claude "OCD · Padel · Resultados FSportIN" serve de verificação: avisa se o GitHub deixar de actualizar.
