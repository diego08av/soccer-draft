# Fotos dos jogadores

O site usa `backend/data/photos.json` para associar o ID único do atleta ao arquivo em `frontend/public/players/`. Imagens colocadas somente no Excel ou na pasta `fotos_jogadores/` não apareciam no site; `preencher_fotos.py` agora integra esses caminhos.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-fotos.txt
.\.venv\Scripts\python.exe preencher_fotos.py --somente-locais
```

Esse comando integra os arquivos existentes, preserva os originais e as avaliações e gera `football_draft_com_fotos_atualizado.xlsx`. O arquivo original e o Excel criado pelo script anterior são preservados. A cópia pode não preservar extensões avançadas de formatação do Excel, conforme o aviso do openpyxl.

Para retomar a busca das fotos e créditos que faltam:

```powershell
.\.venv\Scripts\python.exe preencher_fotos.py
```

Use `--limite 5` para um lote pequeno e `--sem-excel` para atualizar só o site. Uma resposta HTTP 403 ou 429 interrompe consultas, preservando o cache; o programa não tenta contornar o bloqueio. Neste ambiente, Wikipedia e Commons retornaram 403.

O resultado detalhado fica em `backend/data/photos_report.json`: arquivo disponível, foto ausente e créditos pendentes por ID. Dados ausentes de autor e licença não são inventados. As fontes gravadas no Excel anterior são recuperadas quando disponíveis; esses registros continuam com créditos pendentes. Os créditos do site identificam essa condição.

Novas buscas exigem nome compatível, descrição de futebol, ano de nascimento compatível com o catálogo atual e distinção entre goleiro e jogador de linha. Arquivos chamados logo/escudo/emblema são rejeitados. Resultados novos ficam em `fotos_jogadores/verified/`, associados aos metadados por SHA-256, sem sobrescrever os PNGs antigos. O SHA garante a associação técnica entre arquivo e fonte, não uma validação facial.

`backend/data/photo_overrides.json` exclui quatro arquivos do cache antigo: um emblema em M041, a fonte de um homônimo nascido em 1956 para M096 e duas imagens de outro contexto esportivo sem fonte vinculada (B008/B035). Eles permanecem no cache original, sem publicação. Uma nova imagem com fonte vinculada pode substituí-los.

Cache, planilhas e arquivos temporários não são enviados ao Git. Os WebPs do site, o manifesto e o relatório entram na publicação. Após executar a importação no computador, ainda é necessário enviar esses arquivos ao GitHub e fazer o deploy para atualizar o site online.
