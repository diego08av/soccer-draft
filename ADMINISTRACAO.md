# Administração privada de jogadores

**Creator: Diegoat TN**

Só quem conhece sua senha administrativa pode cadastrar jogadores, editar atributos e exportar o catálogo. Não há cadastro público de administradores; ser anfitrião de uma sala não concede esse acesso. O botão pode aparecer no rodapé para qualquer visitante, mas todas as operações exigem autenticação no servidor.

## Criar sua senha no Windows

No terminal do VS Code, na raiz do projeto:

```powershell
cd C:\Projetos\Soccerdraft
.\.venv\Scripts\python.exe backend\scripts\setup_admin.py
```

Escolha uma senha de pelo menos **12 caracteres** e repita-a. Enquanto digita, o terminal não mostra a senha: isso é esperado. Não envie sua senha no chat.

O comando salva apenas um hash com salt em `backend/admin-auth.json`, não a senha em texto. Esse arquivo fica fora do Git, do pacote de publicação e da imagem Docker. Guarde-o de forma privada. Quem tem acesso aos arquivos e ao terminal do servidor pode substituir a configuração.

Depois, pare o backend com **Ctrl+C** e inicie novamente:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --reload
```

Abra o jogo, atualize a página e clique em **Administração**, no rodapé. Entre com a senha que você escolheu. A tela informa como configurar o acesso se a senha ainda não existir; ela não oferece um formulário público para criar a primeira senha.

## Editar e cadastrar

- Busque um jogador para alterar nome, clube, nacionalidade, posição, grupo e overall. Abra **Atributos opcionais da simulação** para cadastrar velocidade, aceleração, finalização, passe, drible, defesa, físico, posicionamento, resistência e cobranças; goleiros também têm reflexos. Campos vazios usam estimativas de jogo por overall e posição.
- Use **Adicionar jogador** para cadastrar um atleta. O servidor gera o ID; os novos cadastros usam a silhueta local.
- Marque **Jogador fictício** quando for o caso. Cadastros e notas manuais são identificados como avaliações próprias, sem afirmar verificação externa ou origem na EA.
- O overall deve ser inteiro entre 0 e 99, tanto para jogadores de linha quanto para goleiros. Não é necessário preencher reflexos ou outros atributos.
- Clique em **Salvar alterações** ou **Cadastrar jogador**. A confirmação só aparece após salvar no servidor.
- Nomes e nacionalidades iguais, inclusive com variações simples de acentos, são rejeitados para evitar duplicações.
- **Exportar catálogo** baixa um JSON com todos os jogadores principais, incluindo suas edições, sem salas, senhas ou sessões.
- Use **Encerrar acesso** para invalidar a sessão naquele navegador. Fechar o painel mantém o login por até oito horas. Reiniciar o backend encerra todas as sessões administrativas.

Se duas janelas editarem o mesmo jogador, a revisão antiga é rejeitada. Feche e abra a administração para recarregar o catálogo e revisar antes de salvar novamente.

## Quando as alterações entram no jogo

As alterações valem para drafts iniciados depois de salvar. Um draft em andamento guarda uma cópia de todo o catálogo, para que rodadas futuras, times contratados e resultados não mudem durante a partida.

O catálogo ativo é a planilha de 170 jogadores convertida para JSON. Edições e novos jogadores feitos agora pertencem a esse mesmo catálogo e ficam em tabelas adicionais do SQLite (`catalog_overrides` e `catalog_audit`). O grupo define em quais filtros de sala o jogador aparece. Registros personalizados da base anterior continuam armazenados no SQLite e nos backups, mas não são misturados à nova base. Cada alteração mantém o registro anterior no histórico.

Alterar posições pode deixar poucos jogadores numa categoria: o servidor impede iniciar um draft incompatível e pede para reduzir as cartas por rodada ou revisar o catálogo.

## Trocar ou recuperar sua senha

No terminal do seu computador/servidor:

```powershell
.\.venv\Scripts\python.exe backend\scripts\setup_admin.py --replace
```

Escolha outra senha e reinicie o backend para encerrar sessões antigas. Isso não apaga jogadores ou salas. Por padrão, o arquivo acompanha o diretório de `DRAFT_DB`; `DRAFT_ADMIN_CONFIG` permite definir outro caminho privado.

## Quando publicar no Render

Não envie `admin-auth.json` ao GitHub. No painel do serviço Render, em **Environment**, crie uma variável secreta chamada `DRAFT_ADMIN_PASSWORD_HASH` e copie para ela somente o valor `password_hash` do arquivo privado, sem as aspas JSON. Não use prefixo `VITE_`: nada de autenticação deve ser embutido no frontend. Reinicie/republique o serviço após configurar.

O container já define `DRAFT_COOKIE_SECURE=true` para que o cookie administrativo seja usado apenas por HTTPS. O login usa cookie HttpOnly, SameSite Strict, validade limitada, proteção por cabeçalho contra requisições de outros sites e limite de tentativas. A sessão não fica no localStorage nem na URL. Use HTTPS ao administrar pela internet; na rede local, prefira o próprio computador para digitar sua senha.

**Limite do Render gratuito:** as edições no SQLite online também são temporárias e podem desaparecer quando o serviço reiniciar, dormir ou for republicado. Exporte o catálogo após alterações importantes e mantenha backups. Para preservar tudo permanentemente na hospedagem, será necessário armazenamento persistente. O SQLite do seu computador não é alterado pela hospedagem.

## Implementação e limites

Arquivos principais: `backend/app/admin.py`, `backend/scripts/setup_admin.py`, `frontend/src/components/AdminPanel.tsx` e `frontend/src/admin.css`. A persistência foi acrescentada a `storage.py`, e `game.py` congela o catálogo dos drafts. Não houve alteração da autoridade do servidor ou das identidades dos participantes.

Não há exclusão de jogadores, edição de reservas, upload de fotos ou gestão de múltiplos administradores nesta entrega. O acesso é de um único proprietário por senha. Uma pessoa que conheça sua senha terá os mesmos privilégios: não compartilhe a credencial.

Referências utilizadas: [OWASP sobre armazenamento de senhas](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) e [proteção contra CSRF](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html). Implementação local com PBKDF2-HMAC-SHA256, 600.000 iterações e salt aleatório por senha, sem dependências extras.
