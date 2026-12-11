import { useEffect, useRef, useState } from "react";
import type { Match, PitchFrame } from "../types";

type Point = [number, number];
type Pose = { players: Record<string, Point>; ball: Point };
const seconds: Record<string, number> = {
  slow: 2,
  normal: 1,
  fast: 0.25,
  instant: 0,
};

function target(match: Match, frame?: PitchFrame): Pose {
  const players: Record<string, Point> = {};
  match.teams.forEach((team, index) => {
    let forward = 0;
    const direction = (index === 0) !== !!frame?.pitch.flipped ? 1 : -1;
    team.players.forEach((player) => {
      let [x, y] =
        player.position === "GK"
          ? [7, 32]
          : player.position === "DEF"
            ? [24, 32]
            : player.position === "MID"
              ? [43, 32]
              : [63, forward++ === 0 ? 19 : 45];
      if (direction < 0) {
        x = 100 - x;
        y = 64 - y;
      }
      if (player.position !== "GK" && frame) {
        x = Math.max(
          4,
          Math.min(96, x + direction * (8 + Math.sin(frame.id * 0.6 + x) * 5)),
        );
        y = Math.max(4, Math.min(60, y + Math.sin(frame.id * 0.7 + y) * 6));
      }
      players[player.id] = frame?.pitch.actors[player.id] || [x, y];
    });
  });
  return { players, ball: frame?.pitch.ball || [50, 32] };
}

export default function MatchPitch({
  match,
  speed,
  hideOverall,
}: {
  match: Match;
  speed: string;
  hideOverall?: boolean;
}) {
  const frames = match.pitch_frames || [];
  const key = `${match.teams.map((t) => t.id).join(":")}:${frames.at(-1)?.id ?? -1}`;
  const [pose, setPose] = useState<Pose>(() => target(match, frames.at(-1)));
  const [current, setCurrent] = useState<PitchFrame | undefined>(frames.at(-1));
  const poseRef = useRef(pose);
  const identity = useRef(match.teams.map((t) => t.id).join(":"));
  useEffect(() => {
    let raf = 0,
      stopped = false;
    const id = match.teams.map((t) => t.id).join(":");
    if (identity.current !== id) {
      poseRef.current = target(match);
      identity.current = id;
    }
    const reduced = window.matchMedia(
      "(prefers-reduced-motion: reduce)",
    ).matches;
    if (!frames.length || speed === "instant" || reduced || match.finished) {
      const final = target(match, frames.at(-1));
      poseRef.current = final;
      setPose(final);
      setCurrent(frames.at(-1));
      return;
    }
    const duration = Math.max(
      75,
      Math.min(650, ((seconds[speed] || 1) * 1000) / frames.length),
    );
    let index = 0,
      start: number | undefined,
      from = poseRef.current;
    let destination = target(match, frames[index]);
    setCurrent(frames[index]);
    function animate(timestamp: number) {
      if (stopped) return;
      start ??= timestamp;
      const progress = Math.min(1, (timestamp - start) / duration);
      const eased = progress * (2 - progress);
      const lerp = (a: Point, b: Point): Point => [
        a[0] + (b[0] - a[0]) * eased,
        a[1] + (b[1] - a[1]) * eased,
      ];
      const next: Pose = {
        ball: lerp(from.ball, destination.ball),
        players: {},
      };
      for (const [pid, point] of Object.entries(destination.players))
        next.players[pid] = lerp(from.players[pid] || point, point);
      poseRef.current = next;
      setPose(next);
      if (progress === 1) {
        index++;
        if (index >= frames.length) return;
        from = next;
        start = timestamp;
        destination = target(match, frames[index]);
        setCurrent(frames[index]);
      }
      raf = requestAnimationFrame(animate);
    }
    raf = requestAnimationFrame(animate);
    return () => {
      stopped = true;
      cancelAnimationFrame(raf);
    };
  }, [key, speed, match.finished]);
  const dismissed = new Set(current?.pitch.dismissed || []);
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
            : `${current?.minute || match.minute}′ · BOLA ROLANDO`}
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
          Partida vista de cima: movimentos derivados dos acontecimentos do
          jogo.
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
            if (dismissed.has(player.id)) return null;
            const point = pose.players[player.id] || [50, 32];
            return (
              <g
                key={player.id}
                transform={`translate(${point[0]} ${point[1]})`}
                className="pitch-player"
              >
                <title>
                  {index + 1} · {player.name} · {team.name}
                  {!hideOverall && ` · OVR ${player.overall}`}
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
                  {index + 1}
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
        {current?.type === "goal" && (
          <g>
            <rect
              x="32"
              y="23"
              width="36"
              height="15"
              rx="2"
              fill="#102b21e8"
            />
            <text
              x="50"
              y="32.8"
              textAnchor="middle"
              fontSize="7"
              fontWeight="800"
              fill="#d4f777"
            >
              GOOOL!
            </text>
          </g>
        )}
      </svg>
      <p
        className={`pitch-comment ${current?.type === "goal" ? "pitch-goal" : ""}`}
        aria-live="off"
      >
        {current?.text ||
          (match.finished ? "Fim de jogo." : "Os times estão se posicionando.")}
        <small>
          Visão tática simplificada ·{" "}
          {speed === "instant"
            ? "resultado instantâneo"
            : "reprodução dos lances"}
        </small>
      </p>
    </section>
  );
}
