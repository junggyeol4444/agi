"""Deliberate over lived cases before accepting a generalized conclusion."""

import json


class ExperientialReasoningMixin:
    """Unify episodic cases and induced rules in one auditable reasoning pass."""

    def reason_from_experience(self, situation, min_cases=2):
        situation = situation if isinstance(situation, dict) else {}
        try:
            min_cases = max(1, int(min_cases))
        except (TypeError, ValueError):
            min_cases = 2
        context = situation.get("context") or {}
        cases = []
        for event in (getattr(self, "events", []) or []):
            if any(situation.get(field) is not None
                   and event.get(field) != situation.get(field)
                   for field in ("kind", "actor", "action", "object")):
                continue
            event_context = event.get("context") or {}
            shared = {key: value for key, value in context.items()
                      if event_context.get(key) == value}
            conflicts = [key for key, value in context.items()
                         if key in event_context and event_context[key] != value]
            if conflicts:
                continue
            cases.append({
                "event_id": event.get("id"), "outcome": event.get("outcome"),
                "source": event.get("source"), "shared_context": shared,
                "context": event_context,
            })

        candidates = {}
        for case in cases:
            key = json.dumps(case["outcome"], ensure_ascii=False, sort_keys=True,
                             separators=(",", ":"), default=str)
            candidate = candidates.setdefault(key, {
                "outcome": case["outcome"], "event_ids": [], "contexts": [],
                "direct_event_ids": [],
            })
            if case["event_id"] not in candidate["event_ids"]:
                candidate["event_ids"].append(case["event_id"])
            if case["context"] not in candidate["contexts"]:
                candidate["contexts"].append(case["context"])
            if (case["source"] in ("direct", "experiment")
                    and case["event_id"] not in candidate["direct_event_ids"]):
                candidate["direct_event_ids"].append(case["event_id"])

        ranked = list(candidates.values())
        ranked.sort(key=lambda item: (-len(item["direct_event_ids"]),
                                      -len(item["event_ids"]),
                                      json.dumps(item["outcome"], default=str)))
        sufficiently_observed = [item for item in ranked
                                 if len(item["direct_event_ids"]) >= min_cases]
        if len(sufficiently_observed) == 1:
            status, conclusion = "supported", sufficiently_observed[0]["outcome"]
            reason = "여러 직접 경험에서 같은 결과가 반복됨"
        elif len(sufficiently_observed) > 1:
            status, conclusion = "conflict", None
            reason = "충분히 관찰된 결과가 서로 달라 조건을 더 찾아야 함"
        elif ranked:
            status, conclusion = "hypothesis", None
            reason = "관련 경험은 있지만 일반화하기에는 직접 사례가 부족함"
        else:
            status, conclusion = "unknown", None
            reason = "관련된 직접 경험을 찾지 못함"

        trace = {
            "status": status, "conclusion": conclusion, "reason": reason,
            "situation": situation, "candidates": ranked,
            "retrieved_cases": len(cases),
            "knowledge_gap": None if status == "supported" else {
                "kind": "seek_varied_cases", "minimum_direct_cases": min_cases,
                "needed": max(0, min_cases - max(
                    [len(item["direct_event_ids"]) for item in ranked] or [0])),
            },
        }
        return self._record_experiential_reasoning(trace)

    def _record_experiential_reasoning(self, trace):
        if not isinstance(getattr(self, "reasoning_traces", None), list):
            self.reasoning_traces = []
        self.reasoning_seq = int(getattr(self, "reasoning_seq", 0)) + 1
        record = dict(trace, id=self.reasoning_seq, at=getattr(self, "lived", 0))
        self.reasoning_traces.append(record)
        self.reasoning_traces = self.reasoning_traces[-1000:]
        return dict(record)
