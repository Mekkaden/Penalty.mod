"""Train a shallow Decision Tree on a player's clips and parse human-readable 'Tell' rules."""

from collections import Counter
from dataclasses import dataclass
from typing import Dict, List, Tuple

import numpy as np
from sklearn.tree import DecisionTreeClassifier

# WHAT: Human-readable names and units for the 4 numeric features we feed into the tree.
# WHY:  Scikit-learn only sees column numbers (0, 1, 2, 3); this maps them back to plain English.
FEATURE_NAMES: List[str] = [
    "torso_lean_deg",
    "hip_angle_deg",
    "approach_angle_deg",
    "velocity_drop_pct",
]

FEATURE_LABELS: Dict[str, Tuple[str, str]] = {
    "torso_lean_deg": ("torso lean", "°"),
    "hip_angle_deg": ("hip angle", "°"),
    "approach_angle_deg": ("approach angle", "°"),
    "velocity_drop_pct": ("run-up velocity drop", "%"),
}


# WHAT: Input record representing ONE analyzed clip for a player.
# WHY:  Keeps pattern_miner.py independent of PostgreSQL or FastAPI schemas.
@dataclass
class ClipFeatureRow:
    torso_lean_deg: float
    hip_angle_deg: float
    approach_angle_deg: float
    velocity_drop_pct: float
    stutter_flag: bool
    goal_zone: str  # e.g. "Top-Left", "Bottom-Right"


# WHAT: One plain-English IF -> THEN scouting rule extracted from the Decision Tree.
# WHY:  Gives the frontend structured data (confidence %, clip count) alongside the sentence.
@dataclass
class TellRule:
    rule_text: str
    predicted_zone: str
    confidence_pct: float
    clip_count: int


# WHAT: Full scouting summary for a single player across all their uploaded clips.
# WHY:  Bundles strategy classification, heatmap counts, and "Tell" rules in one object.
@dataclass
class ScoutingSummary:
    strategy: str                   # "Keeper-Dependent" or "Keeper-Independent / Power"
    stutter_rate_pct: float         # % of clips where the striker stuttered (>40% speed drop)
    zone_counts: Dict[str, int]     # Shot count per goal zone for the 3x2 heatmap
    rules: List[TellRule]           # Plain-English IF -> THEN rules


# WHAT: Classify whether the striker waits for the keeper or relies on a fast power run-up.
# WHY:  A goalkeeper's diving timing completely changes depending on this strategy.
def classify_player_strategy(clips: List[ClipFeatureRow]) -> Tuple[str, float]:
    if not clips:
        return "Insufficient Data", 0.0

    stutter_count = sum(1 for c in clips if c.stutter_flag)
    stutter_rate_pct = round((stutter_count / len(clips)) * 100.0, 1)

    # If the striker stutters in at least 40% of clips, they read the keeper before kicking.
    strategy = (
        "Keeper-Dependent"
        if stutter_rate_pct >= 40.0
        else "Keeper-Independent / Power"
    )
    return strategy, stutter_rate_pct


# WHAT: Format one tree split (like "hip_angle_deg > 15.2") into clean English.
# WHY:  Turns raw math thresholds into something a goalkeeper can read in 2 seconds.
def _format_condition(feature_key: str, threshold: float, is_left_branch: bool) -> str:
    label, unit = FEATURE_LABELS[feature_key]
    operator = "<=" if is_left_branch else ">"
    return f"{label} {operator} {threshold:.1f}{unit}"


# WHAT: Walk every branch of a trained Decision Tree from root to leaf to extract rules.
# WHY:  Scikit-learn stores trees as flat arrays (children_left, children_right, threshold);
#       recursive DFS traversal turns each root-to-leaf path into an IF -> THEN sentence.
def _extract_rules_from_tree(
    clf: DecisionTreeClassifier,
    class_names: List[str],
) -> List[TellRule]:
    tree = clf.tree_
    rules: List[TellRule] = []

    def dfs(node_id: int, conditions: List[str]) -> None:
        left_child = int(tree.children_left[node_id])
        right_child = int(tree.children_right[node_id])

        # BLOCK 1 — Leaf node reached (no more splits): build the THEN outcome.
        if left_child == right_child:
            # sklearn >= 1.4 stores normalized proportions in tree.value, while
            # tree.n_node_samples always holds the exact integer clip count.
            proportions = tree.value[node_id][0]
            total_in_leaf = int(tree.n_node_samples[node_id])
            best_class_idx = int(np.argmax(proportions))
            val_sum = float(np.sum(proportions))
            predicted_zone = class_names[best_class_idx]
            confidence_pct = round(
                (float(proportions[best_class_idx]) / max(val_sum, 1e-9)) * 100.0, 1
            )

            if conditions:
                if_clause = " AND ".join(conditions)
                text = (
                    f"IF {if_clause} -> {predicted_zone} "
                    f"({confidence_pct:.0f}% of {total_in_leaf} clips)"
                )
            else:
                text = (
                    f"Default tendency -> {predicted_zone} "
                    f"({confidence_pct:.0f}% of {total_in_leaf} clips)"
                )

            rules.append(
                TellRule(
                    rule_text=text,
                    predicted_zone=predicted_zone,
                    confidence_pct=confidence_pct,
                    clip_count=total_in_leaf,
                )
            )
            return

        # BLOCK 2 — Internal split node: recurse left (<= threshold) and right (> threshold).
        feature_key = FEATURE_NAMES[int(tree.feature[node_id])]
        threshold = float(tree.threshold[node_id])

        dfs(left_child, conditions + [_format_condition(feature_key, threshold, True)])
        dfs(right_child, conditions + [_format_condition(feature_key, threshold, False)])

    dfs(0, [])
    # Sort so the rules backed by the most clips appear at the top
    rules.sort(key=lambda r: (r.clip_count, r.confidence_pct), reverse=True)
    return rules


# WHAT: Main entry point — mine strategy, heatmap counts, and IF -> THEN Tell rules.
# WHY:  Powers the entire Goalkeeper Scouting Dossier from a player's list of clips.
def mine_scouting_summary(clips: List[ClipFeatureRow]) -> ScoutingSummary:
    strategy, stutter_rate_pct = classify_player_strategy(clips)
    zone_counts = dict(Counter(c.goal_zone for c in clips))

    # BLOCK 1 — Guard against too few clips or zero variety (all shots to 1 corner).
    # WHY: A Decision Tree cannot split if there are <3 clips or only 1 unique target zone.
    unique_zones = sorted(zone_counts.keys())
    if len(clips) < 3 or len(unique_zones) < 2:
        if clips:
            top_zone, top_count = Counter(c.goal_zone for c in clips).most_common(1)[0]
            pct = round((top_count / len(clips)) * 100.0, 1)
            fallback_rule = TellRule(
                rule_text=(
                    f"Primary tendency -> {top_zone} ({pct:.0f}% of {len(clips)} clips). "
                    "Upload 3+ clips across multiple zones to unlock biomechanical splits."
                ),
                predicted_zone=top_zone,
                confidence_pct=pct,
                clip_count=len(clips),
            )
            return ScoutingSummary(strategy, stutter_rate_pct, zone_counts, [fallback_rule])
        return ScoutingSummary(strategy, stutter_rate_pct, zone_counts, [])

    # BLOCK 2 — Build the 2D feature matrix X and target vector y for scikit-learn.
    X = np.array(
        [
            [
                c.torso_lean_deg,
                c.hip_angle_deg,
                c.approach_angle_deg,
                c.velocity_drop_pct,
            ]
            for c in clips
        ],
        dtype=np.float32,
    )
    y = np.array([c.goal_zone for c in clips])

    # BLOCK 3 — Train a shallow Decision Tree (max_depth=2 for small datasets, 3 for 8+ clips).
    # WHY: Shallow depth prevents overfitting on 5-15 clips and keeps rules short (2-3 IFs).
    max_depth = 3 if len(clips) >= 8 else 2
    min_samples_leaf = 2 if len(clips) >= 6 else 1
    clf = DecisionTreeClassifier(
        max_depth=max_depth,
        min_samples_leaf=min_samples_leaf,
        random_state=42,
    )
    clf.fit(X, y)

    class_names = [str(c) for c in clf.classes_]
    rules = _extract_rules_from_tree(clf, class_names)

    return ScoutingSummary(
        strategy=strategy,
        stutter_rate_pct=stutter_rate_pct,
        zone_counts=zone_counts,
        rules=rules,
    )
