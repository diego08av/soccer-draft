import type { Player } from "../types";
import PlayerPhoto from "./PlayerPhoto";

export const positions: Record<string, string> = {
  GK: "Goleiro",
  DEF: "Defensor",
  MID: "Meio-campista",
  FWD: "Atacante",
};

export const labels: Record<string, string> = {
  finishing: "Finalização",
  passing: "Passe",
  dribbling: "Drible",
  pace: "Velocidade",
  defending: "Defesa",
  physical: "Físico",
  positioning: "Posicionamento",
  stamina: "Resistência",
  reflexes: "Reflexos",
  aerial: "Jogo aéreo",
};

export default function PlayerCard({ player, hideOverall = false }: { player: Player; hideOverall?: boolean }) {
  return (
    <div className="player-card">
      <div className="card-top">
        <div>
          <b>{hideOverall ? "?" : player.overall}</b>
          <span>{player.position}</span>
        </div>
        <span className="card-edition">
          FD
          <br />
          ORIGINALS
        </span>
      </div>
      <PlayerPhoto player={player} />
      <div className="card-name">
        <small>
          {player.nationality} · {player.club}
        </small>
        <h2>{player.name}</h2>
        <span>{positions[player.position]}</span>
      </div>
      <div className="card-stats">
        <span className="overall-only-note">
          {player.group || "FOOTBALL DRAFT"}{!hideOverall && ` · OVR ${player.overall}`}
        </span>
      </div>
    </div>
  );
}
