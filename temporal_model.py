"""Represent event order and learn activity durations from experience."""


class TemporalModelMixin:
    """Track time explicitly instead of inferring it from sentence order."""

    def absorb_temporal_event(self, event):
        if not isinstance(getattr(self, "temporal_events", None), dict):
            self.temporal_events = {}
        event_id = event.get("id")
        if event_id is not None:
            self.temporal_events[str(event_id)] = {
                "id": event_id, "kind": event.get("kind"), "at": event.get("at"),
                "actor": event.get("actor"), "action": event.get("action")}
            if len(self.temporal_events) > 5000:
                oldest = min(self.temporal_events,
                             key=lambda key: self.temporal_events[key].get("id", 0))
                del self.temporal_events[oldest]

    def temporal_relation(self, first_event_id, second_event_id):
        events = getattr(self, "temporal_events", {}) or {}
        first, second = events.get(str(first_event_id)), events.get(str(second_event_id))
        if not first or not second:
            return {"known": False, "first": first_event_id, "second": second_event_id,
                    "reason": "시간 관계를 비교할 사건 기록이 없음"}
        first_at, second_at = first.get("at"), second.get("at")
        if first_at is None or second_at is None:
            return {"known": False, "first": first_event_id, "second": second_event_id,
                    "reason": "사건 시점이 기록되지 않음"}
        relation = "before" if first_at < second_at else \
            "after" if first_at > second_at else "simultaneous"
        return {"known": True, "first": first_event_id, "second": second_event_id,
                "relation": relation, "elapsed": second_at - first_at,
                "first_at": first_at, "second_at": second_at}

    def start_activity(self, activity, actor="self", at=None, context=None):
        if not isinstance(getattr(self, "active_intervals", None), dict):
            self.active_intervals = {}
        moment = getattr(self, "lived", 0) if at is None else at
        key = f"{actor}\u241f{activity}"
        if key in self.active_intervals:
            return {"started": False, "reason": "같은 활동이 이미 진행 중",
                    "interval": dict(self.active_intervals[key])}
        interval = {"activity": activity, "actor": actor, "start": moment,
                    "context": context or {}}
        self.active_intervals[key] = interval
        return {"started": True, "interval": dict(interval)}

    def finish_activity(self, activity, actor="self", at=None):
        if not isinstance(getattr(self, "activity_durations", None), dict):
            self.activity_durations = {}
        key = f"{actor}\u241f{activity}"
        interval = (getattr(self, "active_intervals", {}) or {}).pop(key, None)
        if not interval:
            return {"finished": False, "reason": "시작 기록이 없는 활동"}
        moment = getattr(self, "lived", 0) if at is None else at
        duration = moment - interval["start"]
        if duration < 0:
            self.active_intervals[key] = interval
            return {"finished": False, "reason": "종료 시점이 시작보다 이름"}
        stats = self.activity_durations.setdefault(key, {
            "activity": activity, "actor": actor, "count": 0,
            "total": 0.0, "minimum": None, "maximum": None})
        stats["count"] += 1
        stats["total"] += float(duration)
        stats["minimum"] = duration if stats["minimum"] is None else min(stats["minimum"], duration)
        stats["maximum"] = duration if stats["maximum"] is None else max(stats["maximum"], duration)
        stats["mean"] = round(stats["total"] / stats["count"], 6)
        return {"finished": True, "duration": duration, "interval": interval,
                "duration_knowledge": self.activity_duration(activity, actor)}

    def activity_duration(self, activity, actor="self", min_examples=3):
        stats = (getattr(self, "activity_durations", {}) or {}).get(
            f"{actor}\u241f{activity}")
        learned = bool(stats and stats.get("count", 0) >= min_examples)
        return {"learned": learned, "activity": activity, "actor": actor,
                "mean": stats.get("mean") if learned else None,
                "observations": stats.get("count", 0) if stats else 0,
                "range": [stats.get("minimum"), stats.get("maximum")] if learned else None,
                "reason": ("반복된 실제 활동 시간에서 학습" if learned else
                           "전형적인 시간을 말하기에 경험이 부족함")}
