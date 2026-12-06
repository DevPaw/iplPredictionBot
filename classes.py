# ---------------------------------------------------------------
# STEP 1: all the classes for the IPL prediction bot
#
# Is-a (inheritance):  Batsman, Bowler -> Player
#                      AllRounder -> Batsman + Bowler
#                      WicketKeeper -> Batsman
# Has-a (composition): Match -> Team, Innings;  Team -> Player;
#                      Innings -> Ball
# Refers-to:           Ball -> Player objects;  Predictor -> Match
# ---------------------------------------------------------------


class Player:
    def __init__(self, name, team):
        self.name = name
        self.team = team

    def record_fielding(self, wicket_type):
        pass  


class Batsman(Player):
    def __init__(self, name, team):
        super().__init__(name, team)
        self.runs = 0
        self.balls_faced = 0
        self.is_out = False

    def record_batting(self, ball):
        self.runs += ball.runs_off_bat
        if ball.wides == 0:
            self.balls_faced += 1

    def strike_rate(self):
        if self.balls_faced == 0:
            return 0.0
        return round(self.runs * 100 / self.balls_faced, 1)

    def summary(self):
        return (f"{self.name} ({self.team}): {self.runs} off {self.balls_faced}, "
                f"SR {self.strike_rate()}")


class Bowler(Player):
    def __init__(self, name, team):
        super().__init__(name, team)
        self.legal_balls = 0
        self.runs_conceded = 0
        self.wickets = 0

    def record_bowling(self, ball):
        self.runs_conceded += ball.bowler_runs()
        if ball.is_legal():
            self.legal_balls += 1
        if ball.is_bowler_wicket():
            self.wickets += 1

    def overs(self):
        return f"{self.legal_balls // 6}.{self.legal_balls % 6}"

    def economy(self):
        if self.legal_balls == 0:
            return 0.0
        return round(self.runs_conceded * 6 / self.legal_balls, 2)

    def summary(self):
        return (f"{self.name} ({self.team}): {self.overs()} overs, "
                f"{self.runs_conceded} runs, {self.wickets} wkts, econ {self.economy()}")


class AllRounder(Batsman, Bowler):
    def summary(self):
        return Batsman.summary(self) + " | " + Bowler.summary(self)


class WicketKeeper(Batsman):
    def __init__(self, name, team):
        super().__init__(name, team)
        self.catches = 0
        self.stumpings = 0

    def record_fielding(self, wicket_type):
        if wicket_type in ("caught", "caught and bowled"):
            self.catches += 1
        elif wicket_type == "stumped":
            self.stumpings += 1


class Ball:
    BOWLER_WICKETS = ("bowled", "caught", "caught and bowled",
                      "lbw", "stumped", "hit wicket")
    NOT_OUT = ("", "retired hurt", "retired not out")

    def __init__(self, striker, non_striker, bowler, runs_off_bat=0,
                 wides=0, noballs=0, byes=0, legbyes=0, penalty=0,
                 wicket_type="", player_dismissed=None, fielder=None):
        # wides and noballs already include the 1-run penalty (dataset style)
        self.striker = striker
        self.non_striker = non_striker
        self.bowler = bowler
        self.runs_off_bat = runs_off_bat
        self.wides = wides
        self.noballs = noballs
        self.byes = byes
        self.legbyes = legbyes
        self.penalty = penalty
        self.wicket_type = wicket_type
        self.player_dismissed = player_dismissed  # a Batsman object or None
        self.fielder = fielder                    # a Player object or None

    def is_legal(self):
        return self.wides == 0 and self.noballs == 0

    def extras(self):
        return self.wides + self.noballs + self.byes + self.legbyes + self.penalty

    def team_runs(self):
        return self.runs_off_bat + self.extras()

    def bowler_runs(self):
        return self.runs_off_bat + self.wides + self.noballs

    def is_team_wicket(self):
        return self.wicket_type not in self.NOT_OUT

    def is_bowler_wicket(self):
        return self.wicket_type in self.BOWLER_WICKETS

    def apply(self):
        """Update every player involved. Call once per delivery."""
        self.striker.record_batting(self)
        self.bowler.record_bowling(self)
        if self.is_team_wicket():
            if self.player_dismissed:
                self.player_dismissed.is_out = True
            if self.fielder:
                self.fielder.record_fielding(self.wicket_type)


class Team:
    def __init__(self, name, players=None):
        self.name = name
        self.players = list(players or [])

    def add_player(self, player):
        self.players.append(player)

    def get_player(self, name):
        for p in self.players:
            if p.name == name:
                return p
        return None


class Innings:
    def __init__(self, batting_team, bowling_team, max_overs=20, target=None):
        self.batting_team = batting_team
        self.bowling_team = bowling_team
        self.max_overs = max_overs
        self.target = target          # None in the first innings
        self.balls = []
        self.score = 0
        self.wickets = 0
        self.legal_balls = 0

    def is_over(self):
        return (self.wickets >= 10
                or self.legal_balls >= self.max_overs * 6
                or (self.target is not None and self.score >= self.target))

    def add_ball(self, ball):
        if self.is_over():
            raise ValueError("Innings is already over")
        if ball.striker not in self.batting_team.players:
            raise ValueError(f"{ball.striker.name} is not in the batting team")
        if ball.bowler not in self.bowling_team.players:
            raise ValueError(f"{ball.bowler.name} is not in the bowling team")

        ball.apply()                       # players update themselves
        self.balls.append(ball)            # the innings updates its own totals
        self.score += ball.team_runs()
        if ball.is_team_wicket():
            self.wickets += 1
        if ball.is_legal():
            self.legal_balls += 1

    def overs(self):
        return f"{self.legal_balls // 6}.{self.legal_balls % 6}"

    def run_rate(self):
        if self.legal_balls == 0:
            return 0.0
        return round(self.score * 6 / self.legal_balls, 2)

    def balls_left(self):
        return self.max_overs * 6 - self.legal_balls

    def required_rate(self):
        if self.target is None or self.balls_left() <= 0:
            return None
        return round((self.target - self.score) * 6 / self.balls_left(), 2)

    def summary(self):
        return f"{self.batting_team.name}: {self.score}/{self.wickets} ({self.overs()} ov)"


class Match:
    def __init__(self, team1, team2, venue="", toss_winner=None, toss_decision=None):
        self.team1 = team1
        self.team2 = team2
        self.venue = venue
        self.toss_winner = toss_winner
        self.toss_decision = toss_decision   # "bat" or "field"
        self.innings = []

    def start_innings(self, batting_team, bowling_team, max_overs=20):
        if len(self.innings) >= 2:
            raise ValueError("Only 2 innings supported (no super over yet)")
        target = self.innings[0].score + 1 if self.innings else None
        inn = Innings(batting_team, bowling_team, max_overs, target)
        self.innings.append(inn)
        return inn

    def current_innings(self):
        return self.innings[-1] if self.innings else None

    def result(self):
        if len(self.innings) < 2 or not self.innings[1].is_over():
            return "In progress"
        first, second = self.innings
        if second.score >= first.score + 1:
            return f"{second.batting_team.name} won by {10 - second.wickets} wickets"
        if second.score == first.score:
            return "Tie"
        return f"{first.batting_team.name} won by {first.score - second.score} runs"


class Predictor:

    def features(self, match):
        inn = match.current_innings()
        if inn is None:
            return None
        return {
            "innings_number": len(match.innings),
            "score": inn.score,
            "wickets": inn.wickets,
            "legal_balls": inn.legal_balls,
            "balls_left": inn.balls_left(),
            "run_rate": inn.run_rate(),
            "required_rate": inn.required_rate(),
        }

    def predict(self, match):
        f = self.features(match)
        if f is None:
            return None
        if f["innings_number"] == 1:
            # naive: current run rate carried over the full innings
            inn = match.current_innings()
            return {"projected_score": round(f["run_rate"] * inn.max_overs)}
        if f["required_rate"] is None:
            return {"note": "chase finished"}
        return {"required_rate": f["required_rate"],
                "current_rate": f["run_rate"],
                "on_track": f["run_rate"] >= f["required_rate"]}
