import type { Player } from "../types";

/** HTTP failure and missing authorization both fall back to the local silhouette. */
export default function PlayerPhoto({
  player,
  className = "",
}: {
  player: Player;
  className?: string;
}) {
  return (
    <img
      className={className}
      src={player.image_path || "/placeholder.svg"}
      alt={
        player.image_path === "/placeholder.svg"
          ? `Silhueta ilustrativa de ${player.name}`
          : player.name
      }
      title={
        player.image_author
          ? `${player.image_author} · ${player.image_license}`
          : "Ilustração original Football Draft"
      }
      loading="lazy"
      onError={(e) => {
        if (!e.currentTarget.src.endsWith("/placeholder.svg"))
          e.currentTarget.src = "/placeholder.svg";
      }}
    />
  );
}

export function PhotoCredit({ player }: { player: Player }) {
  if (player.image_credit_status === "pending")
    return (
      <small className="photo-credit">
        Foto fornecida pelo administrador · créditos pendentes.{" "}
        {player.image_source && (
          <a href={player.image_source} target="_blank" rel="noreferrer">
            Fonte registrada
          </a>
        )}
      </small>
    );
  if (!player.image_source) return null;
  return (
    <small className="photo-credit">
      <a href={player.image_source} target="_blank" rel="noreferrer">
        Foto: {player.image_author}
      </a>{" "}
      ·{" "}
      <a href={player.image_license_url} target="_blank" rel="noreferrer">
        {player.image_license}
      </a>{" "}
      · {player.image_changes}
    </small>
  );
}
