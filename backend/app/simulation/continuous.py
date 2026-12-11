"""Server-owned 60 Hz football, with independent 30 Hz replay snapshots.

Scores emerge from ball/goal intersections. No event projects actor positions.
Pitch units are metres; one game minute contains six physics seconds. The whole
physical timeline is accelerated into 180 wall seconds for normal playback.
"""
from math import hypot, atan2
from .engine import Simulator
from .profiles import prepare_team, set_piece_taker

DT = 1/60
# Six physical seconds per game minute, replayed at 3x in normal mode:
# the 90-minute match still lasts 180 wall seconds, with visibly faster action.
MINUTE_SECONDS = 6.0
CAPTURE_STEPS = 6
STATES = ('IDLE', 'POSITIONING', 'SUPPORTING', 'PRESSING', 'MARKING', 'DRIBBLING',
          'PASSING', 'SHOOTING', 'INTERCEPTING', 'RECOVERING')
FORMATION = {'GK': (6, 32), 'DEF': (25, 32), 'MID': (44, 32)}


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def distance(a, b):
    return hypot(a[0]-b[0], a[1]-b[1])


def segment_distance(point, a, b):
    dx, dy = b[0]-a[0], b[1]-a[1]
    t = clamp(((point[0]-a[0])*dx+(point[1]-a[1])*dy)/(dx*dx+dy*dy or 1), 0, 1)
    return distance(point, (a[0]+dx*t, a[1]+dy*t))


class ContinuousSimulator(Simulator):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.time, self.steps, self.flipped = 0., 0, False
        self.actors, self.frames = {}, []
        self.possession_totals = {}
        self.owner, self.flight, self.restart = None, None, None
        self.shootout_active, self.kick_result = False, None
        self.ball, self.ball_velocity = [50., 32.], [0., 0.]
        self.last_touch, self.last_pass = None, None
        self.transition_until = {t['id']: 0. for t in self.teams}
        for i, team in enumerate(self.teams):
            prepare_team(team)
            forward = 0
            for p in team['players']:
                base = FORMATION.get(p['position'], (63, 18 if forward == 0 else 46))
                if p['position'] == 'FWD':
                    forward += 1
                pos = [float(base[0] if i == 0 else 100-base[0]), float(base[1])]
                self.actors[p['id']] = dict(player=p, team=team, index=i, pos=pos, vel=[0., 0.],
                    base=base, target=pos[:], state='POSITIONING', direction=0., cooldown=0., distance=0.)
        self.restart_play(self.teams[0], 'kickoff', [50., 32.])

    def team_quality(self, team, defensive=False):
        actors = self.active_actors(team)
        if defensive:
            weights = {'DEF': 3., 'MID': 1.5, 'FWD': .4, 'GK': .3}
            return sum(weights[a['player']['position']] * (
                self.ability(a['player'],'defending')*.5+self.ability(a['player'],'positioning')*.35+
                self.ability(a['player'],'physical')*.15) for a in actors) / sum(weights[a['player']['position']] for a in actors)
        field = [a['player'] for a in actors if a['player']['position']!='GK'] or [a['player'] for a in actors]
        return sum(self.ability(p,'passing')*.4+self.ability(p,'dribbling')*.3+
                   self.ability(p,'positioning')*.2+p['overall']*.1 for p in field)/len(field)

    def shot_opportunity(self, actor):
        """Local tactical AI: quality raises willingness; real cover suppresses it."""
        p, pos, direction = actor['player'], actor['pos'], self.direction(actor)
        goal = [100 if direction>0 else 0,32]
        finishing = self.ability(p,'finishing')
        gap = distance(pos,goal)
        reach = 23+finishing*.12
        if self.config.shot_base<=0 or gap>reach or abs(pos[1]-32)>23:
            return 0.
        cover = 0.
        for opponent in self.active_actors(self.opposition(actor['team'])):
            if opponent['player']['position']=='GK':continue
            lane = segment_distance(opponent['pos'],pos,goal)
            ahead = direction*(opponent['pos'][0]-pos[0])
            if ahead>0 and lane<6:
                cover += (1-lane/6)*self.ability(opponent['player'],'defending')/100
        angle = max(.15,1-abs(pos[1]-32)/30)
        quality = max(.05,(finishing/100)**2)
        return clamp((.04+max(0,reach-gap)*.018)*quality*angle*self.style/(1+cover*1.8),0,.45)

    def emit(self, kind, team=None, player=None, **data):
        return super().emit(kind, team, player, time=round(self.time, 3), **data)

    def ability(self, player, attribute):
        values = player.get('simulation_profile', {}).get('values', {})
        fatigue = min(.24, self.minute * .0015 * (1.4-values.get('stamina', 75)/150))
        return values.get(attribute, player['overall']) * (1-fatigue)

    def direction(self, actor):
        return (1 if actor['index'] == 0 else -1) * (-1 if self.flipped else 1)

    def active_actors(self, team=None):
        return [a for pid, a in self.actors.items() if pid not in self.dismissed
                and (team is None or a['team']['id'] == team['id'])]

    def opposition(self, team):
        return self.teams[1] if team['id'] == self.teams[0]['id'] else self.teams[0]

    def take(self, actor, reason=None):
        previous = self.actors.get(self.last_touch)
        if previous and previous['team']['id'] != actor['team']['id']:
            self.transition_until[previous['team']['id']] = self.time+2.5
            self.transition_until[actor['team']['id']] = self.time+3.5
            self.last_pass = None
            if self.direction(actor)*(actor['pos'][0]-50) < 0 and reason:
                self.emit('counter_attack', actor['team'], actor['player'])
        self.owner, self.flight = actor['player']['id'], None
        if not self.shootout_active:
            self.emit('possession', actor['team'], actor['player'], seconds=0)
        self.last_touch = self.owner
        actor['cooldown'] = max(actor['cooldown'], self.time+.65)
        self.ball_velocity = actor['vel'][:]

    def restart_play(self, team, kind, point):
        players = [a['player'] for a in self.active_actors(team)]
        if not players:
            return
        if kind in ('corner', 'free_kick', 'penalty'):
            skill = {'corner': 'corners', 'free_kick': 'free_kicks', 'penalty': 'penalties'}[kind]
            taker = set_piece_taker(players, skill)
        elif kind == 'goal_kick':
            taker = self.keeper(team)
        elif kind == 'throw_in':
            taker = min((p for p in players if p['position']!='GK'),key=lambda p:distance(self.actors[p['id']]['pos'],point))
        else:
            taker = next((p for p in players if p['position'] == 'MID'), players[0])
        self.restart = dict(team=team, kind=kind, point=point[:], taker=taker['id'], ready=self.time+.5)
        self.owner, self.flight, self.last_pass = None, None, None
        self.ball_velocity = [0., 0.]
        if kind in ('corner', 'free_kick', 'penalty'):
            self.emit('set_piece', team, taker, restart=kind)

    def lane_clearance(self, actor, point):
        opponents = self.active_actors(self.opposition(actor['team']))
        return min(segment_distance(o['pos'], actor['pos'], point) for o in opponents)

    def decide_carrier(self, actor):
        p, pos, team, direction = actor['player'], actor['pos'], actor['team'], self.direction(actor)
        goal = 100 if direction > 0 else 0
        opponents = self.active_actors(self.opposition(team))
        nearest = min(opponents, key=lambda a: distance(a['pos'], pos))
        pressure = distance(pos, nearest['pos'])
        goal_distance = distance(pos, [goal, 32])
        control = self.team_quality(team)-self.team_quality(self.opposition(team),True)
        if self.time >= actor['cooldown']:
            if self.rng.random() < self.shot_opportunity(actor):
                self.kick(actor, [goal,32], 'shot')
                return
        candidates = []
        for other in self.active_actors(team):
            if other is actor:
                continue
            gap = distance(pos, other['pos'])
            if gap < 5 or gap > 52:
                continue
            advance = direction*(other['pos'][0]-pos[0])
            free = min(distance(other['pos'], o['pos']) for o in opponents)
            lane = self.lane_clearance(actor, other['pos'])
            utility = advance*.10 + min(free,12)*.23 + min(lane,8)*.4-gap*.025
            # Prefer dangerous receivers when the lane is open; recycle against cover.
            threat = self.ability(other['player'],'finishing')*.6+self.ability(other['player'],'positioning')*.4
            utility += max(0,advance)/15*(threat-65)*.04
            utility += (self.ability(other['player'],'passing')-65)*.02
            if control>5 and advance<0 and pressure<7:
                utility += min(1.5,control*.035)
            if advance>0 and lane<3:
                utility -= self.team_quality(self.opposition(team),True)/35
            if other['player']['position'] == 'GK':
                utility -= 1.8
            candidates.append((utility, other, lane))
        best = max(candidates, key=lambda item: item[0]) if candidates else None
        pass_pressure = 3.5+(100-self.ability(p,'dribbling'))*.025
        wants_pass = best and ((pressure<pass_pressure and self.rng.random()<.65) or
            (best[0]>4.5 and self.rng.random()<(.38 if control>5 else .25)) or p['position']=='GK')
        if best and self.time >= actor['cooldown'] and wants_pass:
            if best[2] > 1.5 or pressure < 3:
                other = best[1]
                through = direction*(other['pos'][0]-pos[0]) > 12 and pressure > 3 and self.rng.random() < .3
                travel=min(.6,distance(pos,other['pos'])/22)
                target = [clamp(other['pos'][0]+direction*5,2,98), other['pos'][1]] if through else [clamp(other['pos'][0]+other['vel'][0]*travel,2,98),clamp(other['pos'][1]+other['vel'][1]*travel,2,62)]
                self.kick(actor, target, 'pass', other['player']['id'], through=through)
                return
        actor['state'] = 'DRIBBLING'
        # Steer around nearby defenders rather than carrying straight into a crowd.
        evade = (1 if pos[1] > nearest['pos'][1] else -1) * (7 if pressure < 8 else 0)
        actor['target'] = [clamp(pos[0]+direction*12, 3,97), clamp(32+(pos[1]-32)*.65+evade,4,60)]

    def decide(self):
        if self.restart:
            for a in self.active_actors():
                direction = self.direction(a)
                base = a['base']
                a['target'] = [base[0] if direction>0 else 100-base[0], base[1]]
                a['state'] = 'RECOVERING'
                if a['player']['id'] == self.restart['taker']:
                    a['target'], a['state'] = self.restart['point'][:], 'POSITIONING'
            return
        carrier = self.actors.get(self.owner)
        for team in self.teams:
            active = self.active_actors(team)
            field = [a for a in active if a['player']['position'] != 'GK']
            pressers = sorted(field, key=lambda a: distance(a['pos'], self.ball))[:1]
            possession = carrier and carrier['team']['id'] == team['id']
            tactic = team.get('tactic', 'balanced')
            for a in active:
                pos, p, direction = a['pos'], a['player'], self.direction(a)
                if a is carrier:
                    self.decide_carrier(a)
                    continue
                if p['position'] == 'GK':
                    gx = 5 if direction>0 else 95
                    a['target'] = [gx+direction*clamp(direction*(self.ball[0]-50)*.05,-1,3), clamp(32+(self.ball[1]-32)*.4,23,41)]
                    a['state'] = 'POSITIONING'
                    if self.flight and self.flight['kind']=='shot' and self.flight['team_id'] != team['id']:
                        a['target'][1] = clamp(self.flight['target'][1],25,39)
                        a['state'] = 'INTERCEPTING'
                    elif not carrier and not self.flight and distance(pos,self.ball)<12:
                        a['target'], a['state'] = self.ball[:], 'RECOVERING'
                    continue
                if a in pressers and not possession:
                    lead = carrier['vel'] if carrier else self.ball_velocity
                    anticipation=.10+self.ability(p,'positioning')*.002
                    a['target'] = [clamp(self.ball[0]+lead[0]*anticipation,1,99),clamp(self.ball[1]+lead[1]*anticipation,1,63)]
                    a['state'] = 'PRESSING' if carrier else 'INTERCEPTING'
                    continue
                base = a['base']
                local_ball = self.ball[0] if direction>0 else 100-self.ball[0]
                shift = (local_ball-50)*.34+(10 if possession else -9)
                shift += {'attacking':7,'defensive':-7,'counter':-4}.get(tactic,0)
                if possession and p['position']=='FWD':
                    shift += (self.ability(p,'finishing')-75)*.12
                if possession and tactic=='counter' and self.transition_until[team['id']]>self.time:
                    shift += 15
                x = clamp(base[0]+shift,12,91)
                y = clamp(base[1]+(self.ball[1]-32)*.22,5,59)
                a['target'], a['state'] = [x if direction>0 else 100-x,y], 'SUPPORTING' if possession else 'MARKING'
                if possession and carrier:
                    # Stay available on another passing lane; do not converge on the carrier.
                    if distance(a['target'], carrier['pos'])<9:
                        a['target'][1] = clamp(y+(10 if y>=32 else -10),5,59)
                elif carrier:
                    rivals = [o for o in self.active_actors(self.opposition(team)) if o['player']['position']!='GK' and o is not carrier]
                    mark = min(rivals,key=lambda o:distance(o['pos'],a['target'])) if rivals else carrier
                    discipline=.3+self.ability(p,'positioning')*.003
                    a['target'] = [a['target'][0]*(1-discipline)+(mark['pos'][0]-direction*3)*discipline,y*(1-discipline)+mark['pos'][1]*discipline]
                    if self.transition_until[team['id']]>self.time and distance(pos,self.ball)<13:
                        # One designated presser; everyone else supplies cover.
                        a['state'] = 'RECOVERING'

    def move_players(self):
        active = self.active_actors()
        # Movement coefficients only change with minute-based fatigue. Tactical
        # evaluations still read the current profile directly.
        if getattr(self, '_movement_minute', None) != self.minute:
            self._movement_minute = self.minute
            for actor in self.actors.values():
                p = actor['player']
                actor['movement'] = (4.0+self.ability(p,'pace')*.055,
                    .80+self.ability(p,'dribbling')*.0015,
                    5+self.ability(p,'acceleration')*.07)
        for a in active:
            pos, vel, target, p = a['pos'], a['vel'], a['target'], a['player']
            dx, dy = target[0]-pos[0], target[1]-pos[1]
            gap = hypot(dx,dy)
            maximum, dribbling, acceleration = a['movement']
            if self.owner == p['id']:
                maximum *= dribbling
            desired_speed = min(maximum,gap*2)
            desired = [dx/(gap or 1)*desired_speed,dy/(gap or 1)*desired_speed]
            for other in active:
                if other is a:
                    continue
                sx,sy = pos[0]-other['pos'][0],pos[1]-other['pos'][1]
                if abs(sx)>=2.1 or abs(sy)>=2.1:
                    continue
                d = hypot(sx,sy)
                if d<2.1:
                    desired[0] += sx/(d or 1)*(2.1-d)*3
                    desired[1] += sy/(d or 1)*(2.1-d)*3
            ax,ay = (desired[0]-vel[0])*4,(desired[1]-vel[1])*4
            factor = min(1,acceleration/(hypot(ax,ay) or 1))
            vel[0] += ax*factor*DT; vel[1] += ay*factor*DT
            speed = hypot(*vel)
            if speed>maximum:
                vel[0]*=maximum/speed;vel[1]*=maximum/speed
            # Clamp velocity before integration: boundaries never produce a position jump.
            vel[0] = clamp(vel[0],(.6-pos[0])/DT,(99.4-pos[0])/DT)
            vel[1] = clamp(vel[1],(.6-pos[1])/DT,(63.4-pos[1])/DT)
            pos[0]+=vel[0]*DT;pos[1]+=vel[1]*DT
            a['distance']+=hypot(*vel)*DT
            if speed>.1:
                a['direction']=atan2(vel[1],vel[0])

    def kick(self, actor, target, kind, target_id=None, through=False, penalty=False, free_kick=False):
        p, origin = actor['player'], self.ball[:]
        skill = 'penalties' if penalty else 'free_kicks' if free_kick else 'finishing' if kind=='shot' else 'passing'
        # Even elite finishers miss: distance, angle and pressure affect placement.
        if kind == 'shot':
            gap_to_goal = distance(origin, target)
            pressure = min(distance(origin, a['pos']) for a in self.active_actors(self.opposition(actor['team'])))
            error = .9+(100-self.ability(p,skill))*.19
            if not penalty:
                error += gap_to_goal*.10+abs(origin[1]-32)*.08+max(0,5-pressure)*.4
        else:
            error = (100-self.ability(p,skill))*.075
        aim = [target[0],target[1]+self.rng.uniform(-error,error)]
        dx,dy = aim[0]-origin[0],aim[1]-origin[1]
        gap = hypot(dx,dy) or 1
        speed = 22+self.ability(p,'physical')*.08 if kind=='shot' else 16+self.ability(p,'passing')*.055
        self.ball_velocity = [dx/gap*speed,dy/gap*speed]
        actor['state'],actor['cooldown'] = ('SHOOTING' if kind=='shot' else 'PASSING'),self.time+.8
        event = self.emit(('shootout_attempt' if self.shootout_active else 'shot') if kind=='shot' else 'pass_attempt', actor['team'],p,
            **(dict(on_target=28.3<=aim[1]<=35.7,penalty=penalty) if kind=='shot'
               else dict(target_id=target_id,success=False,long=gap>28,through=through,backward=self.direction(actor)*dx<0)))
        self.flight = dict(kind=kind,event=event,team_id=actor['team']['id'],shooter=p['id'],target=aim,
                           target_id=target_id,started=self.time,origin=origin,assist=self.last_pass)
        self.owner,self.last_touch = None,p['id']

    def resolve_flight(self, actor, reason):
        flight = self.flight
        if flight and flight['kind']=='pass':
            same = actor['team']['id']==flight['team_id']
            self.finish_pass(same,actor['player']['id'])
            if same:
                self.last_pass = dict(player_id=flight['shooter'],receiver=actor['player']['id'],time=self.time,
                                     minute=flight['event']['minute'])
            else:
                self.emit('interception',actor['team'],actor['player'])
        elif flight and flight['kind']=='shot':
            if self.shootout_active:
                self.kick_result=False
                self.take(actor)
                return
            keeper = actor['player']['position']=='GK'
            if keeper:
                self.emit('save',actor['team'],actor['player'],shot_id=flight['event']['id'],difficult=hypot(*self.ball_velocity)>27)
                if self.rng.random()<self.config.corner_chance:
                    self.owner,self.flight=None,None
                    self.last_touch=actor['player']['id']
                    self.ball_velocity=[-self.direction(actor)*10,15 if self.ball[1]>32 else -15]
                    return
            else:
                self.emit('block',actor['team'],actor['player'],shot_id=flight['event']['id'])
        self.take(actor, reason)

    def finish_pass(self,success,target=None):
        flight=self.flight
        if not flight or flight['kind']!='pass':return
        passer=self.actors[flight['shooter']]
        self.emit('pass',passer['team'],passer['player'],success=success,
            target_id=target if success else flight['target_id'],long=flight['event']['long'],
            through=flight['event']['through'],launch_id=flight['event']['id'])

    def move_ball(self):
        if self.restart:
            point=self.restart['point'];gap=distance(self.ball,point)
            amount=min(gap,22*DT)
            self.ball_velocity=[(point[i]-self.ball[i])/(gap or 1)*amount/DT for i in range(2)]
            self.ball=[self.ball[i]+self.ball_velocity[i]*DT for i in range(2)]
            taker=self.actors[self.restart['taker']]
            if gap<.2 and distance(taker['pos'],point)<1 and self.time>=self.restart['ready']:
                restart=self.restart;self.restart=None;self.take(taker)
                goal=[100 if self.direction(taker)>0 else 0,32]
                if restart['kind'] in ('penalty','free_kick') and (self.config.shot_base>0 or self.shootout_active) and (restart['kind']=='penalty' or distance(taker['pos'],goal)<34):
                    self.kick(taker,[100 if self.direction(taker)>0 else 0,32],'shot',penalty=restart['kind']=='penalty',free_kick=restart['kind']=='free_kick')
                elif restart['kind']=='corner':
                    targets=[a for a in self.active_actors(taker['team']) if a is not taker and a['player']['position']!='GK']
                    receiver=min(targets,key=lambda a:distance(a['pos'],[88 if self.direction(taker)>0 else 12,32]))
                    self.kick(taker,receiver['pos'],'pass',receiver['player']['id'])
                elif restart['kind']=='free_kick':
                    receivers=[a for a in self.active_actors(taker['team']) if a is not taker and a['player']['position']!='GK']
                    receiver=min(receivers,key=lambda a:distance(taker['pos'],a['pos']))
                    self.kick(taker,receiver['pos'],'pass',receiver['player']['id'])
            return
        if self.owner:
            carrier=self.actors[self.owner]
            # Ball follows the player's foot continuously, capped by a physical speed.
            gap=distance(self.ball,carrier['pos']);amount=min(gap,12*DT)
            self.ball_velocity=[(carrier['pos'][i]-self.ball[i])/(gap or 1)*amount/DT for i in range(2)]
            self.ball=[self.ball[i]+self.ball_velocity[i]*DT for i in range(2)]
            return
        old=self.ball[:]
        new=[old[i]+self.ball_velocity[i]*DT for i in range(2)]
        flight=self.flight
        for a in sorted(self.active_actors(),key=lambda a:segment_distance(a['pos'],old,new)):
            if self.time<a['cooldown'] or (flight and a['player']['id']==flight['shooter']):
                continue
            if flight and flight['kind']=='shot' and a['team']['id']==flight['team_id']:
                continue
            if flight and flight['event'].get('penalty') and a['player']['position']!='GK':
                continue
            defending_shot=flight and flight['kind']=='shot' and a['team']['id']!=flight['team_id']
            if defending_shot and a['player']['position']=='GK':
                radius=2.7
            elif flight and a['team']['id']!=flight['team_id']:
                radius=.55+self.ability(a['player'],'positioning')*.009+self.ability(a['player'],'defending')*.006
            else:
                radius=.65+self.ability(a['player'],'dribbling')*.012
            if segment_distance(a['pos'],old,new)<radius:
                if defending_shot:
                    skill='reflexes' if a['player']['position']=='GK' else 'defending'
                    shooter=self.actors[flight['shooter']]['player']
                    base = .82 if a['player']['position']=='GK' else .52
                    probability=clamp(base+(self.ability(a['player'],skill)-self.ability(shooter,'finishing'))*.006,.08,.96)
                    if self.rng.random()>probability:
                        a['cooldown']=self.time+.4
                        continue
                elif flight and flight['kind']=='pass':
                    friendly = a['team']['id']==flight['team_id']
                    quality = (self.ability(a['player'],'dribbling')+self.ability(a['player'],'passing'))*.5 if friendly else (self.ability(a['player'],'defending')+self.ability(a['player'],'positioning'))*.5
                    control_chance = clamp(.25+quality*.008,.3,.98)
                    if self.rng.random()>control_chance:
                        a['cooldown']=self.time+.25
                        continue
                self.ball=new
                self.resolve_flight(a,'interception')
                return
        # Test swept goal-line crossing, not the last frame's approximate location.
        if new[0]<0 or new[0]>100:
            self.finish_pass(False)
            line=0 if new[0]<0 else 100
            fraction=(line-old[0])/(new[0]-old[0] or 1)
            crossing_y=old[1]+(new[1]-old[1])*fraction
            self.ball=[float(line),clamp(crossing_y,0,64)]
            if self.shootout_active:
                self.kick_result=bool(flight and 28.3<=crossing_y<=35.7)
                self.flight=None
                return
            if flight and flight['kind']=='shot' and 28.3<=crossing_y<=35.7:
                shooter=self.actors[flight['shooter']];team=shooter['team']
                self.score[team['id']]+=1
                assist=flight['assist']
                assist_id=assist['player_id'] if assist and assist['receiver']==shooter['player']['id'] and self.time-assist['time']<8 and not flight['event']['penalty'] else None
                self.emit('goal',team,shooter['player'],shot_id=flight['event']['id'],assist_id=assist_id,penalty=flight['event']['penalty'],ball=self.ball[:])
                self.restart_play(self.opposition(team),'kickoff',[50.,32.])
                return
            last=self.actors.get(self.last_touch)
            attack_direction=self.direction(last) if last else 1
            crossed_attacking_end=(line==100)==(attack_direction>0)
            if last and not crossed_attacking_end:
                team=self.opposition(last['team'])
                self.emit('corner',team)
                self.restart_play(team,'corner',[float(line),.6 if crossing_y<32 else 63.4])
            else:
                team=self.opposition(last['team']) if last else self.teams[1]
                self.restart_play(team,'goal_kick',[6. if line==0 else 94.,32.])
            return
        if new[1]<0 or new[1]>64:
            self.finish_pass(False)
            self.ball=[clamp(new[0],.6,99.4),0. if new[1]<0 else 64.]
            if self.shootout_active:
                self.kick_result=False;self.flight=None
                return
            last=self.actors.get(self.last_touch)
            team=self.opposition(last['team']) if last else self.teams[0]
            self.emit('throw_in',team)
            self.restart_play(team,'throw_in',[self.ball[0],.6 if new[1]<0 else 63.4])
            return
        self.ball=new
        drag=.997 if flight and flight['kind']=='shot' else .990
        self.ball_velocity=[v*drag for v in self.ball_velocity]
        if flight and self.time-flight['started']>4:
            self.finish_pass(False)
            self.flight=None
            if self.shootout_active:self.kick_result=False
        if not self.flight and hypot(*self.ball_velocity)<.3:
            self.ball_velocity=[0.,0.]

    def disputes(self):
        if not self.owner or self.restart:
            return
        carrier=self.actors[self.owner]
        rivals=self.active_actors(self.opposition(carrier['team']))
        defender=min(rivals,key=lambda a:distance(a['pos'],carrier['pos']))
        if distance(defender['pos'],carrier['pos'])>2.3 or self.time<defender['cooldown'] or self.time<carrier['cooldown']:
            return
        defender['cooldown']=self.time+1.1
        if self.rng.random()<self.config.foul_chance:
            self.emit('foul',defender['team'],defender['player'])
            if self.rng.random()<self.config.red_chance and len(self.active_actors(defender['team']))>2:
                self.dismissed.add(defender['player']['id']);self.emit('red_card',defender['team'],defender['player'],reason='direct')
            elif self.rng.random()<self.config.yellow_chance:
                pid=defender['player']['id'];self.yellow[pid]+=1
                self.emit('yellow_card',defender['team'],defender['player'])
                if self.yellow[pid]>=2 and len(self.active_actors(defender['team']))>2:
                    self.dismissed.add(pid);self.emit('red_card',defender['team'],defender['player'],reason='second_yellow')
            penalty=self.direction(carrier)*(carrier['pos'][0]-50)>33.5 and 12<carrier['pos'][1]<52
            point=[89. if self.direction(carrier)>0 else 11.,32.] if penalty else carrier['pos'][:]
            if penalty:self.emit('penalty_awarded',carrier['team'],carrier['player'])
            self.restart_play(carrier['team'],'penalty' if penalty else 'free_kick',point)
            return
        power=(self.ability(defender['player'],'defending')+self.ability(defender['player'],'physical'))*.5
        skill=(self.ability(carrier['player'],'dribbling')+self.ability(carrier['player'],'physical'))*.5
        success=self.rng.random()<clamp(.40+(power-skill)*.007,.05,.9)
        self.emit('dribble',carrier['team'],carrier['player'],success=not success)
        if success:
            self.emit('tackle',defender['team'],defender['player'])
            self.take(defender,'tackle')
        else:
            carrier['cooldown']=self.time+.4

    def capture(self):
        self.frames.append(dict(t=round(self.time,3),minute=self.minute,period=self.period,
            clock_seconds=round(min(self.minute*60,self.time/MINUTE_SECONDS*60),3),
            ball=[round(v,3) for v in self.ball],ball_velocity=[round(v,3) for v in self.ball_velocity],
            owner=self.owner,restart=self.restart['kind'] if self.restart else None,
            actors={pid:[round(a['pos'][0],3),round(a['pos'][1],3),round(a['vel'][0],3),round(a['vel'][1],3),
                         a['state'],round(a['direction'],3)] for pid,a in self.actors.items() if pid not in self.dismissed}))

    def segment(self,length,period):
        self.period=period
        flipped=period in ('second_half','second_half_stoppage','extra_second_half')
        if flipped!=self.flipped:
            self.flipped=flipped
            self.restart_play(self.teams[1] if flipped else self.teams[0],'kickoff',[50.,32.])
        for _ in range(length):
            self.minute+=1
            before={pid:a['distance'] for pid,a in self.actors.items()}
            possession_before=self.possession_totals.copy()
            for _ in range(round(MINUTE_SECONDS/DT)):
                if self.steps%12==0:self.decide()
                self.move_players();self.move_ball()
                if self.steps%12==0:self.disputes()
                self.steps+=1;self.time=round(self.steps*DT,6)
                if self.owner and not self.restart:
                    self.possession_totals[self.owner]=self.possession_totals.get(self.owner,0)+DT
                if self.steps%CAPTURE_STEPS==0:self.capture()
            self.emit('minute_end')
            self.emit('tracking',distances={pid:round(a['distance']-before[pid],4) for pid,a in self.actors.items()},
                possessions={pid:round(total-possession_before.get(pid,0),4) for pid,total in self.possession_totals.items()})

    def shootout(self):
        self.period='shootout';self.emit('shootout_start');self.shootout_active=True
        score={t['id']:0 for t in self.teams};kicks=[0,0]
        for pair in range(5+self.config.max_sudden_death_pairs):
            for i,team in enumerate(self.teams):
                players=[a['player'] for a in self.active_actors(team)]
                ordered=sorted(players,key=lambda p:(not p['set_piece_priority'],-self.ability(p,'penalties'),p['id']))
                taker=ordered[pair%len(ordered)]
                self.kick_result=None
                actor=self.actors[taker['id']]
                self.restart_play(team,'penalty',[89. if self.direction(actor)>0 else 11.,32.])
                self.restart['taker']=taker['id']
                # Bound both preparation and flight. No score or result is chosen in advance.
                for _ in range(round(30/DT)):
                    if self.steps%12==0:self.decide()
                    self.move_players();self.move_ball()
                    self.steps+=1;self.time=round(self.steps*DT,6)
                    if self.steps%CAPTURE_STEPS==0:self.capture()
                    if self.kick_result is not None:break
                success=self.kick_result is True
                kicks[i]+=1;score[team['id']]+=int(success)
                self.emit('shootout_kick',team,taker,success=success,kick=kicks[i])
                a,b=[score[t['id']] for t in self.teams]
                if pair<5 and (a>b+max(0,5-kicks[1]) or b>a+max(0,5-kicks[0])):return score
            if pair>=4 and len(set(score.values()))>1:return score
        # Exceptional finite tournament fallback, explicitly disclosed, never a fake goal.
        winner=max(self.teams,key=lambda t:(sum(self.ability(a['player'],'penalties') for a in self.active_actors(t)),t['id']))
        self.emit('shootout_tiebreak',winner,reason='safety_limit',winner_id=winner['id'])
        # Legacy tournament selection accepts this non-goal administrative tiebreak.
        self.safety_winner=winner['id']
        return score

    def run(self):
        self.capture()
        result=super().run()
        result.update(engine='continuous-2d-v3',physics_dt=DT,minute_seconds=MINUTE_SECONDS,frames=self.frames)
        return result


def simulate_continuous(home,away,seed,style='balanced',config=None):
    return ContinuousSimulator(home,away,seed,style,config).run()
