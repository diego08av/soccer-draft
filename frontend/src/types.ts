export type Player = {
  shirt_number?: number;
  set_piece_priority?: boolean;
  simulation_profile?: {
    values: Record<string, number>;
    sources: Record<string, string>;
    note: string;
  };
  group?: string;
  id: string;
  name: string;
  nationality: string;
  club: string;
  position: string;
  overall: number;
  attributes: Record<string, number | null>;
  image_path: string;
  image_source?: string;
  image_provenance?: string;
  image_credit_status?: string;
  image_license?: string;
  image_author?: string;
  image_license_url?: string;
  image_changes?: string;
};
export type Signing = {
  player: Player;
  price: number;
  reserve: boolean;
  slot: number;
};
export type Member = {
  is_bot?: boolean;
  id: string;
  name: string;
  coins: number;
  connected: boolean;
  team: Signing[];
  tactic: string;
};
export type Session = { code: string; token: string; member_id: string };
export type Auction = {
  id: string;
  player: Player;
  bid: number;
  leader: string | null;
  passed: string[];
  deadline: number;
};
export type Settings = {
  hide_overall: boolean;
  catalog_mode: string;
  participants: number;
  starting_coins: number;
  auction_seconds: number;
  cards_per_round: number;
  minimum_bid: number;
  bid_increment: number;
  random_order: boolean;
  auto_reserves: boolean;
  narration_speed: string;
  match_minutes: number;
  simulation_style: string;
  detailed_events: boolean;
  sound_effects: boolean;
  tournament_format: string;
};
export type Command = (payload: Record<string, unknown>) => void;
export type Team = {
  id: string;
  name: string;
  players: Player[];
  tactic: string;
};
export type Event = {
  time?: number;
  id: number;
  minute: number;
  period: string;
  type: string;
  team_id: string | null;
  player_id: string | null;
  text: string;
  success?: boolean;
  assist_id?: string;
};
export type PlayerStats = {
  player_id: string;
  team_id: string;
  name: string;
} & Record<string, string | number>;
export type Match = {
  replay?: {
    engine: string;
    dt: number;
    minute_seconds: number;
    rate?: number;
    from_time: number;
    to_time: number;
    frames: SpatialFrame[];
  };
  pitch_frames?: PitchFrame[];
  title: string;
  teams: Team[];
  events: Event[];
  score: Record<string, number>;
  shootout: Record<string, number> | null;
  minute: number;
  finished: boolean;
  winner_id: string | null;
  stats: {
    teams: Record<string, Record<string, number>>;
    players: Record<string, PlayerStats>;
  };
};

export type SpatialFrame = {
  clock_seconds?: number;
  t: number;
  minute: number;
  period: string;
  ball: [number, number];
  ball_velocity: [number, number];
  owner: string | null;
  restart: string | null;
  actors: Record<string, [number, number, number, number, string, number]>;
};

export type PitchFrame = Event & {
  pitch: {
    ball: [number, number];
    actors: Record<string, [number, number]>;
    dismissed: string[];
    flipped: boolean;
  };
};
export type Award = {
  player: Player;
  manager: string;
  team_id: string;
  stats: Record<string, number>;
  performance: number;
};
export type Tournament = {
  current: number;
  matches: Match[];
  speed: string;
  completed: boolean;
  champion_id: string | null;
  runner_up_id: string | null;
  awards: null | {
    top_scorer: Award | null;
    top_assister: Award | null;
    best_keeper: Award | null;
    best_player: Award | null;
    leaderboard: Award[];
  };
};
export type Room = {
  code: string;
  phase: "lobby" | "auction" | "teams" | "tournament" | "finished";
  members: Member[];
  round: number;
  round_name: string;
  cards_left: number;
  server_time: number;
  auction: Auction | null;
  settings: Settings;
  tournament: Tournament | null;
  history: { player: string; winner: string | null; price: number }[];
};
