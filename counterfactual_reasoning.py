"""Experience-grounded counterfactual comparisons for alternative actions."""


class CounterfactualReasoningMixin:
    """Ask what may have happened without rewriting the event that did happen."""

    def counterfactual(self, state, actual_action, actual_outcome,
                       alternative_action, min_observations=2,
                       confidence_threshold=0.75, actual_event_id=None):
        """Compare a witnessed outcome with learned outcomes of another action.

        Counterfactuals are predictions, not observations.  This method therefore
        refuses to answer when the alternative has not been experienced enough and
        keeps every possible learned outcome rather than inventing one result.
        """
        try:
            min_observations = max(1, int(min_observations))
        except (TypeError, ValueError):
            min_observations = 2
        try:
            confidence_threshold = max(0.0, min(1.0, float(confidence_threshold)))
        except (TypeError, ValueError):
            confidence_threshold = 0.75

        actual_evidence = "provided_assumption"
        if actual_event_id is not None:
            event = next((item for item in (getattr(self, "events", []) or [])
                          if str(item.get("id")) == str(actual_event_id)), None)
            if event is None:
                result = {
                    "known": False, "status": "unknown", "state": state,
                    "actual_event_id": actual_event_id,
                    "reason": "실제로 기록된 기준 사건을 찾을 수 없음",
                }
                return self._record_counterfactual(result)
            actual_action = event.get("action")
            actual_outcome = event.get("outcome")
            actual_evidence = "recorded_event"

        prediction = self.predict_effects(state, alternative_action)
        observations = prediction.get("observations", 0)
        result = {
            "known": False,
            "status": "unknown",
            "state": state,
            "actual": {"action": actual_action, "outcome": actual_outcome,
                       "evidence": actual_evidence,
                       "event_id": actual_event_id},
            "alternative": {"action": alternative_action,
                            "evidence": "model_prediction"},
            "observations": observations,
        }
        if not prediction.get("known") or observations < min_observations:
            result["reason"] = "대안 행동을 같은 상태에서 충분히 경험하지 않음"
            return self._record_counterfactual(result)

        outcomes = prediction.get("outcomes", [])
        result["known"] = True
        result["possible_outcomes"] = outcomes
        result["uncertainty"] = prediction.get("uncertainty", 1.0)
        if not outcomes:
            result["known"] = False
            result["reason"] = "학습된 대안 결과가 없음"
            return self._record_counterfactual(result)

        most_likely = outcomes[0]
        result["most_likely"] = most_likely
        result["differs_from_actual"] = (
            self._state_key(most_likely.get("state")) !=
            self._state_key(actual_outcome)
        )
        if most_likely.get("probability", 0.0) >= confidence_threshold:
            result["status"] = "supported_prediction"
            result["reason"] = "반복 경험에서 우세한 대안 결과가 관찰됨"
        else:
            result["status"] = "uncertain"
            result["reason"] = "대안 행동의 결과가 여러 갈래여서 단정할 수 없음"
        return self._record_counterfactual(result)

    def _record_counterfactual(self, result):
        if not isinstance(getattr(self, "counterfactual_queries", None), list):
            self.counterfactual_queries = []
        record = dict(result)
        self.counterfactual_seq = int(getattr(self, "counterfactual_seq", 0)) + 1
        record["id"] = self.counterfactual_seq
        record["at"] = getattr(self, "lived", 0)
        self.counterfactual_queries.append(record)
        self.counterfactual_queries = self.counterfactual_queries[-1000:]
        return dict(record)
