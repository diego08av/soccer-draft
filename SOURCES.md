# Fontes e permissões · v0.5.0

Pesquisa em 31/10/2026. **Creator: Diegoat TN**.

## Catálogo ativo e campo animado — atualização

O único catálogo ativo agora é `football_draft_170_jogadores.xlsx`, fornecido pelo usuário: 120 linhas da aba Mundial e 50 da aba Brasileirão. IDs e overalls foram importados literalmente; metadados de origem e classificação da nota ficam em cada registro. Nacionalidade não consta na planilha e aparece como não informada. Fontes externas mencionadas na planilha são referências fornecidas pelo proprietário, sem verificação independente ou afirmação de licença oficial EA.

## Fotos locais — 01/11/2026

Foram integradas 99 miniaturas do cache fornecido pelo proprietário, associadas aos IDs do catálogo, sem alterar seus dados. Fontes de Wikipedia foram recuperadas da planilha produzida pelo script anterior quando presentes, mas autor e licença não constam nesses arquivos: esses créditos permanecem explicitamente pendentes, sem atribuição inventada. Um emblema em M041, a fonte de homônimo nascido em 1956 em M096 e duas imagens de outro contexto esportivo sem fonte vinculada (B008/B035) foram excluídos do site, preservando os arquivos originais. Restam 71 fotos ausentes no site.

O novo importador usa os metadados descritos pela [API Imageinfo](https://www.mediawiki.org/wiki/API:Imageinfo/en) e [CommonsMetadata](https://www.mediawiki.org/wiki/Extension:CommonsMetadata/en), gravando fonte, autor, licença e o hash do arquivo imediatamente. Neste ambiente, Wikipedia e Commons retornaram HTTP 403; não houve contorno do bloqueio nem novos downloads externos. Veja [FOTOS.md](FOTOS.md) para retomar localmente.

Na base original, atributos individuais vazios continuam nulos. Para a simulação 2D, `profiles.py` usa valores cadastrados pelo administrador e estima os ausentes por overall e posição, sem alterar o catálogo. Cada valor tem origem `registered` ou `estimated`, consultável na escalação; nenhum valor estimado é apresentado como oficial.

O campo usa SVG responsivo conforme a documentação [MDN sobre viewBox](https://developer.mozilla.org/en-US/docs/Web/SVG/Reference/Attribute/viewBox), com interpolação por [requestAnimationFrame](https://developer.mozilla.org/en-US/docs/Web/API/Window/requestAnimationFrame). As marcações foram inspiradas na [Lei 1 da IFAB](https://www.theifab.com/laws/latest/the-field-of-play/). O motor contínuo separa simulação de passo fixo e renderização conforme [Fix Your Timestep!, de Glenn Fiedler](https://github.com/mas-bandwidth/gafferongames/blob/main/content/post/fix_your_timestep.md). Chegada, perseguição, antecipação e separação usam os princípios descritos por [Craig Reynolds em Steering Behaviors for Autonomous Characters](https://www.red3d.com/cwr/steer/gdc99/). Implementação própria, sem copiar um motor externo; campo e regras são simplificados, sem calibração com jogos reais.

As seções abaixo registram a pesquisa e o catálogo anteriores, preservados somente como histórico; a antiga base de 50 atletas e os 48 reservas fictícios não são usados em novos drafts.

## EA SPORTS FC / FIFA

Consultadas a [política de conteúdo da EA](https://help.ea.com/en/articles/security-and-rules/ea-content-policy/), o [User Agreement](https://www.ea.com/legal/user-agreement) e as [diretrizes de comunidade de FC](https://www.ea.com/games/ea-sports-fc/community-guidelines).

Não foi encontrada nessas páginas uma autorização geral para redistribuir fotos e ratings proprietários em um novo jogo. A política também distingue os direitos de terceiros dos direitos da EA. Nenhuma arte, foto, logo ou base de ratings EA foi importada. Não se fez scraping de EA, SoFIFA ou Transfermarkt. As cartas têm design original.

## Fotografias Commons

Foi escolhida a revisão individual dos arquivos e de suas licenças. [Wikidata disponibiliza dados estruturados sob CC0](https://www.wikidata.org/wiki/Wikidata:Licensing), mas isso não torna as fotografias CC0: cada arquivo tem sua licença.

| Atleta / ID | Identidade | Arquivo e autoria | Licença |
| --- | --- | --- | --- |
| Courtois / p001 | [Q73360](https://www.wikidata.org/wiki/Q73360) | [Thibaut Courtois Belgium v USA 6 July 2026-077.jpg](https://commons.wikimedia.org/wiki/File:Thibaut_Courtois_Belgium_v_USA_6_July_2026-077.jpg), Bryan Berlin | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) |
| Mbappé / p033 | [Q21621995](https://www.wikidata.org/wiki/Q21621995) | [Kylian Mbappé.jpg](https://commons.wikimedia.org/wiki/File:Kylian_Mbapp%C3%A9.jpg), Кирилл Венедиктов / soccer.ru | [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/) |
| Messi / p048 | [Q615](https://www.wikidata.org/wiki/Q615) | [Lionel messi.jpg](https://commons.wikimedia.org/wiki/File:Lionel_messi.jpg), Luis Antonio Rodríguez Ochoa | [CC BY-SA 2.0](https://creativecommons.org/licenses/by-sa/2.0/) |

O manifesto prevê preservar os originais e apenas enquadrá-los com CSS, com crédito, link de fonte, licença e indicação das alterações. Adaptações de fotos ShareAlike precisam seguir as condições da licença da imagem. A licença de copyright não representa endosso dos atletas ou fotógrafos.

**Resultado real:** a API pública e os três downloads originais responderam HTTP 403. Não se tentaram proxies nem contornos. Nenhuma foto foi salva; `available` permanece `false`. As páginas de descrição e licença puderam ser consultadas pela ferramenta de pesquisa. Os demais 47 jogadores ainda não têm correspondência fotográfica verificada nesta entrega. A silhueta local original CC0 mantém o jogo independente de imagens externas.

## Catálogo e ratings próprios

Preservados os catálogos iniciais: afiliações históricas da [lista oficial FIFA do Mundial de Clubes 2025](https://fdp.fifa.org/assetspublic/ce233/pdf/SquadLists-English.pdf), posições adaptadas ao jogo e notas próprias de demonstração. Não se afirma atualização dos clubes ou ratings para outubro/2026. Valores de mercado continuam vazios.

Para futuras avaliações próprias, `catalog.py` oferece os seguintes pesos de overall:

- GK: reflexos 40%, posicionamento 25%, aéreo 20%, passe 10%, físico 5%.
- DEF: defesa 35%, posicionamento 20%, físico 15%, aéreo 15%, velocidade 10%, passe 5%.
- MID: passe 30%, drible 20%, posicionamento 15%, resistência 15%, defesa 10%, velocidade 10%.
- FWD: finalização 35%, posicionamento 20%, drible 15%, velocidade 15%, aéreo 10%, passe 5%.

A função é separada das notas legadas, que não foram recalculadas. Importações requerem ID exato, fonte, edição, licença e data; notas válidas só são substituídas com `--replace`, e o arquivo recebe backup.
