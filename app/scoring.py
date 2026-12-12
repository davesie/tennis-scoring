"""
Tennis Scoring Logic

Rules:
- Points: 0, 15, 30, 40, game
- Deuce: At 40-40, must win by 2 consecutive points
- Games: First to 6 games wins a set (must win by 2)
- Tiebreak: At 6-6, play to 7 points (must win by 2)
- Super Tiebreak: 3rd set, play to 10 points (must win by 2)
- Sets: Best of 3
"""

import copy
from typing import Dict, Any

POINT_NAMES = ["0", "15", "30", "40"]


def create_initial_state() -> Dict[str, Any]:
    """Create a fresh score state."""
    return {
        "points": [0, 0],
        "games": [[0, 0], [0, 0], [0, 0]],
        "sets": [0, 0],
        "current_set": 0,
        "serving": 0,
        "is_tiebreak": False,
        "is_super_tiebreak": False,
        "tiebreak_points": [0, 0],
        "tiebreak_scores": [[0, 0], [0, 0], [0, 0]],  # final tiebreak scores per set
        "super_tiebreak_score": [0, 0],                # final super tiebreak score
        "tiebreak_first_server": None,                  # who served first in tiebreak
        "winner": None,
        "deuce_advantage": None,
        "initial_server_set": False
    }


def get_point_display(state: Dict[str, Any]) -> tuple[str, str]:
    """Get display strings for current points."""
    if state.get("is_tiebreak") or state.get("is_super_tiebreak"):
        tp = state.get("tiebreak_points", [0, 0])
        return str(tp[0]), str(tp[1])

    p1, p2 = state.get("points", [0, 0])

    # Deuce situations
    if p1 >= 3 and p2 >= 3:
        if state.get("deuce_advantage") == 0:
            return "AD", "-"
        elif state.get("deuce_advantage") == 1:
            return "-", "AD"
        else:
            return "40", "40"

    return POINT_NAMES[min(p1, 3)], POINT_NAMES[min(p2, 3)]


def format_set_cells(state: Dict[str, Any]) -> list:
    """Single source of truth for how each set column is displayed.

    Returns three cells (one per set), each:
        {"a", "b": games as strings,
         "a_sup", "b_sup": tiebreak score of the set's loser (or None),
         "show": whether this set is far enough along to display}

    The super tiebreak (3rd set) shows its point total in place of games.
    Used by every view so the games/tiebreak rendering lives in one place.
    """
    games = state.get("games", [[0, 0], [0, 0], [0, 0]])
    tb = state.get("tiebreak_scores", [[0, 0], [0, 0], [0, 0]])
    stb = state.get("super_tiebreak_score", [0, 0])
    sets = state.get("sets", [0, 0])
    current_set = state.get("current_set", 0)
    winner = state.get("winner")

    def show(i: int) -> bool:
        if i == 0:
            return True
        if i == 1:
            return current_set >= 1 or winner is not None
        return current_set >= 2 or (winner is not None and sets[0] == 1 and sets[1] == 1)

    cells = []
    for i in range(3):
        if i == 2 and (stb[0] or stb[1]):
            cells.append({
                "a": str(stb[0]), "b": str(stb[1]),
                "a_sup": None, "b_sup": None, "show": show(i),
            })
            continue
        ga, gb = games[i][0], games[i][1]
        ta, tbb = tb[i][0], tb[i][1]
        has_tb = bool(ta or tbb)
        cells.append({
            "a": str(ga), "b": str(gb),
            "a_sup": str(ta) if has_tb and ta < tbb else None,
            "b_sup": str(tbb) if has_tb and tbb < ta else None,
            "show": show(i),
        })
    return cells


def score_point(state: Dict[str, Any], team: int, super_tiebreak_final: bool = True) -> Dict[str, Any]:
    """
    Score a point for the given team (0 or 1).
    Returns the new state.
    """
    if state["winner"] is not None:
        return state

    new_state = copy.deepcopy(state)

    if new_state["is_super_tiebreak"]:
        _score_super_tiebreak_point(new_state, team)
    elif new_state["is_tiebreak"]:
        _score_tiebreak_point(new_state, team, super_tiebreak_final)
    else:
        _score_regular_point(new_state, team, super_tiebreak_final)

    return new_state


def _score_regular_point(state: Dict[str, Any], team: int, super_tiebreak_final: bool):
    """Handle scoring in a regular game."""
    other = 1 - team
    p_team = state["points"][team]
    p_other = state["points"][other]

    # Handle deuce situations
    if p_team >= 3 and p_other >= 3:
        if state["deuce_advantage"] == team:
            # Team with advantage wins game
            _win_game(state, team, super_tiebreak_final)
        elif state["deuce_advantage"] == other:
            # Back to deuce
            state["deuce_advantage"] = None
        else:
            # Gain advantage
            state["deuce_advantage"] = team
    elif p_team >= 3:
        # Win the game
        _win_game(state, team, super_tiebreak_final)
    else:
        # Regular point increment
        state["points"][team] += 1


def _win_game(state: Dict[str, Any], team: int, super_tiebreak_final: bool):
    """Handle winning a game."""
    current_set = state["current_set"]
    state["games"][current_set][team] += 1
    state["points"] = [0, 0]
    state["deuce_advantage"] = None

    games_team = state["games"][current_set][team]
    games_other = state["games"][current_set][1 - team]

    # Check for tiebreak at 6-6
    if games_team == 6 and games_other == 6:
        state["is_tiebreak"] = True
        state["tiebreak_points"] = [0, 0]
        # Receiver of last game serves first in tiebreak
        state["serving"] = 1 - state["serving"]
        state["tiebreak_first_server"] = state["serving"]
    # Check for set win (6 games with 2+ lead, or 7-6 after tiebreak)
    elif games_team >= 6 and games_team - games_other >= 2:
        _win_set(state, team, super_tiebreak_final)
    else:
        # Switch server
        state["serving"] = 1 - state["serving"]


def _score_tiebreak_point(state: Dict[str, Any], team: int, super_tiebreak_final: bool):
    """Handle scoring in a tiebreak."""
    state["tiebreak_points"][team] += 1
    total_points = sum(state["tiebreak_points"])

    # Switch server every 2 points (after first point)
    if total_points == 1 or (total_points > 1 and (total_points - 1) % 2 == 0):
        state["serving"] = 1 - state["serving"]

    # Check for tiebreak win (7+ points, win by 2)
    if state["tiebreak_points"][team] >= 7:
        if state["tiebreak_points"][team] - state["tiebreak_points"][1 - team] >= 2:
            # Win the tiebreak game — save score before resetting
            current_set = state["current_set"]
            state["tiebreak_scores"][current_set] = list(state["tiebreak_points"])
            state["games"][current_set][team] += 1
            state["is_tiebreak"] = False
            state["tiebreak_points"] = [0, 0]
            _win_set(state, team, super_tiebreak_final)


def _score_super_tiebreak_point(state: Dict[str, Any], team: int):
    """Handle scoring in a super tiebreak (10 points, win by 2)."""
    state["tiebreak_points"][team] += 1
    total_points = sum(state["tiebreak_points"])

    # Switch server every 2 points (after first point)
    if total_points == 1 or (total_points > 1 and (total_points - 1) % 2 == 0):
        state["serving"] = 1 - state["serving"]

    # Check for super tiebreak win (10+ points, win by 2)
    if state["tiebreak_points"][team] >= 10:
        if state["tiebreak_points"][team] - state["tiebreak_points"][1 - team] >= 2:
            # Win the match — save score before resetting
            state["super_tiebreak_score"] = list(state["tiebreak_points"])
            state["sets"][team] += 1
            state["is_super_tiebreak"] = False
            state["winner"] = team


def _win_set(state: Dict[str, Any], team: int, super_tiebreak_final: bool):
    """Handle winning a set."""
    state["sets"][team] += 1
    state["points"] = [0, 0]

    # Check for match win
    sets_to_win = 2  # Best of 3
    if state["sets"][team] >= sets_to_win:
        state["winner"] = team
        return

    # Move to next set
    state["current_set"] += 1

    # Determine server for next set
    tiebreak_server = state.get("tiebreak_first_server")
    if tiebreak_server is not None:
        # After a tiebreak: receiver of first TB point serves next set
        state["serving"] = 1 - tiebreak_server
        state["tiebreak_first_server"] = None
    else:
        # Normal set end: switch server
        state["serving"] = 1 - state["serving"]

    # Check if this is the final set and super tiebreak is enabled
    if state["current_set"] == 2 and super_tiebreak_final:
        # Third set is a super tiebreak
        state["is_super_tiebreak"] = True
        state["tiebreak_points"] = [0, 0]


def score_game(state: Dict[str, Any], team: int, super_tiebreak_final: bool = True) -> Dict[str, Any]:
    """
    Score a whole game for the given team (0 or 1).
    This skips point-by-point scoring and awards the game directly.
    Cannot be used during tiebreaks - use score_point instead.
    Returns the new state.
    """
    if state["winner"] is not None:
        return state

    # During tiebreaks, you can't award a whole game
    if state["is_tiebreak"] or state["is_super_tiebreak"]:
        return state

    new_state = copy.deepcopy(state)

    # Reset points and award the game
    new_state["points"] = [0, 0]
    new_state["deuce_advantage"] = None
    _win_game(new_state, team, super_tiebreak_final)

    return new_state


def _set_decided(games: list) -> bool:
    """A regular set is over at 6+ games with a 2-game lead, or 7-6."""
    a, b = games
    return (max(a, b) >= 6 and abs(a - b) >= 2) or sorted([a, b]) == [6, 7]


def reopen_state(state: Dict[str, Any], super_tiebreak_final: bool = True) -> Dict[str, Any]:
    """Turn a finished match back into a playable one, keeping the score.

    Used when a match was ended by mistake (e.g. a final result entered at
    6:3 5:3). Completed sets stay completed; play resumes in the first set that
    isn't decided yet. If every played set is decided (a regularly finished
    match), the last set is reopened so the score can still be corrected.
    Current-game points restart at 0 (they aren't stored once a match ends).
    """
    new_state = {**create_initial_state(), **copy.deepcopy(state)}
    games = [list(g) for g in (new_state.get("games") or [[0, 0]] * 3)]
    games += [[0, 0]] * (3 - len(games))
    tb_scores = [list(t) for t in (new_state.get("tiebreak_scores") or [[0, 0]] * 3)]
    tb_scores += [[0, 0]] * (3 - len(tb_scores))
    stb = list(new_state.get("super_tiebreak_score") or [0, 0])

    def decided(i):
        if i == 2 and super_tiebreak_final:
            return max(stb) >= 10 and abs(stb[0] - stb[1]) >= 2
        return _set_decided(games[i])

    def set_winner(i):
        pair = stb if (i == 2 and super_tiebreak_final) else games[i]
        return 0 if pair[0] > pair[1] else 1

    # Walk the sets in order: count decided ones until the first open set
    sets = [0, 0]
    current = None
    last_decided = None
    for i in range(3):
        if max(sets) >= 2:
            break
        if decided(i):
            sets[set_winner(i)] += 1
            last_decided = i
        else:
            current = i
            break

    if current is None:
        # Every played set is decided → reopen the last one
        current = last_decided if last_decided is not None else 0
        if last_decided is not None:
            sets[set_winner(last_decided)] -= 1

    new_state.update({
        "games": games,
        "sets": sets,
        "current_set": current,
        "winner": None,
        "points": [0, 0],
        "deuce_advantage": None,
        "is_tiebreak": False,
        "is_super_tiebreak": False,
        "tiebreak_points": [0, 0],
        "tiebreak_scores": tb_scores,
    })

    if current == 2 and super_tiebreak_final:
        # Match tiebreak: continue from its last score
        new_state["is_super_tiebreak"] = True
        new_state["tiebreak_points"] = stb
        new_state["super_tiebreak_score"] = [0, 0]
    elif sorted(games[current]) == [6, 7]:
        # Reopened 7-6 set → back into its tiebreak at the last tiebreak score
        games[current] = [6, 6]
        new_state["is_tiebreak"] = True
        new_state["tiebreak_points"] = tb_scores[current] if any(tb_scores[current]) else [0, 0]
        tb_scores[current] = [0, 0]
    elif games[current] == [6, 6]:
        new_state["is_tiebreak"] = True

    return new_state


def _empty_team_stats() -> Dict[str, int]:
    return {
        "points_won": 0,
        "aces": 0,
        "double_faults": 0,
        "winners": 0,
        "unforced_errors": 0,
        "forced_errors": 0,
    }


def compute_match_stats(point_log: list) -> Dict[str, Any]:
    """Aggregate per-team statistics from an append-only point log.

    Each entry: {"winner": 0|1, "server": 0|1, "set": int,
                 "outcome": None|"ace"|"winner"|"unforced_error"
                            |"forced_error"|"double_fault", "ts": str}

    Attribution:
        ace            -> point winner (server won outright)
        double_fault   -> the server (who lost the point)
        winner         -> point winner
        unforced/forced error -> the point loser
    """
    teams = {"a": _empty_team_stats(), "b": _empty_team_stats()}
    keys = ("a", "b")
    tagged = 0

    for entry in point_log or []:
        winner = entry.get("winner")
        if winner not in (0, 1):
            continue
        teams[keys[winner]]["points_won"] += 1

        outcome = entry.get("outcome")
        if not outcome:
            continue
        tagged += 1
        loser = 1 - winner
        server = entry.get("server")

        if outcome == "ace":
            teams[keys[winner]]["aces"] += 1
        elif outcome == "winner":
            teams[keys[winner]]["winners"] += 1
        elif outcome == "unforced_error":
            teams[keys[loser]]["unforced_errors"] += 1
        elif outcome == "forced_error":
            teams[keys[loser]]["forced_errors"] += 1
        elif outcome == "double_fault":
            # The server double-faulted and lost the point.
            credit = server if server in (0, 1) else loser
            teams[keys[credit]]["double_faults"] += 1

    total = sum(1 for e in (point_log or []) if e.get("winner") in (0, 1))
    return {"a": teams["a"], "b": teams["b"], "tagged": tagged, "total": total}


def _chip_label(state: Dict[str, Any]) -> Dict[str, str]:
    """Fixed team-A:team-B chip label for a state (AD -> 'A', '-' -> '40')."""
    a, b = get_point_display(state)
    if a == "AD":
        a, b = "A", "40"
    elif b == "AD":
        a, b = "40", "A"
    return {"a": a, "b": b}


def _chip_badge(state: Dict[str, Any]) -> str:
    """BP/SP/MP badge for the current state, or None.

    Finds the team holding a point to win the current game, then classifies:
    winning the match -> MP, winning the set -> SP, breaking serve -> BP.
    """
    holder = None
    if state["is_tiebreak"] or state["is_super_tiebreak"]:
        target = 10 if state["is_super_tiebreak"] else 7
        tp = state["tiebreak_points"]
        for t in (0, 1):
            if tp[t] >= target - 1 and tp[t] - tp[1 - t] >= 1:
                holder = t
    else:
        p = state["points"]
        for t in (0, 1):
            if p[t] >= 3 and (p[1 - t] < 3 or state.get("deuce_advantage") == t):
                holder = t
    if holder is None:
        return None

    if state["is_super_tiebreak"]:
        return "MP"

    cs = state["current_set"]
    g = state["games"][cs][holder] + 1
    o = state["games"][cs][1 - holder]
    wins_set = state["is_tiebreak"] or (g >= 6 and g - o >= 2)
    if wins_set:
        return "MP" if state["sets"][holder] + 1 >= 2 else "SP"
    if holder != state["serving"]:
        return "BP"
    return None


def build_point_by_point(point_log: list, super_tiebreak_final: bool = True) -> Dict[str, Any]:
    """Reconstruct a broadcast-style point-by-point timeline from the log.

    Replays the append-only point log through the scoring rules, so the page
    never re-implements tennis logic. Contains no outcome tags — safe to send
    to spectators during live play.

    Returns {"sets": [{"set": n, "games": [game, ...]}, ...]} where a game is
        {"server": 0|1, "winner": 0|1|None,   # None = game in progress
         "score": [games_a, games_b],          # within its set, after the game
         "tiebreak": bool, "super_tiebreak": bool,
         "quick": bool,                        # awarded via the Game button
         "chips": [{"a": "15", "b": "0", "badge": None|"BP"|"SP"|"MP"}]}
    """
    state = create_initial_state()
    sets_out: List[Dict[str, Any]] = []
    chips: List[Dict[str, Any]] = []
    game_server = None

    def _emit(set_idx: int, game: Dict[str, Any]) -> None:
        while len(sets_out) <= set_idx:
            sets_out.append({"set": len(sets_out) + 1, "games": []})
        sets_out[set_idx]["games"].append(game)

    def _games_total(st: Dict[str, Any]) -> int:
        return sum(g[0] + g[1] for g in st["games"]) + sum(st["sets"])

    for entry in point_log or []:
        is_marker = entry.get("kind") == "game"
        team = entry.get("team") if is_marker else entry.get("winner")
        if team not in (0, 1):
            continue

        prev = state
        if chips == [] and not is_marker:
            game_server = entry.get("server", prev["serving"])
        elif game_server is None:
            game_server = entry.get("server", prev["serving"])

        was_tb = prev["is_tiebreak"]
        was_stb = prev["is_super_tiebreak"]
        set_idx = prev["current_set"]

        if is_marker:
            state = score_game(prev, team, super_tiebreak_final)
        else:
            state = score_point(prev, team, super_tiebreak_final)

        game_over = (
            is_marker
            or _games_total(state) != _games_total(prev)
            or state["sets"] != prev["sets"]
            or state["winner"] is not None
        )

        if game_over:
            if was_stb:
                score = list(state.get("super_tiebreak_score", [0, 0]))
            else:
                score = list(state["games"][set_idx])
            _emit(set_idx, {
                "server": game_server if game_server is not None else prev["serving"],
                "winner": team,
                "score": score,
                "tiebreak": was_tb,
                "super_tiebreak": was_stb,
                "quick": is_marker,
                "chips": chips,
            })
            chips = []
            game_server = None
        else:
            chips.append({**_chip_label(state), "badge": _chip_badge(state)})

    if chips:
        _emit(state["current_set"], {
            "server": game_server if game_server is not None else state["serving"],
            "winner": None,
            "score": list(state["games"][state["current_set"]]),
            "tiebreak": state["is_tiebreak"],
            "super_tiebreak": state["is_super_tiebreak"],
            "quick": False,
            "chips": chips,
        })

    return {"sets": sets_out}


def get_score_summary(state: Dict[str, Any]) -> Dict[str, Any]:
    """Get a formatted summary of the current score."""
    point_a, point_b = get_point_display(state)

    return {
        "sets": state["sets"],
        "games": state["games"],
        "points": {"a": point_a, "b": point_b},
        "serving": state["serving"],
        "is_tiebreak": state["is_tiebreak"],
        "is_super_tiebreak": state["is_super_tiebreak"],
        "tiebreak_scores": state.get("tiebreak_scores", [[0, 0], [0, 0], [0, 0]]),
        "super_tiebreak_score": state.get("super_tiebreak_score", [0, 0]),
        "set_cells": format_set_cells(state),
        "current_set": state["current_set"],
        "winner": state["winner"],
    }
