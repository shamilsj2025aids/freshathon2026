from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _clip(value: float, lower: float, upper: float) -> float:
    return float(min(max(value, lower), upper))


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def _normalize_text(value: str) -> str:
    return " ".join(str(value or "").strip().split())


def _format_percent(value: Any) -> str:
    return f"{_safe_float(value, 0.0) * 100:.1f}%"


def _format_currency(value: Any) -> str:
    return f"${_safe_float(value, 0.0):,.0f}"


class CompetitorAIAdvisor:
    def default_memory(self) -> dict[str, Any]:
        return {
            "focus_counts": {},
            "preferred_topics": [],
            "remembered_notes": [],
            "recent_products": [],
            "updated_at": None,
        }

    def default_session(self, run_id: str) -> dict[str, Any]:
        return {
            "run_id": run_id,
            "messages": [],
            "updated_at": None,
        }

    def normalize_memory(self, memory: dict[str, Any] | None) -> dict[str, Any]:
        base = self.default_memory()
        if not isinstance(memory, dict):
            return base

        focus_counts = memory.get("focus_counts")
        preferred_topics = memory.get("preferred_topics")
        remembered_notes = memory.get("remembered_notes")
        recent_products = memory.get("recent_products")

        base["focus_counts"] = focus_counts if isinstance(focus_counts, dict) else {}
        base["preferred_topics"] = preferred_topics if isinstance(preferred_topics, list) else []
        base["remembered_notes"] = remembered_notes if isinstance(remembered_notes, list) else []
        base["recent_products"] = recent_products if isinstance(recent_products, list) else []
        base["updated_at"] = memory.get("updated_at")
        return base

    def normalize_session(self, run_id: str, session: dict[str, Any] | None) -> dict[str, Any]:
        base = self.default_session(run_id)
        if not isinstance(session, dict):
            return base

        messages = session.get("messages")
        base["messages"] = messages if isinstance(messages, list) else []
        base["updated_at"] = session.get("updated_at")
        return base

    def ensure_session(
        self,
        *,
        run_context: dict[str, Any],
        memory: dict[str, Any] | None,
        session: dict[str, Any] | None,
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        run_id = str(run_context.get("run_id") or "")
        normalized_memory = self.normalize_memory(memory)
        normalized_memory = self._remember_run_context(normalized_memory, run_context)
        normalized_session = self.normalize_session(run_id, session)
        if normalized_session["messages"]:
            return normalized_session, normalized_memory

        opening_message = self._build_opening_message(run_context, normalized_memory)
        normalized_session["messages"] = [opening_message]
        normalized_session["updated_at"] = opening_message["created_at"]
        return normalized_session, normalized_memory

    def answer(
        self,
        *,
        question: str,
        run_context: dict[str, Any],
        memory: dict[str, Any] | None,
        session: dict[str, Any] | None,
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        normalized_question = _normalize_text(question)
        normalized_memory = self.normalize_memory(memory)
        normalized_session, normalized_memory = self.ensure_session(
            run_context=run_context,
            memory=normalized_memory,
            session=session,
        )
        normalized_memory = self._update_memory_from_question(
            memory=normalized_memory,
            question=normalized_question,
            run_context=run_context,
        )

        user_message = self._build_message(role="user", content=normalized_question)
        history = [*normalized_session["messages"], user_message]
        assistant_message = self._build_reply(
            question=normalized_question,
            run_context=run_context,
            history=history,
            memory=normalized_memory,
        )

        normalized_session["messages"] = [*history, assistant_message]
        normalized_session["updated_at"] = assistant_message["created_at"]
        normalized_memory["updated_at"] = assistant_message["created_at"]
        return normalized_session, normalized_memory

    def summarize_memory(self, memory: dict[str, Any] | None) -> dict[str, Any]:
        normalized_memory = self.normalize_memory(memory)
        focus_counts = normalized_memory.get("focus_counts", {})
        focus_pairs = sorted(
            (
                (str(topic), int(count))
                for topic, count in focus_counts.items()
                if str(topic) and int(count) > 0
            ),
            key=lambda item: item[1],
            reverse=True,
        )
        preferred_topics = [topic for topic, _ in focus_pairs[:3]]
        normalized_memory["preferred_topics"] = preferred_topics
        normalized_memory["remembered_notes"] = normalized_memory.get("remembered_notes", [])[:6]
        normalized_memory["recent_products"] = normalized_memory.get("recent_products", [])[:5]
        return normalized_memory

    def _build_message(
        self,
        *,
        role: str,
        content: str,
        suggested_questions: list[str] | None = None,
    ) -> dict[str, Any]:
        return {
            "id": str(uuid.uuid4()),
            "role": role,
            "content": content,
            "suggested_questions": suggested_questions or [],
            "created_at": _now_iso(),
        }

    def _build_opening_message(self, run_context: dict[str, Any], memory: dict[str, Any]) -> dict[str, Any]:
        analysis = self._analysis(run_context)
        summary = run_context.get("summary") if isinstance(run_context.get("summary"), dict) else {}
        mode_analysis = run_context.get("mode_analysis") if isinstance(run_context.get("mode_analysis"), dict) else {}
        product_name = self._product_name(run_context)
        top_mistake = self._top_mistake(analysis)
        actions = self._as_list(analysis.get("recommended_actions"))[:3]
        warnings = self._insight_list(analysis, "warnings")[:2]
        lines = [f"Here is the current competitor briefing for {product_name}."]

        preferred_topics = self.summarize_memory(memory).get("preferred_topics", [])
        remembered_notes = self.summarize_memory(memory).get("remembered_notes", [])
        if preferred_topics:
            lines.append(
                f"I remember that you usually focus on {', '.join(preferred_topics[:3])} when you read market intelligence."
            )
        if remembered_notes:
            note = remembered_notes[0]
            if isinstance(note, dict) and note.get("note"):
                lines.append(f"Saved memory: {_normalize_text(str(note['note']))}")

        if top_mistake:
            lines.append(f"The clearest opening is this: {_normalize_text(top_mistake.get('mistake', ''))}")
        else:
            lines.append("No high-confidence competitor mistake was isolated from the current run.")

        lines.append(
            "The market is reading as "
            f"{analysis.get('competition_level', 'medium')} competition, current success probability is "
            f"{_format_percent(self._success_probability(analysis, 'current'))}, and the visible upside is "
            f"{_format_percent(self._potential_lift(analysis))} if you exploit the mistakes already on the board."
        )
        mode_insights = self._as_list(mode_analysis.get("insights"))
        if mode_insights:
            lines.append(f"Mode signal: {_normalize_text(mode_insights[0])}")
        if actions:
            lines.append("Highest-leverage moves right now:")
            lines.extend(f"{index + 1}. {_normalize_text(action)}" for index, action in enumerate(actions))
        if warnings:
            lines.append("Watch-outs:")
            lines.extend(f"- {_normalize_text(item)}" for item in warnings)
        if summary:
            lines.append(
                f"Current run: {_format_percent(summary.get('conversion_rate'))} conversion and "
                f"{_format_currency(summary.get('total_revenue'))} revenue."
            )
        return self._build_message(
            role="assistant",
            content="\n".join(lines),
            suggested_questions=self._suggested_questions(analysis),
        )

    def _build_reply(
        self,
        *,
        question: str,
        run_context: dict[str, Any],
        history: list[dict[str, Any]],
        memory: dict[str, Any],
    ) -> dict[str, Any]:
        analysis = self._analysis(run_context)
        if not analysis:
            return self._build_message(
                role="assistant",
                content="Competitor intelligence is unavailable for this run, so I do not have enough evidence to answer that. Run the simulation again first.",
            )

        lower_question = question.lower()
        chosen_mistake = self._pick_mistake(analysis=analysis, question=lower_question, history=history)

        if any(keyword in lower_question for keyword in ["remember", "memory", "what do you know", "what do you remember"]):
            content = self._memory_answer(memory=memory, run_context=run_context)
        elif any(keyword in lower_question for keyword in ["summary", "summarize", "brief", "overview", "recap"]):
            content = self._build_opening_message(run_context, memory)["content"]
        elif any(keyword in lower_question for keyword in ["success", "probability", "confidence", "chance", "metric", "numbers"]):
            content = self._metrics_answer(run_context=run_context, analysis=analysis)
        elif any(keyword in lower_question for keyword in ["revenue", "conversion", "demand", "market"]):
            content = self._demand_answer(run_context=run_context, analysis=analysis)
        elif any(keyword in lower_question for keyword in ["rank", "ranking", "outrank", "beat", "competition", "competitive"]):
            content = self._ranking_answer(analysis)
        elif any(keyword in lower_question for keyword in ["action", "move", "next step", "next steps", "improve", "fix", "do now", "recommend"]):
            content = self._action_answer(analysis)
        elif any(keyword in lower_question for keyword in ["risk", "warning", "danger", "threat", "watch"]):
            content = self._risk_answer(analysis)
        elif any(keyword in lower_question for keyword in ["opportunity", "gap", "hidden", "opening"]):
            content = self._opportunity_answer(analysis)
        elif chosen_mistake and any(
            keyword in lower_question
            for keyword in [
                "price",
                "pricing",
                "discount",
                "overpriced",
                "expensive",
                "position",
                "positioning",
                "trust",
                "review",
                "proof",
                "audience",
                "segment",
                "target",
                "buyer",
                "discovery",
                "engagement",
                "traffic",
                "listing",
                "thumbnail",
                "keywords",
                "mistake",
                "competitor",
            ]
        ):
            content = self._mistake_breakdown(chosen_mistake)
        else:
            content = self._fallback_answer(analysis)

        return self._build_message(
            role="assistant",
            content=content,
            suggested_questions=self._suggested_questions(analysis),
        )

    def _analysis(self, run_context: dict[str, Any]) -> dict[str, Any]:
        analysis = run_context.get("competitor_analysis")
        return analysis if isinstance(analysis, dict) else {}

    def _product_name(self, run_context: dict[str, Any]) -> str:
        config = run_context.get("config")
        if isinstance(config, dict) and config.get("product_name"):
            return str(config["product_name"])
        market_summary = run_context.get("market_summary")
        if isinstance(market_summary, dict) and market_summary.get("product_name"):
            return str(market_summary["product_name"])
        return "your product"

    def _success_probability(self, analysis: dict[str, Any], key: str) -> float:
        success_probability = analysis.get("success_probability")
        if not isinstance(success_probability, dict):
            return 0.0
        return _safe_float(success_probability.get(key), 0.0)

    def _potential_lift(self, analysis: dict[str, Any]) -> float:
        return max(
            self._success_probability(analysis, "potential_after_fix")
            - self._success_probability(analysis, "current"),
            0.0,
        )

    def _as_list(self, value: Any) -> list[str]:
        if not isinstance(value, list):
            return []
        return [_normalize_text(str(item)) for item in value if _normalize_text(str(item))]

    def _insight_list(self, analysis: dict[str, Any], key: str) -> list[str]:
        insights = analysis.get("insights")
        if not isinstance(insights, dict):
            return []
        return self._as_list(insights.get(key))

    def _top_mistake(self, analysis: dict[str, Any]) -> dict[str, Any] | None:
        mistakes = analysis.get("identified_mistakes")
        if isinstance(mistakes, list) and mistakes:
            first = mistakes[0]
            return first if isinstance(first, dict) else None
        return None

    def _suggested_questions(self, analysis: dict[str, Any]) -> list[str]:
        mistakes = analysis.get("identified_mistakes")
        questions: list[str] = []
        if isinstance(mistakes, list):
            topics = [self._mistake_topic(item if isinstance(item, dict) else {}) for item in mistakes]
            if "pricing" in topics:
                questions.append("Where are competitors overpriced right now?")
            if "positioning" in topics:
                questions.append("Which positioning weakness should I exploit first?")
            if "audience" in topics:
                questions.append("What audience pocket looks most under-served?")
        questions.append("How do I improve my ranking fastest?")
        questions.append("What do you remember about my strategy focus?")
        questions.append("What are the next three moves you recommend?")
        deduped: list[str] = []
        for question in questions:
            if question not in deduped:
                deduped.append(question)
        return deduped[:4]

    def _mistake_topic(self, mistake: dict[str, Any]) -> str:
        text = _normalize_text(
            f"{mistake.get('mistake', '')} {' '.join(self._as_list(mistake.get('evidence')))}"
        ).lower()
        if any(keyword in text for keyword in ["price", "overpriced", "discount"]):
            return "pricing"
        if any(keyword in text for keyword in ["positioning", "trust", "review", "proof"]):
            return "positioning"
        if any(keyword in text for keyword in ["audience", "segment"]):
            return "audience"
        if any(keyword in text for keyword in ["discovery", "engagement", "traffic", "listing"]):
            return "discovery"
        return "competition"

    def _pick_mistake(
        self,
        *,
        analysis: dict[str, Any],
        question: str,
        history: list[dict[str, Any]],
    ) -> dict[str, Any] | None:
        mistakes = [
            item
            for item in analysis.get("identified_mistakes", [])
            if isinstance(item, dict)
        ]
        if not mistakes:
            return None

        if any(keyword in question for keyword in ["first", "1st", "one"]):
            return mistakes[0]
        if any(keyword in question for keyword in ["second", "2nd", "two"]) and len(mistakes) > 1:
            return mistakes[1]
        if any(keyword in question for keyword in ["third", "3rd", "three"]) and len(mistakes) > 2:
            return mistakes[2]

        requested_topic = None
        if any(keyword in question for keyword in ["price", "pricing", "discount", "overpriced", "expensive"]):
            requested_topic = "pricing"
        elif any(keyword in question for keyword in ["position", "positioning", "trust", "review", "proof", "copy", "message"]):
            requested_topic = "positioning"
        elif any(keyword in question for keyword in ["audience", "segment", "target", "buyer", "customer"]):
            requested_topic = "audience"
        elif any(keyword in question for keyword in ["discovery", "engagement", "traffic", "listing", "thumbnail", "keywords"]):
            requested_topic = "discovery"

        if requested_topic:
            for mistake in mistakes:
                if self._mistake_topic(mistake) == requested_topic:
                    return mistake

        if any(keyword in question for keyword in ["biggest", "top", "main", "largest", "strongest"]):
            return mistakes[0]

        previous_questions = [
            str(item.get("content", "")).lower()
            for item in reversed(history)
            if isinstance(item, dict) and item.get("role") == "user"
        ]
        for previous_question in previous_questions:
            previous_pick = self._pick_mistake(analysis=analysis, question=previous_question, history=[])
            if previous_pick:
                return previous_pick
        return mistakes[0]

    def _mistake_breakdown(self, mistake: dict[str, Any]) -> str:
        evidence = self._as_list(mistake.get("evidence"))
        impact = mistake.get("impact") if isinstance(mistake.get("impact"), dict) else {}
        lines = [_normalize_text(str(mistake.get("mistake", "insufficient data"))), "", "Evidence:"]
        lines.extend(f"- {item}" for item in evidence)
        lines.append("")
        lines.append(
            f"Estimated impact: about {_format_percent(impact.get('success_probability_delta'))} of exploitable success gap."
        )
        lines.append(
            f"Competition effect: {_normalize_text(str(impact.get('competition_effect', 'insufficient data')))}"
        )
        lines.append(
            f"Ranking effect: {_normalize_text(str(impact.get('ranking_effect', 'insufficient data')))}"
        )
        return "\n".join(lines)

    def _metrics_answer(self, *, run_context: dict[str, Any], analysis: dict[str, Any]) -> str:
        summary = run_context.get("summary") if isinstance(run_context.get("summary"), dict) else {}
        market_summary = run_context.get("market_summary") if isinstance(run_context.get("market_summary"), dict) else {}
        return "\n\n".join(
            [
                f"Current success probability is {_format_percent(self._success_probability(analysis, 'current'))} and the modeled upside after fixing the visible market mistakes is {_format_percent(self._success_probability(analysis, 'potential_after_fix'))}.",
                f"Competition is {analysis.get('competition_level', 'medium')}, confidence in this read is {int(_safe_float(analysis.get('confidence_score'), 0.0))}/100, current conversion is {_format_percent(summary.get('conversion_rate'))}, and the latest run generated {_format_currency(summary.get('total_revenue'))} in gross revenue.",
                f"Recommendation lift is {_format_percent(market_summary.get('recommendation_lift'))} and competitor purchases landed at {int(_safe_float(market_summary.get('competitor_purchases'), 0.0))}.",
            ]
        )

    def _action_answer(self, analysis: dict[str, Any]) -> str:
        actions = self._as_list(analysis.get("recommended_actions"))
        opportunities = self._insight_list(analysis, "opportunities")[:2]
        lines = ["The shortest path to outplaying the field from this run is:"]
        lines.extend(f"{index + 1}. {action}" for index, action in enumerate(actions))
        lines.append("")
        lines.append("Best openings to press while rivals are still weak:")
        if opportunities:
            lines.extend(f"- {item}" for item in opportunities)
        else:
            lines.append("- insufficient data")
        return "\n".join(lines)

    def _ranking_answer(self, analysis: dict[str, Any]) -> str:
        mistakes = [
            item
            for item in analysis.get("identified_mistakes", [])
            if isinstance(item, dict)
        ]
        rank_signals = []
        for item in mistakes[:3]:
            impact = item.get("impact") if isinstance(item.get("impact"), dict) else {}
            rank_signals.append(_normalize_text(str(impact.get("ranking_effect", "insufficient data"))))
        lines = [f"Ranking pressure is being shaped by a {analysis.get('competition_level', 'medium')} competition field."]
        lines.append("The biggest ranking drags in this run are:")
        lines.extend(f"- {item}" for item in rank_signals or ["insufficient data"])
        lines.append("")
        lines.append(
            f"If you execute on the current recommendations quickly, the modeled success window moves from {_format_percent(self._success_probability(analysis, 'current'))} to {_format_percent(self._success_probability(analysis, 'potential_after_fix'))}."
        )
        return "\n".join(lines)

    def _risk_answer(self, analysis: dict[str, Any]) -> str:
        warnings = self._insight_list(analysis, "warnings")
        patterns = self._insight_list(analysis, "patterns")[:2]
        lines = ["Primary risks in this run:"]
        lines.extend(f"- {item}" for item in warnings or ["insufficient data"])
        lines.append("")
        lines.append("Pattern watch:")
        lines.extend(f"- {item}" for item in patterns or ["insufficient data"])
        return "\n".join(lines)

    def _opportunity_answer(self, analysis: dict[str, Any]) -> str:
        opportunities = self._insight_list(analysis, "opportunities")
        patterns = self._insight_list(analysis, "patterns")[:2]
        lines = ["The best market gaps exposed by this run are:"]
        lines.extend(f"- {item}" for item in opportunities or ["insufficient data"])
        lines.append("")
        lines.append("Why those gaps matter:")
        lines.extend(f"- {item}" for item in patterns or ["insufficient data"])
        return "\n".join(lines)

    def _demand_answer(self, *, run_context: dict[str, Any], analysis: dict[str, Any]) -> str:
        summary = run_context.get("summary") if isinstance(run_context.get("summary"), dict) else {}
        market_summary = run_context.get("market_summary") if isinstance(run_context.get("market_summary"), dict) else {}
        parts = [
            f"Demand is translating into {_format_percent(summary.get('conversion_rate'))} full-population conversion and {_format_currency(summary.get('total_revenue'))} in current-run revenue.",
        ]
        if market_summary.get("calibrated_demand_estimate") is not None:
            parts.append(
                f"The calibrated demand estimate is {_format_percent(market_summary.get('calibrated_demand_estimate'))}, which says the problem is not only raw interest but how well listings convert that interest."
            )
        if market_summary.get("average_active_conversion_rate") is not None:
            parts.append(
                f"Among shoppers who actually reached the offer, active conversion is averaging {_format_percent(market_summary.get('average_active_conversion_rate'))}."
            )
        parts.append(
            f"That matters because competitor mistakes are only useful if your own execution is strong enough to collect the demand they are wasting. Current upside from their mistakes is {_format_percent(self._potential_lift(analysis))}."
        )
        return "\n\n".join(parts)

    def _memory_answer(self, *, memory: dict[str, Any], run_context: dict[str, Any]) -> str:
        summary = self.summarize_memory(memory)
        preferred_topics = summary.get("preferred_topics", [])
        remembered_notes = summary.get("remembered_notes", [])
        recent_products = summary.get("recent_products", [])
        lines = ["Here is what I currently remember in the backend memory layer:"]
        if preferred_topics:
            lines.append(f"- Your recurring strategy focus has been {', '.join(preferred_topics[:3])}.")
        if recent_products:
            recent = recent_products[0]
            if isinstance(recent, dict) and recent.get("product_name"):
                lines.append(f"- The most recent product in memory is {recent['product_name']}.")
        if remembered_notes:
            lines.append("- Saved notes:")
            for item in remembered_notes[:3]:
                if isinstance(item, dict) and item.get("note"):
                    lines.append(f"  {_normalize_text(str(item['note']))}")
        if not preferred_topics and not remembered_notes:
            lines.append("- I only have light memory so far. Ask a few questions or tell me what to remember.")
        lines.append(
            f"- Current run anchor: {self._product_name(run_context)} in a {self._analysis(run_context).get('competition_level', 'medium')} competition market."
        )
        return "\n".join(lines)

    def _fallback_answer(self, analysis: dict[str, Any]) -> str:
        top_mistake = self._top_mistake(analysis)
        return "\n".join(
            [
                "I can answer that only from the current run's competitor and market signals.",
                "",
                f"Right now the strongest read is {_normalize_text(str((top_mistake or {}).get('mistake', 'insufficient data')))}, with {_format_percent(self._success_probability(analysis, 'current'))} current success probability in a {analysis.get('competition_level', 'medium')} competition field.",
                "Ask me about pricing, positioning, audience fit, discovery, ranking pressure, risks, memory, or next-step actions and I will stay evidence-based.",
            ]
        )

    def _remember_run_context(self, memory: dict[str, Any], run_context: dict[str, Any]) -> dict[str, Any]:
        recent_products = [
            item
            for item in memory.get("recent_products", [])
            if isinstance(item, dict)
        ]
        product_name = self._product_name(run_context)
        run_id = str(run_context.get("run_id") or "")
        existing = [
            item
            for item in recent_products
            if str(item.get("run_id") or "") != run_id
        ]
        recent_products = [
            {
                "run_id": run_id,
                "product_name": product_name,
                "recorded_at": _now_iso(),
            },
            *existing,
        ][:5]
        memory["recent_products"] = recent_products
        return memory

    def _update_memory_from_question(
        self,
        *,
        memory: dict[str, Any],
        question: str,
        run_context: dict[str, Any],
    ) -> dict[str, Any]:
        focus_counts = dict(memory.get("focus_counts", {}))
        for topic in self._topics_for_question(question):
            focus_counts[topic] = int(focus_counts.get(topic, 0)) + 1
        memory["focus_counts"] = focus_counts

        remembered_notes = [
            item
            for item in memory.get("remembered_notes", [])
            if isinstance(item, dict)
        ]
        note = self._extract_note(question)
        if note:
            deduped = [
                item
                for item in remembered_notes
                if _normalize_text(str(item.get("note", ""))).lower() != note.lower()
            ]
            remembered_notes = [
                {
                    "note": note,
                    "run_id": str(run_context.get("run_id") or ""),
                    "product_name": self._product_name(run_context),
                    "recorded_at": _now_iso(),
                },
                *deduped,
            ][:6]
            memory["remembered_notes"] = remembered_notes

        summarized = self.summarize_memory(memory)
        summarized["updated_at"] = _now_iso()
        return summarized

    def _topics_for_question(self, question: str) -> set[str]:
        lower_question = question.lower()
        topics: set[str] = set()
        if any(keyword in lower_question for keyword in ["price", "pricing", "discount", "overpriced", "expensive", "cheap"]):
            topics.add("pricing")
        if any(keyword in lower_question for keyword in ["position", "positioning", "trust", "review", "proof", "message", "branding", "copy"]):
            topics.add("positioning")
        if any(keyword in lower_question for keyword in ["audience", "segment", "target", "buyer", "customer"]):
            topics.add("audience")
        if any(keyword in lower_question for keyword in ["discovery", "engagement", "traffic", "listing", "thumbnail", "keyword", "visibility"]):
            topics.add("discovery")
        if any(keyword in lower_question for keyword in ["rank", "ranking", "competition", "competitive", "beat", "outrank"]):
            topics.add("ranking")
        if any(keyword in lower_question for keyword in ["next step", "action", "recommend", "improve", "fix", "what should i do", "move"]):
            topics.add("actions")
        if any(keyword in lower_question for keyword in ["risk", "warning", "threat", "danger", "watch"]):
            topics.add("risk")
        if any(keyword in lower_question for keyword in ["demand", "market", "conversion", "revenue"]):
            topics.add("demand")
        if any(keyword in lower_question for keyword in ["memory", "remember"]):
            topics.add("memory")
        if not topics:
            topics.add("general")
        return topics

    def _extract_note(self, question: str) -> str | None:
        lower_question = question.lower()
        markers = [
            "remember that ",
            "remember this ",
            "keep in mind ",
            "my focus is ",
            "i care about ",
            "we are targeting ",
            "our audience is ",
            "my audience is ",
            "my product is ",
            "we sell ",
        ]
        for marker in markers:
            if marker in lower_question:
                start_index = lower_question.index(marker) + len(marker)
                note = question[start_index:].strip(" .,:;-")
                normalized = _normalize_text(note)
                if 8 <= len(normalized) <= 220:
                    return normalized
        return None
