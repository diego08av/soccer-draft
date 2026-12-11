import { useEffect, useRef, useState } from "react";
import type { Match } from "../types";
import LegacyMatchPitch from "./LegacyMatchPitch";
import { ReplayBuffer, type Pose } from "../simulation/replay";
import { formatClock, publishClock } from "../simulation/clock";

export default function MatchPitch(props: { match: Match; speed: string; hideOverall?: boolean }) {
  return props.match.replay ? (
    <ContinuousPitch {...props} />
  ) : (
    <LegacyMatchPitch {...props} />
  );
}

function ContinuousPitch({ match, speed, hideOverall }: { match: Match; speed: string; hideOverall?: boolean }) {
  const replay = match.replay!;
  const identity = match.teams.map((t) => t.id).join(":");
  // Server windows arrive once a second. Keep more than one interval in reserve
  // so variable mobile latency does not exhaust the animation between packets.
  const buffer = useRef(new ReplayBuffer(1.25));
  const firstFrame = useRef(true);
  const live = useRef({ speed, finished: match.finished, rate: replay.rate });
  live.current = { speed, finished: match.finished, rate: replay.rate };
  const [pose, setPose] = useState<Pose>({
    players: {},
    ball: [50, 32],
    states: {},
    clockSeconds: 0,
  });
  useEffect(() => {
    buffer.current = new ReplayBuffer(1.25);
    firstFrame.current = true;
  }, [identity]);
  useEffect(() => {
    buffer.current.push(replay.frames);
  }, [identity, replay.to_time]);
  useEffect(() => {
    let raf = 0,
      last = 0;
    const reduced = window.matchMedia(
      "(prefers-reduced-motion: reduce)",
    ).matches;
    const animate = (now: number) => {
      const delta = last ? Math.min(0.1, (now - last) / 1000) : 0;
      last = now;
      const rate =
        live.current.rate ??
        { slow: 0.5, normal: 1, fast: 2, instant: 0 }[live.current.speed] ??
        1;
      const instant = live.current.speed === "instant" || reduced;
      const next = buffer.current.advance(delta, rate, instant);
      if (next) {
        const shown = publishClock(
          identity,
          next.clockSeconds,
          instant || firstFrame.current,
        );
        firstFrame.current = false;
        setPose({ ...next, clockSeconds: shown });
      }
      raf = requestAnimationFrame(animate);
    };
    raf = requestAnimationFrame(animate);
    return () => cancelAnimationFrame(raf);
  }, [identity]);
  const states = pose.states;
  const current = match.events
    .filter(
      (e) => (e.time ?? 0) <= buffer.current.time && e.type !== "minute_end",
    )
    .at(-1);
  return (
    <section
      className="match-pitch panel"
      aria-label="Campo da partida visto de cima"
    >
      <div className="pitch-heading">
        <span className="eyebrow">VISÃO DO CAMPO</span>
        <span>
          {match.finished
            ? "ENCERRADO"
            : `${formatClock(pose.clockSeconds)} · BOLA ROLANDO`}
        </span>
      </div>
      <div className="pitch-teams">
        <span>
          <i className="home-kit" />
          {match.teams[0].name}
        </span>
        <span>
          {match.teams[1].name}
          <i className="away-kit" />
        </span>
      </div>
      <svg
        viewBox="-5 -6 110 76"
        role="img"
        aria-label={`Campo com jogadores de ${match.teams[0].name} e ${match.teams[1].name}`}
      >
        <title>
          Futebol 2D: posições calculadas continuamente pelo servidor.
        </title>
        <rect x="-5" y="-6" width="110" height="76" rx="3" fill="#102b21" />
        {Array.from({ length: 10 }, (_, i) => (
          <rect
            key={i}
            x={i * 10}
            y="0"
            width="10"
            height="64"
            fill={i % 2 ? "#20543b" : "#255d41"}
          />
        ))}
        <g fill="none" stroke="#e0efd1" strokeOpacity=".55" strokeWidth=".35">
          <rect width="100" height="64" />
          <path d="M50 0V64" />
          <circle cx="50" cy="32" r="9.15" />
          <rect x="0" y="12" width="16.5" height="40" />
          <rect x="83.5" y="12" width="16.5" height="40" />
          <rect x="0" y="22.8" width="5.5" height="18.4" />
          <rect x="94.5" y="22.8" width="5.5" height="18.4" />
          <rect x="-2.5" y="28.3" width="2.5" height="7.4" />
          <rect x="100" y="28.3" width="2.5" height="7.4" />
          <circle cx="11" cy="32" r=".35" fill="#e0efd1" />
          <circle cx="89" cy="32" r=".35" fill="#e0efd1" />
          <circle cx="50" cy="32" r=".35" fill="#e0efd1" />
        </g>
        {match.teams.flatMap((team, teamIndex) =>
          team.players.map((player, index) => {
            if (!pose.players[player.id]) return null;
            const point = pose.players[player.id] || [50, 32];
            return (
              <g
                key={player.id}
                transform={`translate(${point[0]} ${point[1]})`}
                className="pitch-player"
              >
                <title>
                  {states[player.id] || "POSITIONING"} ·{" "}
                  {player.shirt_number || index + 1} · {player.name} ·{" "}
                  {team.name}{!hideOverall && ` · OVR ${player.overall}`}
                </title>
                {current?.player_id === player.id && (
                  <circle
                    r="3.6"
                    fill="none"
                    stroke="#fff"
                    strokeOpacity=".65"
                    strokeWidth=".35"
                  />
                )}
                <circle
                  r="2.6"
                  fill={teamIndex === 0 ? "#d4f777" : "#f4a36a"}
                  stroke={player.position === "GK" ? "#fff" : "#14251c"}
                  strokeWidth=".5"
                />
                <text
                  y=".85"
                  textAnchor="middle"
                  fontSize="2.5"
                  fontWeight="700"
                  fill="#15221a"
                >
                  {player.shirt_number || index + 1}
                </text>
                <text
                  y="5.8"
                  textAnchor="middle"
                  fontSize="2.1"
                  fill="#fff"
                  stroke="#102b21"
                  strokeWidth=".6"
                  paintOrder="stroke"
                >
                  {player.name.length > 18
                    ? player.name.split(" ").at(-1)
                    : player.name}
                </text>
              </g>
            );
          }),
        )}
        <g
          transform={`translate(${pose.ball[0]} ${pose.ball[1]})`}
          className="pitch-ball"
        >
          <circle cy=".6" r="1.3" fill="#0005" />
          <circle r="1.05" fill="#fff" stroke="#17291d" strokeWidth=".3" />
          <circle r=".3" fill="#26362c" />
        </g>
      </svg>
      <p
        className={`pitch-comment ${current?.type === "goal" ? "pitch-goal" : ""}`}
        aria-live="off"
      >
        {current?.text ||
          (match.finished ? "Fim de jogo." : "Os times estão se posicionando.")}
        <small>
          Futebol 2D contínuo ·{" "}
          {speed === "instant"
            ? "resultado instantâneo"
            : "simulação física · IA local"}
        </small>
      </p>
    </section>
  );
}
