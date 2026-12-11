import { useEffect, useRef, useState } from "react";
import type { Award, Command, Room } from "../types";
import PlayerPhoto, { PhotoCredit } from "./PlayerPhoto";
import MatchPitch from "./MatchPitch";
import MatchClock from "./MatchClock";

const periods: Record<string, string> = {
  first_half: "Primeiro tempo",
  first_half_stoppage: "Acréscimos do primeiro tempo",
  second_half: "Segundo tempo",
  second_half_stoppage: "Acréscimos do segundo tempo",
  extra_first_half: "Prorrogação · 1º tempo",
  extra_second_half: "Prorrogação · 2º tempo",
  shootout: "Disputa de pênaltis",
};

const important = new Set([
  "goal",
  "save",
  "woodwork",
  "penalty_awarded",
  "yellow_card",
  "red_card",
  "halftime",
  "extra_time_start",
  "shootout_start",
  "shootout_kick",
  "fulltime",
  "kickoff",
  "stoppage_time",
]);
const statLabels: [string, string][] = [
  ["possession_pct", "Posse (%)"],
  ["shots", "Finalizações"],
  ["shots_on_target", "Chutes no gol"],
  ["completed_passes", "Passes completos"],
  ["tackles", "Desarmes"],
  ["interceptions", "Interceptações"],
  ["corners", "Escanteios"],
  ["saves", "Defesas"],
  ["fouls", "Faltas"],
  ["yellow_cards", "Amarelos"],
  ["red_cards", "Vermelhos"],
  ["blocks", "Bloqueios"],
  ["distance_metres", "Distância (m)"],
];

export default function TournamentView({
  room,
  host,
  command,
  connected,
}: {
  room: Room;
  host: boolean;
  command: Command;
  connected: boolean;
}) {
  const tournament = room.tournament!;
  const [selected, setSelected] = useState<number | null>(null);
  const [sound, setSound] = useState(false);
  const audio = useRef<AudioContext | null>(null);
  const seen = useRef<string | null>(null);
  const index = selected ?? tournament.current;
  const match = tournament.matches[index];
  const lastGoal = match.events.filter((e) => e.type === "goal").at(-1);
  const goalPlayer = match.teams
    .flatMap((t) => t.players)
    .find((p) => p.id === lastGoal?.player_id);
  useEffect(() => {
    const current = tournament.matches[tournament.current];
    const goal = current.events.filter((e) => e.type === "goal").at(-1);
    const key = goal ? `${tournament.current}:${goal.id}` : null;
    if (
      sound &&
      room.settings.sound_effects &&
      key &&
      key !== seen.current &&
      audio.current
    ) {
      const ctx = audio.current;
      const oscillator = ctx.createOscillator(),
        gain = ctx.createGain();
      oscillator.connect(gain);
      gain.connect(ctx.destination);
      oscillator.frequency.setValueAtTime(440, ctx.currentTime);
      oscillator.frequency.exponentialRampToValueAtTime(
        880,
        ctx.currentTime + 0.15,
      );
      gain.gain.setValueAtTime(0.08, ctx.currentTime);
      gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.4);
      oscillator.start();
      oscillator.stop(ctx.currentTime + 0.4);
    }
    seen.current = key;
  }, [tournament, sound, room.settings.sound_effects]);
  useEffect(
    () => () => {
      void audio.current?.close();
    },
    [],
  );
  function award(title: string, row: Award | null, value: string) {
    return (
      <article className="award panel">
        <small>{title}</small>
        {row ? (
          <>
            <PlayerPhoto player={row.player} />
            <h3>{row.player.name}</h3>
            <p>
              {row.manager} · {value}
            </p>
            <PhotoCredit player={row.player} />
          </>
        ) : (
          <p>Nenhum registro nesta edição.</p>
        )}
      </article>
    );
  }
  const champion = room.members.find((m) => m.id === tournament.champion_id);
  const vice = room.members.find((m) => m.id === tournament.runner_up_id);
  const visibleEvents = match.events.filter(
    (e) =>
      e.type !== "minute_end" &&
      (room.settings.detailed_events || important.has(e.type)),
  );
  const latest = visibleEvents.at(-1);
  return (
    <section className="tournament-view">
      {tournament.completed && (
        <div className="champion panel">
          <div className="eyebrow">CAMPEÃO FOOTBALL DRAFT</div>
          <h2>✦ {champion?.name}</h2>
          <p>Vice-campeão: {vice?.name}</p>
          <p className="creator">Creator: Diegoat TN</p>
        </div>
      )}
      <div className="bracket">
        {tournament.matches.map((m, i) => (
          <button
            key={i}
            className={`panel ${index === i ? "selected" : ""}`}
            onClick={() => setSelected(i)}
          >
            <small>
              {m.title} ·{" "}
              {m.finished
                ? "ENCERRADA"
                : i === tournament.current
                  ? "AO VIVO"
                  : "EM BREVE"}
            </small>
            {m.teams.map((t) => (
              <span key={t.id}>
                {t.name}
                <b>
                  {m.score[t.id]}
                  {m.shootout ? ` (${m.shootout[t.id]})` : ""}
                </b>
              </span>
            ))}
          </button>
        ))}
        {tournament.matches.length === 2 && (
          <div className="panel waiting-final">
            <small>FINAL</small>
            <p>Vencedores das semifinais</p>
          </div>
        )}
      </div>
      <div className="playback panel">
        <div>
          <b>{match.title}</b>
          <small>
            Resultado calculado pelo servidor; reprodução sincronizada.
          </small>
        </div>
        <div className="playback-actions">
          {selected !== null && (
            <button className="secondary" onClick={() => setSelected(null)}>
              Acompanhar ao vivo
            </button>
          )}
          <label>
            Velocidade
            <select
              value={tournament.speed}
              disabled={!host || !connected || tournament.completed}
              onChange={(e) =>
                command({ type: "playback_speed", value: e.target.value })
              }
            >
              <option value="slow">Lenta</option>
              <option value="normal">Normal</option>
              <option value="fast">Rápida</option>
              <option value="instant">Instantânea</option>
            </select>
          </label>
          {room.settings.sound_effects && (
            <button
              className="secondary"
              onClick={() => {
                if (!audio.current) audio.current = new AudioContext();
                void audio.current.resume();
                setSound((v) => !v);
              }}
            >
              {sound ? "Silenciar" : "Ativar áudio"}
            </button>
          )}
        </div>
      </div>
      <div className="scoreboard panel">
        <div>
          <span>{match.teams[0].name}</span>
          <strong>{match.score[match.teams[0].id]}</strong>
        </div>
        <div className="match-clock">
          {match.replay ? (
            <MatchClock match={match} />
          ) : (
            <b>{match.finished ? "FIM" : `${match.minute}′`}</b>
          )}
          <small>
            {periods[match.events.at(-1)?.period || ""] || "Aguardando início"}
          </small>
          {match.shootout && (
            <span>
              Pênaltis {match.shootout[match.teams[0].id]} ×{" "}
              {match.shootout[match.teams[1].id]}
            </span>
          )}
        </div>
        <div>
          <strong>{match.score[match.teams[1].id]}</strong>
          <span>{match.teams[1].name}</span>
        </div>
      </div>
      <MatchPitch match={match} speed={tournament.speed} hideOverall={room.settings.hide_overall} />
      <div className="match-layout">
        <section className="panel narration">
          <div className="eyebrow">CENTRAL DA PARTIDA</div>
          <div className="latest-event" aria-live="polite">
            {latest
              ? `${latest.minute}′ — ${latest.text}`
              : "Os times estão entrando em campo."}
          </div>
          {goalPlayer && (
            <div className="goal-highlight">
              <PlayerPhoto player={goalPlayer} />
              <div>
                <small>ÚLTIMO GOL</small>
                <h3>{goalPlayer.name}</h3>
                <PhotoCredit player={goalPlayer} />
              </div>
            </div>
          )}
          <div
            className="event-history"
            role="log"
            aria-label="Histórico da partida"
          >
            {visibleEvents
              .slice()
              .reverse()
              .map((e) => (
                <p className={`event-${e.type}`} key={e.id}>
                  <time>{e.minute}′</time>
                  <span>{e.text}</span>
                </p>
              ))}
          </div>
        </section>
        <aside>
          <section className="panel match-stats">
            <h3>O jogo em números</h3>
            {statLabels.map(([key, label]) => (
              <div key={key}>
                <b>{match.stats.teams[match.teams[0].id][key]}</b>
                <span>{label}</span>
                <b>{match.stats.teams[match.teams[1].id][key]}</b>
              </div>
            ))}
          </section>
          <section className="panel match-lineups">
            <h3>Escalações</h3>
            {match.teams.map((t) => (
              <div key={t.id}>
                <h4>{t.name}</h4>
                <small>
                  Tática:{" "}
                  {
                    (
                      {
                        balanced: "Equilibrada",
                        attacking: "Ofensiva",
                        defensive: "Defensiva",
                        counter: "Contra-ataque",
                      } as Record<string, string>
                    )[t.tactic]
                  }
                </small>
                {t.players.some((p) => p.simulation_profile) && (
                  <p className="muted">
                    Atributos ausentes: estimativas por overall e posição, sem
                    notas oficiais. Toque no atleta para consultar.
                  </p>
                )}
                {t.players.map((p) => (
                  <div className="lineup-player" key={p.id}>
                    <PlayerPhoto player={p} />
                    <details>
                      <summary>
                        {p.shirt_number ? `#${p.shirt_number} · ` : ""}
                        {p.position} · {p.name}
                      </summary>
                      {p.set_piece_priority && (
                        <small>
                          Preferência em faltas, pênaltis e escanteios.
                        </small>
                      )}
                      {p.simulation_profile &&
                        Object.entries(p.simulation_profile.values).map(
                          ([key, value]) => (
                            <small key={key}>
                              {(
                                {
                                  pace: "Velocidade",
                                  acceleration: "Aceleração",
                                  finishing: "Finalização",
                                  passing: "Passe",
                                  dribbling: "Drible",
                                  defending: "Defesa",
                                  physical: "Físico",
                                  positioning: "Posicionamento",
                                  reflexes: "Reflexos",
                                  stamina: "Resistência",
                                  aerial: "Jogo aéreo",
                                  free_kicks: "Faltas",
                                  penalties: "Pênaltis",
                                  corners: "Escanteios",
                                } as Record<string, string>
                              )[key] || key}
                              : {value} ·{" "}
                              {p.simulation_profile!.sources[key] ===
                              "estimated"
                                ? "estimativa"
                                : "cadastrado pelo administrador"}
                            </small>
                          ),
                        )}
                    </details>
                    {!room.settings.hide_overall && <b>{p.overall}</b>}
                  </div>
                ))}
              </div>
            ))}
          </section>
        </aside>
      </div>
      <section className="panel individual-stats">
        <h3>Estatísticas individuais</h3>
        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                {[
                  "Jogador",
                  "Gols",
                  "Assist.",
                  "Chutes",
                  "Defesas",
                  "Desarmes",
                  "Amar.",
                  "Verm.",
                ].map((v) => (
                  <th key={v}>{v}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {Object.values(match.stats.players).map((p) => (
                <tr key={p.player_id}>
                  <td>{p.name}</td>
                  {[
                    "goals",
                    "assists",
                    "shots",
                    "saves",
                    "tackles",
                    "yellow_cards",
                    "red_cards",
                  ].map((k) => (
                    <td key={k}>{p[k]}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
      {tournament.awards && (
        <>
          <div className="awards-grid">
            {award(
              "ARTILHEIRO",
              tournament.awards.top_scorer,
              `${tournament.awards.top_scorer?.stats.goals} gols`,
            )}
            {award(
              "LÍDER DE ASSISTÊNCIAS",
              tournament.awards.top_assister,
              `${tournament.awards.top_assister?.stats.assists} assistências`,
            )}
            {award(
              "MELHOR GOLEIRO",
              tournament.awards.best_keeper,
              `${tournament.awards.best_keeper?.stats.saves} defesas`,
            )}
            {award(
              "MELHOR JOGADOR",
              tournament.awards.best_player,
              `${tournament.awards.best_player?.performance} pontos`,
            )}
          </div>
          <section className="panel individual-stats">
            <h3>Estatísticas do campeonato</h3>
            <p className="muted">
              Desempenho: gols × 5 + assistências × 3 + defesas × 1,5 + desarmes
              + interceptações + passes completos × 0,05 − vermelhos × 3.
              Goleiro premiado pelo total de defesas. Empates em artilharia e
              assistências usam o ID como desempate.
            </p>
            <div className="table-scroll">
              <table>
                <thead>
                  <tr>
                    {[
                      "Jogador",
                      "Manager",
                      "Gols",
                      "Assist.",
                      "Chutes",
                      "Defesas",
                      "Faltas",
                      "Amar.",
                      "Verm.",
                      "Pontos",
                    ].map((v) => (
                      <th key={v}>{v}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {tournament.awards.leaderboard.map((row) => (
                    <tr key={row.player.id}>
                      <td>{row.player.name}</td>
                      <td>{row.manager}</td>
                      {[
                        "goals",
                        "assists",
                        "shots",
                        "saves",
                        "fouls",
                        "yellow_cards",
                        "red_cards",
                      ].map((k) => (
                        <td key={k}>{row.stats[k]}</td>
                      ))}
                      <td>{row.performance}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </>
      )}
    </section>
  );
}
