import type { Command, Settings } from "../types";

export default function RoomSettings({
  settings,
  host,
  connected,
  command,
}: {
  settings: Settings;
  host: boolean;
  connected: boolean;
  command: Command;
}) {
  const select = (
    key: keyof Settings,
    label: string,
    options: [number | string, string][],
  ) => (
    <label>
      {label}
      <select
        value={String(settings[key])}
        onChange={(e) =>
          command({
            type: "settings",
            settings: {
              [key]:
                typeof settings[key] === "number"
                  ? Number(e.target.value)
                  : e.target.value,
            },
          })
        }
      >
        {options.map(([value, title]) => (
          <option
            key={value}
            value={value}
            disabled={
              key === "cards_per_round" &&
              Number(value) < (settings.participants === 2 ? 2 : 4)
            }
          >
            {title}
          </option>
        ))}
      </select>
    </label>
  );
  const toggle = (key: keyof Settings, title: string) => (
    <label className="setting-toggle">
      <input
        type="checkbox"
        checked={Boolean(settings[key])}
        onChange={(e) =>
          command({ type: "settings", settings: { [key]: e.target.checked } })
        }
      />
      {title}
    </label>
  );
  return (
    <section className="settings-panel panel">
      <div className="section-label">
        CONFIGURAÇÕES DA SALA{" "}
        <span>
          {host ? "VOCÊ É O ANFITRIÃO" : "CONTROLADAS PELO ANFITRIÃO"}
        </span>
      </div>
      <fieldset disabled={!host || !connected}>
        <legend>Draft</legend>
        <div className="settings-grid">
          {select("catalog_mode", "Jogadores disponíveis", [
            ["world", "Craques mundiais"],
            ["brazil", "Craques Brasileirão"],
            ["all", "Todos"],
          ])}
          {select("participants", "Pessoas na sala", [
            [2, "2 pessoas · final direta"],
            [3, "3 pessoas + 1 bot"],
            [4, "4 pessoas"],
          ])}
          {select(
            "starting_coins",
            "Moedas iniciais",
            [30, 50, 75, 100].map((n) => [n, `${n} moedas`]),
          )}
          {select(
            "auction_seconds",
            "Tempo por carta",
            [10, 15, 20, 30, 45].map((n) => [n, `${n} segundos`]),
          )}
          {select(
            "cards_per_round",
            "Cartas por rodada",
            [2, 3, 4, 6, 8, 10].map((n) => [n, String(n)]),
          )}
          {select(
            "minimum_bid",
            "Lance inicial mínimo",
            [1, 2, 5].map((n) => [n, String(n)]),
          )}
          {select(
            "bid_increment",
            "Incremento mínimo",
            [1, 2, 5].map((n) => [n, String(n)]),
          )}
        </div>
        <div className="settings-toggles">
          {toggle("random_order", "Cartas em ordem aleatória")}
          {toggle("auto_reserves", "Reservas automáticos")}
          {toggle("hide_overall", "Ocultar overall dos jogadores")}
        </div>
      </fieldset>
      <fieldset disabled={!host || !connected}>
        <legend>Partidas</legend>
        <div className="settings-grid">
          {select("narration_speed", "Velocidade inicial", [
            ["slow", "Lenta"],
            ["normal", "Normal"],
            ["fast", "Rápida"],
            ["instant", "Instantânea"],
          ])}
          {select("simulation_style", "Estilo", [
            ["realistic", "Realista"],
            ["balanced", "Equilibrado"],
            ["dynamic", "Dinâmico"],
          ])}
          {select("match_minutes", "Duração regulamentar", [
            [90, "90 minutos + acréscimos"],
          ])}
          {select("tournament_format", "Campeonato", [
            [
              settings.participants === 2 ? "final_only" : "semifinals_final",
              settings.participants === 2
                ? "Final direta"
                : "Semifinais e final",
            ],
          ])}
        </div>
        <div className="settings-toggles">
          {toggle("detailed_events", "Narração detalhada")}
          {toggle("sound_effects", "Efeitos sonoros")}
        </div>
      </fieldset>
      <p className="muted">
        {settings.participants === 3
          ? "Com três pessoas, um bot entra no início e disputa o leilão com o mesmo saldo e as mesmas regras. "
          : settings.participants === 2
            ? "Com duas pessoas, o campeonato tem apenas a final. "
            : ""}
        As configurações são bloqueadas ao iniciar o draft. Sem reservas
        automáticos, cada manager completa as vagas manualmente na apresentação
        dos times. O limite de cartas pode diminuir para preservar jogadores
        inéditos suficientes para completar os times.
      </p>
    </section>
  );
}
