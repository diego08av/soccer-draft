import { useEffect, useState } from "react";
import type { Auction, Session } from "./types";
import Card from "./components/PlayerCard";
import { useDraftConnection } from "./hooks/useDraftConnection";
import Credits from "./components/Credits";
import RoomSettings from "./components/RoomSettings";
import TournamentView from "./components/TournamentView";
import PlayerPhoto, { PhotoCredit } from "./components/PlayerPhoto";
import AdminPanel from "./components/AdminPanel";
function restore(): Session | null {
  try {
    return JSON.parse(sessionStorage.getItem("draft-session") || "null");
  } catch {
    return null;
  }
}

export default function App() {
  const [session, setSession] = useState<Session | null>(restore);
  const [view, setView] = useState<"home" | "create" | "join">("home");
  const [name, setName] = useState("");
  const [code, setCode] = useState("");
  const [catalogMode, setCatalogMode] = useState("all");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [preparing, setPreparing] = useState(false);
  const [bid, setBid] = useState(1);
  const [credits, setCredits] = useState(false);
  const [admin, setAdmin] = useState(false);
  const { room, setRoom, status, now, socket } = useDraftConnection(
    session,
    setError,
  );
  const [tab, setTab] = useState<"draft" | "teams" | "tournament">("draft");

  const auction = room?.auction;
  const minimum = room
    ? auction?.bid
      ? auction.bid + room.settings.bid_increment
      : room.settings.minimum_bid
    : 1;
  useEffect(() => {
    setBid(minimum);
  }, [auction?.id, minimum]);
  useEffect(() => {
    if (room?.phase === "tournament" || room?.phase === "finished")
      setTab("tournament");
  }, [room?.phase]);
  const host = room?.members[0]?.id === session?.member_id;
  useEffect(() => {
    if (room?.phase !== "teams" || error || status !== "Online") setPreparing(false);
  }, [room?.phase, error, status]);
  function command(payload: Record<string, unknown>) {
    setError("");
    if (socket.current?.readyState !== WebSocket.OPEN)
      return setError("Aguarde a reconexão para jogar.");
    if (payload.type === "start_tournament") setPreparing(true);
    socket.current.send(JSON.stringify(payload));
  }
  const me = room?.members.find((m) => m.id === session?.member_id);
  const connected = status === "Online";
  const eligible = !!(
    me &&
    room &&
    auction &&
    !me.team.some((s) => s.slot === room.round) &&
    !auction.passed.includes(me.id)
  );
  const seconds = Math.max(0, Math.ceil((auction?.deadline || 0) - now));
  const leader = room?.members.find((m) => m.id === auction?.leader);

  async function enter() {
    setBusy(true);
    setError("");
    try {
      const response = await fetch(
        view === "join"
          ? `/api/rooms/${code.trim().toUpperCase()}/join`
          : "/api/rooms",
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            name,
            ...(view === "create" ? { catalog_mode: catalogMode } : {}),
          }),
        },
      );
      const result = await response.json();
      if (!response.ok)
        throw new Error(
          typeof result.detail === "string"
            ? result.detail
            : "Confira seu nome e o código da sala.",
        );
      sessionStorage.setItem("draft-session", JSON.stringify(result));
      setSession(result);
    } catch (e) {
      setError(
        e instanceof Error
          ? e.message
          : "Não foi possível conectar ao servidor.",
      );
    } finally {
      setBusy(false);
    }
  }
  function send(type: string, current?: Auction | null) {
    setError("");
    if (socket.current?.readyState !== WebSocket.OPEN)
      return setError("Aguarde a reconexão para jogar.");
    socket.current.send(
      JSON.stringify({ type, auction_id: current?.id, amount: bid }),
    );
  }
  function exit() {
    sessionStorage.removeItem("draft-session");
    setSession(null);
    setRoom(null);
    setTab("draft");
    setView("home");
    setError("");
  }

  return (
    <div className="app-shell">
      <header>
        <a className="brand" href="#" onClick={(e) => e.preventDefault()}>
          <span className="brand-icon">
            F<span>↗</span>
          </span>
          FOOTBALL<span className="brand-light">DRAFT</span>
        </a>
        <span className="edition hidden sm:block">
          TEMPORADA 01 / EDIÇÃO ORIGINAL
        </span>
        <div className="header-right">
          <span className={`dot ${session && !connected ? "offline" : ""}`} />
          {session ? status : "MULTIPLAYER ONLINE"}
          {session && (
            <button className="text-button" onClick={exit}>
              Sair
            </button>
          )}
        </div>
      </header>
      {error && (
        <div className="error" role="alert">
          {error}
          <button onClick={() => setError("")} aria-label="Fechar mensagem">
            ×
          </button>
        </div>
      )}
      {!session ? (
        <main className="welcome">
          <section>
            <div className="eyebrow">
              <span /> SEU TIME. SUA DISPUTA.
            </div>
            <p className="creator">Creator: Diegoat TN</p>
            <h1>
              O próximo
              <br />
              craque é <em>seu.</em>
            </h1>
            <p>
              Leia o jogo. Faça seu lance. Monte um time com a sua identidade em
              um draft de futebol com amigos.
            </p>
            <button
              className="text-button credits-link"
              onClick={() => setCredits(true)}
            >
              Créditos / v0.5.2
            </button>
            <div className="welcome-buttons">
              <button className="primary" onClick={() => setView("create")}>
                Criar uma sala <span>↗</span>
              </button>
              <button className="secondary" onClick={() => setView("join")}>
                Entrar com código
              </button>
            </div>
            <div className="facts">
              <div>
                <b>02–04</b>
                <small>PARTICIPANTES</small>
              </div>
              <div>
                <b>30–100</b>
                <small>MOEDAS CONFIGURÁVEIS</small>
              </div>
              <div>
                <b>05</b>
                <small>ESCOLHAS NO TIME</small>
              </div>
            </div>
          </section>
          <section className="hero-art">
            <div className="orbit" />
            <div className="hero-type">
              BUILD
              <br />
              YOUR
              <br />
              <em>LEGACY.</em>
            </div>
            <div className="ball">✦</div>
            <span className="hero-caption">SEU ELENCO. SUAS ESCOLHAS.</span>
          </section>
          {view !== "home" && (
            <div className="modal-backdrop">
              <form
                className="entry-modal"
                onSubmit={(e) => {
                  e.preventDefault();
                  void enter();
                }}
              >
                <button
                  className="close"
                  type="button"
                  onClick={() => setView("home")}
                  aria-label="Fechar"
                >
                  ×
                </button>
                <div className="eyebrow">VAMOS PARA O JOGO</div>
                <h2>
                  {view === "create"
                    ? "Seu draft começa aqui."
                    : "Seu lugar está reservado."}
                </h2>
                <label>
                  Nome do manager
                  <input
                    autoFocus
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    maxLength={24}
                    required
                    placeholder="Como você quer ser chamado?"
                  />
                </label>
                {view === "join" && (
                  <label>
                    Código da sala
                    <input
                      value={code}
                      onChange={(e) => setCode(e.target.value.toUpperCase())}
                      minLength={6}
                      maxLength={6}
                      required
                      placeholder="EX.: A1B2C3"
                    />
                  </label>
                )}
                {view === "create" && (
                  <label className="catalog-mode-select">
                    Jogadores da partida
                    <select
                      value={catalogMode}
                      onChange={(e) => setCatalogMode(e.target.value)}
                    >
                      <option value="world">
                        Craques mundiais · 120 jogadores
                      </option>
                      <option value="brazil">
                        Craques Brasileirão · 50 jogadores
                      </option>
                      <option value="all">Todos · 170 jogadores</option>
                    </select>
                  </label>
                )}
                <button className="primary" disabled={busy}>
                  {busy
                    ? "Conectando…"
                    : view === "create"
                      ? "Criar sala privada ↗"
                      : "Entrar na sala ↗"}
                </button>
              </form>
            </div>
          )}
        </main>
      ) : !room ? (
        <main className="loading">
          <h1>Preparando o campo…</h1>
          <p>{status}</p>
          <button className="secondary" onClick={exit}>
            Voltar ao menu
          </button>
        </main>
      ) : (
        <main className="game">
          <div className="game-heading">
            <div>
              <div className="eyebrow">
                {room.phase === "lobby"
                  ? "PRÉ-JOGO"
                  : room.phase === "teams"
                    ? "DRAFT CONCLUÍDO"
                    : room.phase === "finished"
                      ? "CAMPEONATO ENCERRADO"
                      : room.phase === "tournament"
                        ? "CAMPEONATO AO VIVO"
                        : `RODADA ${room.round + 1} DE 5`}
              </div>
              <h1>
                {room.phase === "lobby"
                  ? "O encontro dos managers."
                  : room.phase === "teams"
                    ? "Os times estão prontos."
                    : room.phase === "finished"
                      ? "Uma nova história de campeão."
                      : room.phase === "tournament"
                        ? "Agora é dentro de campo."
                        : "Grandes times começam aqui."}
              </h1>
            </div>
            <div className="room-code">
              <small>SALA PRIVADA</small>
              <button
                onClick={() => {
                  void navigator.clipboard
                    .writeText(room.code)
                    .then(() => setError("Código copiado!"))
                    .catch(() => setError(`Código da sala: ${room.code}`));
                }}
              >
                {room.code} <span>▣</span>
              </button>
            </div>
          </div>
          <nav className="tabs">
            <button
              className={tab === "draft" ? "active" : ""}
              onClick={() => setTab("draft")}
            >
              {room.phase === "lobby" ? "01 / Lobby" : "01 / Leilão"}
            </button>
            <button
              className={tab === "teams" ? "active" : ""}
              onClick={() => setTab("teams")}
            >
              02 / Escalações
            </button>
            <button
              className={tab === "tournament" ? "active" : ""}
              onClick={() => setTab("tournament")}
              disabled={!room.tournament}
            >
              03 / Campeonato
            </button>
          </nav>
          {tab === "tournament" && room.tournament ? (
            <TournamentView
              room={room}
              host={host}
              connected={connected}
              command={command}
            />
          ) : room.phase === "lobby" && tab === "draft" ? (
            <section className="lobby panel">
              <div className="eyebrow">SALA DE ESPERA</div>
              <h2>
                {room.settings.participants === 2
                  ? "Um duelo entre managers."
                  : "Reúna seus managers."}
              </h2>
              <p>
                Compartilhe o código. Cada manager começa com{" "}
                {room.settings.starting_coins} moedas para contratar cinco
                jogadores.
              </p>
              <div
                className="lobby-members"
                style={
                  room.settings.participants === 2
                    ? { gridTemplateColumns: "repeat(2, minmax(0, 1fr))" }
                    : undefined
                }
              >
                {Array.from(
                  {
                    length:
                      room.settings.participants === 3
                        ? 4
                        : room.settings.participants,
                  },
                  (_, i) => {
                    const member = room.members[i];
                    const botSlot = room.settings.participants === 3 && i === 3;
                    return (
                      <div key={i} className={member ? "occupied" : ""}>
                        <div className="avatar">
                          {member ? member.name.slice(0, 2).toUpperCase() : "+"}
                        </div>
                        <h3>
                          {member?.name ||
                            (botSlot ? "Draft Bot" : "Vaga disponível")}
                        </h3>
                        <small>
                          {member
                            ? `${i === 0 ? "ANFITRIÃO · " : ""}${member.connected ? "CONECTADO" : "DESCONECTADO"}`
                            : botSlot
                              ? "BOT · ENTRA AO INICIAR"
                              : "AGUARDANDO MANAGER"}
                        </small>
                      </div>
                    );
                  },
                )}
              </div>
              {room.members[0].id === me?.id ? (
                <button
                  className="primary"
                  disabled={
                    !connected ||
                    room.members.length !== room.settings.participants ||
                    !room.members.every((m) => m.connected)
                  }
                  onClick={() => send("start")}
                >
                  Iniciar o draft ↗
                </button>
              ) : (
                <p>Aguardando o anfitrião iniciar o draft.</p>
              )}
              <small className="muted block mt-4">
                São necessárias {room.settings.participants} pessoas conectadas
                para começar.
                {room.settings.participants === 3
                  ? " O bot completa o quarto time."
                  : ""}
              </small>
            </section>
          ) : tab === "teams" || room.phase === "teams" || !auction ? (
            <section>
              <div className="teams-grid">
                {room.members.map((member, i) => (
                  <article className="panel team" key={member.id}>
                    <div className="team-heading">
                      <span className={`avatar color-${i}`}>
                        {member.name.slice(0, 2).toUpperCase()}
                      </span>
                      <div>
                        <h2>{member.name}</h2>
                        <small>
                          {member.team.length}/5 contratados · {member.coins}{" "}
                          moedas
                        </small>
                      </div>
                    </div>
                    {member.team.map(({ player, price, reserve }) => (
                      <div className="signing" key={player.id}>
                        <PlayerPhoto
                          player={player}
                          className="signing-photo"
                        />
                        <span className="position">{player.position}</span>
                        <div>
                          <b>{player.name}</b>
                          <small>
                            {player.club} ·{" "}
                            {reserve ? "Reserva gratuito" : `${price} moedas`}
                          </small>
                        </div>
                        {!room.settings.hide_overall && <strong>{player.overall}</strong>}
                        <PhotoCredit player={player} />
                      </div>
                    ))}
                    {member.team.length === 0 && (
                      <p className="muted">As contratações aparecerão aqui.</p>
                    )}
                  </article>
                ))}
              </div>
              {room.phase === "teams" && (
                <div className="future panel">
                  <h2>Prepare seu time para a disputa.</h2>
                  <p>
                    Escolha sua tática. O anfitrião inicia{" "}
                    {room.settings.participants === 2
                      ? "a final"
                      : "as semifinais e a final"}{" "}
                    quando os times estiverem completos.
                  </p>
                  <div className="team-actions">
                    <label>
                      Sua tática
                      <select
                        value={me?.tactic || "balanced"}
                        disabled={!connected}
                        onChange={(e) =>
                          command({ type: "tactic", value: e.target.value })
                        }
                      >
                        <option value="balanced">Equilibrada</option>
                        <option value="attacking">Ofensiva</option>
                        <option value="defensive">Defensiva</option>
                        <option value="counter">Contra-ataque</option>
                      </select>
                    </label>
                    {me && me.team.length < 5 && (
                      <button
                        className="secondary"
                        disabled={!connected}
                        onClick={() => command({ type: "complete_team" })}
                      >
                        Completar minhas vagas com reservas
                      </button>
                    )}
                    {host && (
                      <button
                        className="primary"
                        disabled={
                          !connected ||
                          preparing ||
                          room.members.some((m) => m.team.length !== 5)
                        }
                        onClick={() => command({ type: "start_tournament" })}
                      >
                        {preparing ? "Preparando campeonato…" : "Iniciar campeonato ↗"}
                      </button>
                    )}
                  </div>
                </div>
              )}
            </section>
          ) : (
            auction && (
              <div className="draft-grid">
                <section className="auction-stage panel">
                  <div className="stage-heading">
                    <span className="live">
                      <span /> AO VIVO
                    </span>
                    <span>
                      {room.round_name} <b>·</b>{" "}
                      {room.settings.cards_per_round - room.cards_left}/
                      {room.settings.cards_per_round} cartas
                    </span>
                  </div>
                  <div className="card-area" key={auction.id}>
                    <div className="card-watermark">
                      THE
                      <br />
                      NEXT
                      <br />
                      LEGEND
                    </div>
                    <Card player={auction.player} hideOverall={room.settings.hide_overall} />
                  </div>
                  <PhotoCredit player={auction.player} />
                  {!room.settings.hide_overall && <p className="rating-note">
                    Nota geral: OVR {auction.player.overall} · dados da planilha
                    fornecida
                  </p>}
                </section>
                <aside>
                  <section className="bid-panel panel">
                    <div className="bid-title">
                      <span className="eyebrow">NA DISPUTA</span>
                      <div className={`timer ${seconds <= 5 ? "urgent" : ""}`}>
                        ◷ {seconds}s
                      </div>
                    </div>
                    <small className="muted">MAIOR LANCE ATUAL</small>
                    <div className="bid-value">
                      {auction.bid}
                      <span>moedas</span>
                    </div>
                    <div className="leader">
                      {leader ? (
                        <>
                          <span className="dot" />
                          <b>{leader.name}</b> está na frente
                        </>
                      ) : (
                        "A primeira oferta pode ser sua."
                      )}
                    </div>
                    <div className="bid-controls">
                      <label htmlFor="bid">Seu lance</label>
                      <div>
                        <button
                          aria-label="Diminuir lance"
                          onClick={() =>
                            setBid((v) =>
                              Math.max(
                                minimum,
                                v - room.settings.bid_increment,
                              ),
                            )
                          }
                        >
                          −
                        </button>
                        <input
                          id="bid"
                          type="number"
                          min={minimum}
                          max={me?.coins}
                          value={bid}
                          onChange={(e) => setBid(Number(e.target.value))}
                        />
                        <button
                          aria-label="Aumentar lance"
                          onClick={() =>
                            setBid((v) => v + room.settings.bid_increment)
                          }
                        >
                          +
                        </button>
                      </div>
                    </div>
                    <button
                      className="primary"
                      disabled={
                        !connected ||
                        !eligible ||
                        seconds === 0 ||
                        bid > (me?.coins || 0) ||
                        bid < minimum ||
                        !Number.isInteger(bid)
                      }
                      onClick={() => send("bid", auction)}
                    >
                      Fazer lance <span>↗</span>
                    </button>
                    <button
                      className="pass"
                      disabled={
                        !connected ||
                        !eligible ||
                        seconds === 0 ||
                        auction.leader === me?.id
                      }
                      onClick={() => send("pass", auction)}
                    >
                      Passar esta carta →
                    </button>
                    <p className="bid-help">
                      {me && me.team.some((s) => s.slot === room.round)
                        ? "Vaga preenchida. Prepare-se para a próxima rodada."
                        : auction.passed.includes(me?.id || "")
                          ? "Você passou. Aguarde a próxima carta."
                          : "Um novo lance reinicia o tempo. Passar vale somente para esta carta."}
                    </p>
                  </section>
                  <section className="managers panel">
                    <div className="section-label">
                      MANAGERS <span>{room.members.length} TIMES</span>
                    </div>
                    {room.members.map((member, i) => (
                      <div className="manager" key={member.id}>
                        <span className={`avatar color-${i}`}>
                          {member.name.slice(0, 2).toUpperCase()}
                        </span>
                        <div>
                          <b>
                            {member.name} {member.is_bot && <small>BOT</small>}
                            {member.id === me?.id && <small>VOCÊ</small>}
                          </b>
                          <span>
                            {member.connected ? "●" : "○"} {member.team.length}
                            /5 jogadores
                          </span>
                        </div>
                        <strong>
                          {member.coins}
                          <small> ◈</small>
                        </strong>
                      </div>
                    ))}
                  </section>
                </aside>
              </div>
            )
          )}
          {room.phase === "lobby" && tab === "draft" && (
            <RoomSettings
              settings={room.settings}
              host={host}
              connected={connected}
              command={command}
            />
          )}
          {room.history.length > 0 && tab === "draft" && (
            <section className="history">
              <span className="eyebrow">ÚLTIMAS CARTAS</span>
              {room.history
                .slice(-4)
                .reverse()
                .map((h, i) => (
                  <div key={i}>
                    <b>{h.player}</b>
                    <span>
                      {h.winner
                        ? `${room.members.find((m) => m.id === h.winner)?.name} · ${h.price} moedas`
                        : "Sem ofertas"}
                    </span>
                  </div>
                ))}
            </section>
          )}
        </main>
      )}
      <footer>
        <span>
          FOOTBALL DRAFT <b>© 2026</b>
        </span>
        <span>Creator: Diegoat TN</span>
        <button className="text-button" onClick={() => setAdmin(true)}>
          Administração
        </button>
        <button className="text-button" onClick={() => setCredits(true)}>
          Créditos · v0.5.2
        </button>
      </footer>
      {credits && <Credits onClose={() => setCredits(false)} />}
      {admin && <AdminPanel onClose={() => setAdmin(false)} />}
    </div>
  );
}
