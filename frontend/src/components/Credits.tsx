import { useEffect, useState } from "react";

type Photo = {
  source: string;
  author: string;
  license: string;
  license_url: string;
  changes: string;
  available: boolean;
  wikidata_id: string;
  player_name?: string;
  credit_status?: string;
};
export default function Credits({ onClose }: { onClose: () => void }) {
  const [photos, setPhotos] = useState<Record<string, Photo>>({});
  const [error, setError] = useState("");
  useEffect(() => {
    void fetch("/api/media-credits")
      .then((r) => {
        if (!r.ok) throw new Error();
        return r.json();
      })
      .then(setPhotos)
      .catch(() =>
        setError(
          "Não foi possível carregar os créditos das fotos. Confira a conexão com o backend.",
        ),
      );
    function close(event: KeyboardEvent) {
      if (event.key === "Escape") onClose();
    }
    window.addEventListener("keydown", close);
    return () => window.removeEventListener("keydown", close);
  }, []);
  return (
    <div className="modal-backdrop">
      <section
        className="credits-modal panel"
        role="dialog"
        aria-modal="true"
        aria-labelledby="credits-title"
      >
        <button
          className="close"
          onClick={onClose}
          aria-label="Fechar créditos"
        >
          ×
        </button>
        <div className="eyebrow">CRÉDITOS / VERSÃO 0.5.2</div>
        <h2 id="credits-title">FOOTBALL DRAFT</h2>
        <p className="creator">Creator: Diegoat TN</p>
        <p>Um draft entre amigos. Cada lance, uma nova história.</p>
        <h3>Dados e avaliações</h3>
        <p>
          Catálogo único fornecido pelo criador: 170 jogadores, sendo 120 do
          grupo Mundial e 50 do grupo Brasileirão. Atributos ausentes são
          estimados por overall e posição e identificados na escalação. Os dados
          da planilha e as estimativas não são apresentados como ratings
          oficiais da EA SPORTS.
        </p>
        <h3>Imagens</h3>
        <p>
          Silhueta original: CC0. Fotos locais fornecidas pelo administrador são
          identificadas por jogador. Quando autor ou licença não foram
          informados, os créditos aparecem como pendentes.
        </p>
        {error && <p role="alert">{error}</p>}
        {Object.entries(photos).map(([id, p]) => (
          <article className="credit-entry" key={id}>
            {p.source ? (
              <a href={p.source} target="_blank" rel="noreferrer">
                {p.author}
              </a>
            ) : (
              <span>{p.author}</span>
            )}{" "}
            ·{" "}
            {p.license_url ? (
              <a href={p.license_url} target="_blank" rel="noreferrer">
                {p.license}
              </a>
            ) : (
              <span>{p.license}</span>
            )}
            <small>
              {id} / {p.player_name || p.wikidata_id} ·{" "}
              {p.available
                ? "Arquivo local disponível"
                : "Download indisponível; usando silhueta"}
              . {p.changes}
              {p.credit_status === "pending"
                ? " Créditos pendentes de informação pelo administrador."
                : ""}
            </small>
          </article>
        ))}
        <button className="primary" onClick={onClose}>
          Voltar ao jogo →
        </button>
      </section>
    </div>
  );
}
