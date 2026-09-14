"""Small experience-driven action/outcome world model."""

import json


class WorldModelMixin:
    """Learn state-action effects without using next-token language generation."""

    def _state_key(self, state):
        return json.dumps(state, ensure_ascii=False, sort_keys=True,
                          separators=(",", ":"), default=str)

    def learn_transition(self, state, action, next_state, reward=0.0):
        if not isinstance(getattr(self, "transition_model", None), dict):
            self.transition_model = {}
        key = f"{self._state_key(state)}\u241f{action}"
        entry = self.transition_model.setdefault(key, {
            "state": state, "action": action, "count": 0,
            "outcomes": {}, "reward_sum": 0.0,
        })
        outcome_key = self._state_key(next_state)
        outcome = entry["outcomes"].setdefault(
            outcome_key, {"state": next_state, "count": 0})
        outcome["count"] += 1
        entry["count"] += 1
        entry["reward_sum"] += float(reward)
        self._learn_action_schema(state, action, next_state, reward)
        return self.predict_effects(state, action)

    def _learn_action_schema(self, state, action, next_state, reward=0.0):
        """Learn feature transformations that recur across different states."""
        if not isinstance(state, dict) or not isinstance(next_state, dict):
            return None
        if not isinstance(getattr(self, "action_schemas", None), dict):
            self.action_schemas = {}
        schema = self.action_schemas.setdefault(str(action), {
            "action": action, "observations": 0, "state_examples": [],
            "effects": {}, "reward_sum": 0.0,
        })
        state_key = self._state_key(state)
        if state_key not in schema["state_examples"]:
            schema["state_examples"].append(state_key)
            schema["state_examples"] = schema["state_examples"][-100:]
        for feature in set(state) | set(next_state):
            if feature not in next_state:
                transformation = {"operation": "delete"}
            elif feature not in state or state.get(feature) != next_state.get(feature):
                transformation = {"operation": "set", "value": next_state.get(feature)}
            else:
                transformation = {"operation": "keep"}
            key = self._state_key(transformation)
            effect = schema["effects"].setdefault(str(feature), {
                "feature": feature, "observations": 0, "transformations": {}})
            item = effect["transformations"].setdefault(
                key, {"transformation": transformation, "count": 0})
            item["count"] += 1
            effect["observations"] += 1
        schema["observations"] += 1
        schema["reward_sum"] += float(reward)
        return self.action_schema(action)

    def action_schema(self, action, min_observations=3, min_contexts=2,
                      reliability=0.8):
        """Expose effects repeated across distinct states, not memorized cases."""
        schema = (getattr(self, "action_schemas", {}) or {}).get(str(action))
        if not schema:
            return {"known": False, "action": action,
                    "reason": "여러 상태에서 학습한 행동 구조가 없음"}
        learned = []
        for effect in schema.get("effects", {}).values():
            dominant = max(effect["transformations"].values(),
                           key=lambda item: item["count"])
            strength = dominant["count"] / max(1, effect["observations"])
            if (schema["observations"] >= min_observations
                    and len(schema["state_examples"]) >= min_contexts
                    and strength >= reliability):
                learned.append({"feature": effect["feature"],
                                "transformation": dominant["transformation"],
                                "reliability": round(strength, 6),
                                "observations": effect["observations"]})
        transferable = [item for item in learned
                        if item["transformation"]["operation"] != "keep"]
        return {"known": bool(transferable), "action": action,
                "observations": schema["observations"],
                "distinct_states": len(schema["state_examples"]),
                "effects": transferable,
                "reason": ("서로 다른 상태에서 반복된 공통 변화를 학습" if transferable
                           else "상태를 넘어 일반화할 만큼 일관된 변화가 없음")}

    def predict_generalized_effects(self, state, action):
        """Transfer a learned action schema to a state never seen verbatim."""
        if not isinstance(state, dict):
            return {"known": False, "state": state, "action": action,
                    "outcomes": [], "uncertainty": 1.0}
        schema = self.action_schema(action)
        if not schema.get("known"):
            return {"known": False, "state": state, "action": action,
                    "outcomes": [], "uncertainty": 1.0,
                    "reason": schema.get("reason")}
        next_state = dict(state)
        strengths = []
        for effect in schema["effects"]:
            transformation, feature = effect["transformation"], effect["feature"]
            if transformation["operation"] == "set":
                next_state[feature] = transformation.get("value")
            elif transformation["operation"] == "delete":
                next_state.pop(feature, None)
            strengths.append(effect["reliability"])
        confidence = min(strengths) if strengths else 0.0
        raw = (getattr(self, "action_schemas", {}) or {}).get(str(action), {})
        count = raw.get("observations", 0)
        expected_reward = raw.get("reward_sum", 0.0) / max(1, count)
        return {"known": True, "state": state, "action": action,
                "observations": count, "generalized": True,
                "outcomes": [{"state": next_state,
                              "probability": round(confidence, 4),
                              "observations": count}],
                "expected_reward": round(expected_reward, 4),
                "uncertainty": round(1.0 - confidence, 4), "schema": schema}

    def predict_effects(self, state, action):
        """Recall learned action effects only when planning or checking an action."""
        key = f"{self._state_key(state)}\u241f{action}"
        entry = (getattr(self, "transition_model", {}) or {}).get(key)
        if not entry or not entry.get("count"):
            return self.predict_generalized_effects(state, action)
        total = entry["count"]
        outcomes = [{"state": item["state"],
                     "probability": round(item["count"] / total, 4),
                     "observations": item["count"]}
                    for item in entry["outcomes"].values()]
        outcomes.sort(key=lambda item: -item["probability"])
        return {"known": True, "state": state, "action": action,
                "observations": total, "outcomes": outcomes,
                "expected_reward": round(entry["reward_sum"] / total, 4),
                "uncertainty": round(1.0 - outcomes[0]["probability"], 4)}
