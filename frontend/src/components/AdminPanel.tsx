import { useEffect, useState } from "react";
import type { Player } from "../types";
import { positions } from "./PlayerCard";

type CatalogPlayer = Player & { revision: number; fictional?: boolean };
type Draft = Pick<
  Player,
  "name" | "nationality" | "club" | "position" | "overall"
> & {
  fictional: boolean;
  revision: number;
  group: string;
  attributes: Record<string, number | null>;
};
const empty = (): Draft => ({
  name: "",
  nationality: "",
  club: "",
  position: "FWD",
  overall: 70,
  fictional: false,
  revision: 0,
  group: "Mundial",
  attributes: {},
});
function edit(player: CatalogPlayer): Draft {
  return {
    name: player.name,
    nationality: player.nationality,
    club: player.club,
    position: player.position,
    overall: player.overall,
    group: player.group || "Mundial",
    fictional: !!player.fictional,
    revision: player.revision,
    attributes: { ...player.attributes },
  };
}

export default function AdminPanel({ onClose }: { onClose: () => void }) {
  const [authenticated, setAuthenticated] = useState(false);
  const [configured, setConfigured] = useState(true);
  const [password, setPassword] = useState("");
  const [players, setPlayers] = useState<CatalogPlayer[]>([]);
  const [selected, setSelected] = useState<string | null>(null);
  const [draft, setDraft] = useState<Draft>(empty);
  const [search, setSearch] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);

  async function request(path: string, method = "GET", body?: unknown) {
    const response = await fetch(`/api/admin/${path}`, {
      method,
      credentials: "same-origin",
      headers: {
        "X-Draft-Admin": "1",
        ...(body ? { "Content-Type": "application/json" } : {}),
      },
      ...(body ? { body: JSON.stringify(body) } : {}),
    });
    const result = await response.json();
    if (!response.ok) {
      if (response.status === 401) setAuthenticated(false);
      if (response.status === 503) setConfigured(false);
      throw new Error(
        typeof result.detail === "string"
          ? result.detail
          : "Confira os campos. As notas precisam ser inteiras de 0 a 99.",
      );
    }
    return result;
  }
  useEffect(() => {
    let stopped = false;
    void fetch("/api/admin/players", {
      headers: { "X-Draft-Admin": "1" },
      credentials: "same-origin",
    })
      .then(async (response) => {
        if (stopped) return;
        if (response.status === 401) return;
        if (response.status === 503) {
          setConfigured(false);
          return;
        }
        if (!response.ok)
          throw new Error("Não foi possível carregar a administração.");
        const data = await response.json();
        if (!stopped) {
          setPlayers(data.players);
          setAuthenticated(true);
        }
      })
      .catch((e) => {
        if (!stopped)
          setError(e instanceof Error ? e.message : "Falha de conexão.");
      });
    return () => {
      stopped = true;
    };
  }, []);

  async function login() {
    setBusy(true);
    setError("");
    try {
      await request("login", "POST", { password });
      const result = await request("players");
      setPlayers(result.players);
      setAuthenticated(true);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Não foi possível entrar.");
    } finally {
      setPassword("");
      setBusy(false);
    }
  }
  async function save() {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const player = await request(
        selected ? `players/${encodeURIComponent(selected)}` : "players",
        selected ? "PUT" : "POST",
        draft,
      );
      setPlayers((current) =>
        selected
          ? current.map((p) => (p.id === selected ? player : p))
          : [...current, player],
      );
      setSelected(player.id);
      setDraft(edit(player));
      setNotice("Jogador salvo. As alterações valem para novos drafts.");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Não foi possível salvar.");
    } finally {
      setBusy(false);
    }
  }
  async function logout() {
    setBusy(true);
    setError("");
    try {
      await request("logout", "POST");
      setAuthenticated(false);
      setPlayers([]);
      setSelected(null);
      setDraft(empty());
      setNotice("");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Não foi possível sair.");
    } finally {
      setBusy(false);
    }
  }
  async function download() {
    setError("");
    try {
      const result = await request("export");
      const url = URL.createObjectURL(
        new Blob([JSON.stringify(result, null, 2)], {
          type: "application/json",
        }),
      );
      const link = document.createElement("a");
      link.href = url;
      link.download = "football-draft-jogadores.json";
      link.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Não foi possível exportar.");
    }
  }
  const filtered = players.filter((p) =>
    `${p.name} ${p.club} ${p.nationality} ${p.position}`
      .toLocaleLowerCase()
      .includes(search.toLocaleLowerCase()),
  );
  return (
    <div className="modal-backdrop">
      <section
        className="admin-panel panel"
        role="dialog"
        aria-modal="true"
        aria-labelledby="admin-title"
      >
        <button
          className="close"
          onClick={onClose}
          aria-label="Fechar administração"
        >
          ×
        </button>
        <div className="eyebrow">FOOTBALL DRAFT · ACESSO DO CRIADOR</div>
        <h2 id="admin-title">Administração de jogadores</h2>
        {error && (
          <p className="admin-error" role="alert">
            {error}
          </p>
        )}
        {notice && (
          <p className="admin-notice" role="status">
            {notice}
          </p>
        )}
        {!authenticated ? (
          <div className="admin-login">
            {configured ? (
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  void login();
                }}
              >
                <p>
                  Entre com sua senha privada para cadastrar jogadores e editar
                  o catálogo.
                </p>
                <label>
                  Senha de administrador
                  <input
                    type="password"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    maxLength={256}
                    autoComplete="current-password"
                    required
                    autoFocus
                  />
                </label>
                <button className="primary" disabled={busy}>
                  {busy ? "Entrando…" : "Entrar na administração →"}
                </button>
              </form>
            ) : (
              <>
                <h3>Configure seu acesso privado</h3>
                <p>
                  No terminal do seu computador, na pasta do projeto, execute o
                  comando abaixo, escolha uma senha e reinicie o backend.
                </p>
                <code>
                  .\.venv\Scripts\python.exe backend\scripts\setup_admin.py
                </code>
                <p>
                  Não compartilhe sua senha. Após configurar, feche e abra esta
                  tela novamente.
                </p>
              </>
            )}
          </div>
        ) : (
          <>
            <div className="admin-toolbar">
              <p>{players.length} jogadores no catálogo principal</p>
              <button
                className="secondary"
                disabled={busy}
                onClick={() => void download()}
              >
                Exportar catálogo
              </button>
              <button
                className="secondary"
                disabled={busy}
                onClick={() => void logout()}
              >
                Encerrar acesso
              </button>
            </div>
            <div className="admin-layout">
              <aside className="admin-list">
                <button
                  className="primary"
                  disabled={busy}
                  onClick={() => {
                    setSelected(null);
                    setDraft(empty());
                    setError("");
                    setNotice("");
                  }}
                >
                  + Adicionar jogador
                </button>
                <label>
                  Buscar jogador
                  <input
                    type="search"
                    value={search}
                    onChange={(e) => setSearch(e.target.value)}
                    placeholder="Nome, clube ou posição"
                  />
                </label>
                <div className="admin-results">
                  {filtered.map((p) => (
                    <button
                      key={p.id}
                      disabled={busy}
                      className={selected === p.id ? "selected" : ""}
                      onClick={() => {
                        setSelected(p.id);
                        setDraft(edit(p));
                        setError("");
                        setNotice("");
                      }}
                    >
                      <span>
                        <b>{p.name}</b>
                        <small>
                          {p.position} · {p.club}
                        </small>
                      </span>
                      <strong>{p.overall}</strong>
                    </button>
                  ))}
                  {filtered.length === 0 && (
                    <p className="muted">Nenhum jogador encontrado.</p>
                  )}
                </div>
              </aside>
              <form
                className="admin-editor"
                onSubmit={(e) => {
                  e.preventDefault();
                  void save();
                }}
              >
                <h3>{selected ? "Editar jogador" : "Novo jogador"}</h3>
                <fieldset disabled={busy}>
                  <div className="admin-fields">
                    {(
                      [
                        ["name", "Nome"],
                        ["nationality", "Nacionalidade"],
                        ["club", "Clube"],
                      ] as const
                    ).map(([key, title]) => (
                      <label key={key}>
                        {title}
                        <input
                          value={draft[key]}
                          onChange={(e) =>
                            setDraft((d) => ({ ...d, [key]: e.target.value }))
                          }
                          maxLength={key === "nationality" ? 60 : 80}
                          required
                        />
                      </label>
                    ))}
                    <label>
                      Posição
                      <select
                        value={draft.position}
                        onChange={(e) =>
                          setDraft((d) => ({
                            ...d,
                            position: e.target.value,
                          }))
                        }
                      >
                        {Object.entries(positions).map(([key, title]) => (
                          <option key={key} value={key}>
                            {title}
                          </option>
                        ))}
                      </select>
                    </label>
                    <label>
                      Overall
                      <input
                        type="number"
                        min={0}
                        max={99}
                        step={1}
                        value={draft.overall}
                        onChange={(e) =>
                          setDraft((d) => ({
                            ...d,
                            overall: Number(e.target.value),
                          }))
                        }
                        required
                      />
                    </label>
                  </div>
                  <label>
                    Grupo do jogador
                    <select
                      value={draft.group}
                      onChange={(e) =>
                        setDraft((d) => ({ ...d, group: e.target.value }))
                      }
                    >
                      <option value="Mundial">Craques mundiais</option>
                      <option value="Brasileirão">Craques Brasileirão</option>
                    </select>
                  </label>
                  <label className="setting-toggle">
                    <input
                      type="checkbox"
                      checked={draft.fictional}
                      onChange={(e) =>
                        setDraft((d) => ({ ...d, fictional: e.target.checked }))
                      }
                    />
                    Jogador fictício
                  </label>
                  <p className="muted">
                    Notas de 0 a 99. Campos vazios recebem estimativas de jogo
                    por overall e posição. Partidas iniciadas mantêm seus dados
                    originais.
                  </p>
                  <details>
                    <summary>Atributos opcionais da simulação</summary>
                    <div className="admin-fields">
                      {Object.entries({
                        pace: "Velocidade",
                        acceleration: "Aceleração",
                        finishing: "Finalização",
                        passing: "Passe",
                        dribbling: "Drible",
                        defending: "Defesa",
                        physical: "Físico",
                        positioning: "Posicionamento",
                        stamina: "Resistência",
                        aerial: "Jogo aéreo",
                        ...(draft.position === "GK"
                          ? { reflexes: "Reflexos" }
                          : {}),
                        free_kicks: "Faltas",
                        penalties: "Pênaltis",
                        corners: "Escanteios",
                      }).map(([key, label]) => (
                        <label key={key}>
                          {label}
                          <input
                            type="number"
                            min={0}
                            max={99}
                            step={1}
                            placeholder="Estimado"
                            value={draft.attributes[key] ?? ""}
                            onChange={(e) =>
                              setDraft((d) => ({
                                ...d,
                                attributes: {
                                  ...d.attributes,
                                  [key]:
                                    e.target.value === ""
                                      ? null
                                      : Number(e.target.value),
                                },
                              }))
                            }
                          />
                        </label>
                      ))}
                    </div>
                  </details>
                  <button className="primary" type="submit">
                    {busy
                      ? "Salvando…"
                      : selected
                        ? "Salvar alterações →"
                        : "Cadastrar jogador →"}
                  </button>
                </fieldset>
              </form>
            </div>
          </>
        )}
      </section>
    </div>
  );
}
