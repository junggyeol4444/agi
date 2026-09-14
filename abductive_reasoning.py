"""Compare competing explanations without turning the first guess into a fact."""


class AbductiveReasoningMixin:
    """Maintain rival explanations and identify an observation that separates them."""

    def compare_explanations(self, observations, hypotheses):
        observations = observations if isinstance(observations, dict) else {}
        comparisons = []
        for hypothesis in hypotheses or []:
            predictions = hypothesis.get("predictions", {})
            if not isinstance(predictions, dict):
                predictions = {}
            matched, contradicted, untested = [], [], []
            for feature, expected in predictions.items():
                if feature not in observations:
                    untested.append(feature)
                elif observations[feature] == expected:
                    matched.append(feature)
                else:
                    contradicted.append({
                        "feature": feature, "expected": expected,
                        "observed": observations[feature],
                    })
            comparisons.append({
                "name": hypothesis.get("name"),
                "matched": matched, "contradicted": contradicted,
                "untested": untested,
                "assumptions": list(hypothesis.get("assumptions", []) or []),
                "predictions": predictions,
            })

        viable = [item for item in comparisons if not item["contradicted"]]
        # Do not hide rivals behind a synthetic probability. Evidence dominance is
        # explicit: more matched predictions, then fewer unsupported assumptions.
        viable.sort(key=lambda item: (-len(item["matched"]),
                                      len(item["assumptions"]),
                                      str(item["name"])))
        best = viable[0] if viable else None
        tied = ([item for item in viable
                 if (len(item["matched"]), len(item["assumptions"])) ==
                 (len(best["matched"]), len(best["assumptions"]))]
                if best else [])
        selected = best["name"] if best and len(tied) == 1 else None
        result = {
            "status": ("preferred" if selected else
                       "undecided" if viable else "all_contradicted"),
            "selected": selected, "comparisons": comparisons,
            "viable": [item["name"] for item in viable],
            "reason": ("관찰과 모순되지 않으며 더 많은 예측이 맞음" if selected else
                       "경쟁 설명을 구분할 관찰이 더 필요함" if viable else
                       "모든 설명이 현재 관찰과 충돌함"),
        }
        result["next_test"] = self.discriminating_observation(observations, viable)
        return self._record_abduction(result)

    def discriminating_observation(self, observations, hypotheses):
        """Find an unobserved feature for which viable explanations disagree."""
        candidates = {}
        for hypothesis in hypotheses or []:
            for feature, value in hypothesis.get("predictions", {}).items():
                if feature not in observations:
                    candidates.setdefault(feature, {})[hypothesis.get("name")] = value
        for feature in sorted(candidates, key=str):
            predictions = candidates[feature]
            distinct = {repr(value) for value in predictions.values()}
            if len(distinct) > 1:
                return {"feature": feature, "predictions": predictions,
                        "reason": "설명마다 다른 결과를 예측하는 관찰"}
        return None

    def _record_abduction(self, result):
        if not isinstance(getattr(self, "abductive_inquiries", None), list):
            self.abductive_inquiries = []
        self.abductive_seq = int(getattr(self, "abductive_seq", 0)) + 1
        record = dict(result, id=self.abductive_seq, at=getattr(self, "lived", 0))
        self.abductive_inquiries.append(record)
        self.abductive_inquiries = self.abductive_inquiries[-1000:]
        return dict(record)
