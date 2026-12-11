"""Calibratable prototype coefficients; no claim of real-world calibration."""
from dataclasses import dataclass


@dataclass(frozen=True)
class SimulationConfig:
    reference_stamina: float = 75
    pass_base: float = .73
    dribble_base: float = .50
    shot_base: float = .30
    on_target_base: float = .49
    goal_base: float = .28
    foul_chance: float = .07
    yellow_chance: float = .25
    red_chance: float = .015
    penalty_chance: float = .08
    corner_chance: float = .34
    woodwork_chance: float = .08
    dribble_chance: float = .32
    long_pass_chance: float = .20
    counter_chance: float = .30
    fatigue_per_minute: float = .0024
    attribute_scale: float = 240
    chemistry_scale: float = .07
    tactical_scale: float = .06
    chance_floor: float = .04
    chance_ceiling: float = .96
    shootout_base: float = .73
    extra_time_minutes: int = 30
    max_sudden_death_pairs: int = 50
    corner_header_chance: float = .35
    counter_shot_base: float = .30
    maximum_fatigue: float = .32
    stamina_baseline: float = 1.35
    stamina_divisor: float = 140
    overall_weight: float = .10
    physical_weight: float = .08
    possession_chemistry: float = .10


STYLES = {'realistic': .80, 'balanced': 1.0, 'dynamic': 1.28}
TACTICS = {'balanced': (0.0, 0.0), 'attacking': (.45, -.25), 'defensive': (-.25, .45), 'counter': (.15, .15)}

# Roles determine who participates in an action. Overall is the only quality rating.
ROLE_WEIGHTS = {
    'passing': {'MID': 1.8, 'DEF': 1.0, 'FWD': .8, 'GK': .2},
    'finishing': {'FWD': 2.0, 'MID': .9, 'DEF': .35, 'GK': .1},
    'defending': {'DEF': 2.0, 'MID': 1.1, 'FWD': .4, 'GK': .2},
    'pace': {'FWD': 1.5, 'MID': 1.2, 'DEF': .8, 'GK': .2},
    'aerial': {'FWD': 1.6, 'DEF': 1.2, 'MID': .6, 'GK': .2},
}
