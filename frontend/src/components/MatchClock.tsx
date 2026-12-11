import type { Match } from "../types";
import { formatClock, useMatchClock } from "../simulation/clock";
export default function MatchClock({ match }: { match: Match }) {
  const key = match.teams.map((t) => t.id).join(":");
  const seconds = useMatchClock(key, match.finished ? match.minute * 60 : 0);
  return (
    <b className="continuous-clock">
      {match.finished ? "FIM · " : ""}
      {formatClock(seconds)}
    </b>
  );
}
