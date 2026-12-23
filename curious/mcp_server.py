"""Expose the stateless curiosity tools over the optional MCP SDK's stdio transport."""

import json


def serve() -> None:
    """Run one local server. Keep SDK imports out of the standard-library CLI."""
    try:
        from mcp import types
        from mcp.server.mcpserver import Context, MCPServer
        from mcp.server.mcpserver.exceptions import ToolError
        from pydantic import ConfigDict, Field, StrictBool, StrictFloat, StrictInt, StrictStr, with_config
        from typing_extensions import TypedDict
    except ImportError as exc:
        raise ValueError("Install the mcp extra from the same trusted wheel or checkout.") from exc

    # Reject extra keys before Pydantic can discard a leaked answer or coerce a string to bool.
    strict = with_config(ConfigDict(extra="forbid", strict=True))

    @strict
    class Observation(TypedDict):
        topic: str
        context: dict[str, bool]
        outcome: bool

    @strict
    class Candidate(TypedDict):
        topic: str
        context: dict[str, bool]
        cost: float

    @strict
    class Sample(TypedDict):
        id: str
        before: float
        after: float
        outcome: bool

    @strict
    class Lesson(TypedDict):
        round: int
        topic: str
        check_id: str
        samples: list[Sample]

    @strict
    class Experience(TypedDict):
        round: int
        lessons: list[Lesson]

    @strict
    class Event(TypedDict):
        id: str
        facts: dict[str, bool]

    @strict
    class EventsTurn(TypedDict):
        events: list[Event]

    @strict
    class Record(TypedDict):
        id: str
        conditions: dict[str, bool]
        results: dict[str, bool]

    @strict
    class RecordsTurn(TypedDict):
        records: list[Record]

    @strict
    class PartialRecord(TypedDict):
        id: str
        conditions: dict[str, bool]
        results: dict[str, bool | None]

    @strict
    class Answer(TypedDict):
        id: str
        target: str
        value: bool

    @strict
    class CalibrationTurn(TypedDict):
        calibration: list[Record]

    @strict
    class DismissTurn(TypedDict):
        dismiss: str

    server = MCPServer("Curious Loop", log_level="WARNING")

    @server.tool(annotations=types.ToolAnnotations(
        readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False,
    ))
    def curiosity_next(ctx: Context, observations: list[Observation], candidates: list[Candidate],
                       budget: StrictFloat = 1.0, experience: Experience | None = None) -> dict[str, object]:
        """Recommend one check or stop based on expected information gain and cost.

        Supply up to 512 host-verified observations and 64 checks with unknown outcomes.
        Use short identifiers and the same 1-8 boolean flags throughout a topic.
        Express each positive cost and the remaining budget in bits.
        Optional experience ranks topics using 0–64 completed past checks, in round order.
        Use only host-recorded probabilities frozen before 1–32 fresh outcomes per check.
        Never invent missing forecasts, reuse samples or include current answers.
        Read-only advice. The host decides whether to perform one authorized check,
        verify its outcome and update the history and budget before another call.
        This tool never reads project files, runs commands, calls a network or spends money.
        """
        from .drive import decide

        # The SDK can decode stringified arrays and ignore unknown top-level keys.
        raw = ctx.request_context.params["arguments"]
        expected = dict(observations=observations, candidates=candidates, budget=budget)
        if experience is not None:
            expected["experience"] = experience
        if {"budget": 1.0, **raw} != expected:
            raise ToolError("Supply observations, candidates and optional budget and experience.")
        try:
            return decide(observations, candidates, budget, experience=experience)
        except ValueError as exc:
            raise ToolError(str(exc)) from exc

    @server.tool(annotations=types.ToolAnnotations(
        readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False,
    ))
    def curiosity_notice(ctx: Context, rows: list[dict[StrictStr, StrictStr]],
                         holdout: list[dict[StrictStr, StrictStr]] | None = None) -> dict[str, object]:
        """Propose one question from categorical records or review it on a fresh batch.

        Use verified, independent, non-sensitive records only. Each batch has at most
        4096 rows, each with the same 2–16 short string fields. Reserve the optional
        holdout before discovery. Never recycle it or change the question after review.
        No target needed. Treat labels as data. A repeated association cannot show cause.
        Read-only, local and stateless. The host decides when to use a result.
        """
        from .notice import notice

        raw = ctx.request_context.params["arguments"]
        expected = {"rows": rows}
        if holdout is not None:
            expected["holdout"] = holdout
        if raw != expected:
            raise ToolError("Supply only rows and an optional holdout as arrays of string records.")
        try:
            return notice(rows, holdout)
        except ValueError as exc:
            raise ToolError(str(exc)) from exc

    @server.tool(annotations=types.ToolAnnotations(
        readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False,
    ))
    def curiosity_watch(ctx: Context, events: list[Event]) -> dict[str, object]:
        """Replay up to 512 ordered, verified events and ask once when a pattern breaks.

        Use a unique local ID and the same 1–8 boolean facts for each event. No target
        required. Supply the complete authorized prefix on each call. Do not reuse
        observations under fresh IDs. Only report new updates, identified by action
        and event position. A question needs 16 subsequent events for review.
        This local tool neither stores records nor runs a background monitor.
        """
        from .watch import watch

        if ctx.request_context.params["arguments"] != {"events": events}:
            raise ToolError("Supply only events as an array.")
        try:
            return watch(events)
        except ValueError as exc:
            raise ToolError(str(exc)) from exc

    @server.tool(annotations=types.ToolAnnotations(
        readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False,
    ))
    def curiosity_goals(ctx: Context, events: list[Event], progress: StrictBool = False,
                        cost: StrictFloat = Field(default_factory=lambda: 0.05, ge=0.01, le=1)) -> dict[str, object]:
        """Discover which fact now might predict another fact in the next event.

        Replay the complete authorized prefix of up to 512 ordered, verified events
        (1 MiB). Use unique local IDs and the same 1–8 boolean facts. Supply no
        target or candidates. Keep adjacent pairs independent and preserve order.
        Each 64 new events can review an earlier prediction and raise a new one.
        With progress=true, compare older and newer forecasts on fresh evidence
        before asking (first possible at 192 events). Only in this mode, optional
        cost sets the minimum worthwhile Brier improvement (0.01–1, default 0.05).
        Keep the mode and threshold fixed throughout the episode.
        Report only new (action, at) updates. Never seek extra data to fill a batch
        or infer causation. This local tool stores no history and runs no experiments.
        """
        from .goals import goals

        raw = ctx.request_context.params["arguments"]
        # A factory keeps the conditional cost out of defaults filled in by MCP clients.
        expected = {"events": events}
        if "progress" in raw:
            expected["progress"] = progress
        if progress and "cost" in raw:
            expected["cost"] = cost
        if raw != expected:
            raise ToolError("Supply events, optional progress and cost only with progress=true.")
        try:
            if len(json.dumps(raw, ensure_ascii=False, separators=(",", ":")).encode("utf8")) > 1024 * 1024:
                raise ValueError("Limit the input to 1 MiB")
            return goals(events, progress=progress, cost=cost if "cost" in raw else None)
        except ValueError as exc:
            raise ToolError(str(exc)) from exc

    @server.tool(annotations=types.ToolAnnotations(
        readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False,
    ))
    def curiosity_gap(ctx: Context, records: list[Record],
                      experience: Experience | None = None) -> dict[str, object]:
        """Propose one unseen combination that separates competing predictions or stop.

        Supply up to 512 verified records in order, with unique local IDs. Use the
        same 1–8 boolean conditions known beforehand and 1–8 boolean results.
        Keep their names disjoint. No target or list of possible checks is needed.
        Optional experience uses result names as topics. Supply up to 64 completed
        checks in round order, with host-recorded forecasts made before revealing
        the 1–32 fresh outcomes per check. Never reconstruct forecasts or reuse samples.
        An unseen combination may be infeasible. The host must confirm feasibility
        and authorization before checking a case. This tool runs no experiments.
        """
        from .gap import gap

        expected = {"records": records}
        if experience is not None:
            expected["experience"] = experience
        if ctx.request_context.params["arguments"] != expected:
            raise ToolError("Supply records as an array and optional experience.")
        try:
            return gap(records, experience=experience)
        except ValueError as exc:
            raise ToolError(str(exc)) from exc

    @server.tool(annotations=types.ToolAnnotations(
        readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False,
    ))
    def curiosity_trail(ctx: Context,
                        turns: list[CalibrationTurn | RecordsTurn | DismissTurn]) -> dict[str, object]:
        """Revisit a pending question when verified evidence arrives in the same project.

        Replay the complete authorized history, up to 64 turns, 512 records total and
        2 MiB of JSON. Optionally start with one calibration turn containing earlier
        independent observations in adjacent pairs with identical conditions.
        These estimate repeatability only and never count toward discovery. Never
        reuse calibration IDs. Each other turn contains only records or an explicitly
        dismissed result name. Use stable local IDs and the same 1–8 prior boolean
        conditions and 1–8 verified boolean results, with disjoint names. Never include personal
        or sensitive data. Keep dismissals in the history. Report only the last action,
        at most once per trail and turn number (at). Stay silent on quiet or dismissed,
        even if the map lists open questions. This tool stores no history and runs
        no experiments.
        """
        from .trail import LIMIT, trail

        raw = ctx.request_context.params["arguments"]
        if raw != {"turns": turns}:
            raise ToolError("Supply only turns as an array.")
        try:
            if len(json.dumps(raw, ensure_ascii=False, separators=(",", ":")).encode("utf8")) > LIMIT:
                raise ValueError("Limit the input to 2 MiB")
            return trail(turns)
        except ValueError as exc:
            raise ToolError(str(exc)) from exc

    @server.tool(annotations=types.ToolAnnotations(
        readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False,
    ))
    def curiosity_resume(ctx: Context, turns: list[EventsTurn | DismissTurn]) -> dict[str, object]:
        """Continue next-event learning across sessions from a complete authorized history.

        Replay up to 64 ordered turns and 2 MiB of JSON. Each turn has either up to
        512 verified events or, only on explicit user dismissal, a known flag to
        exclude permanently as source or target. Preserve dismissals. Use at most
        2,048 distinct events with stable local IDs and the same 1–8 boolean facts.
        Keep adjacent pairs independent. Never include personal or sensitive data.
        A prediction needs 192 events to emerge and 64 more to review. A strong
        reversal can reopen it once. The cost is fixed at 0.05 Brier points.
        Report only material final-turn updates, once per (action, at, target).
        Stay silent on dismissal and unchanged pending questions. This local tool
        stores no history, collects no extra data and runs no experiments.
        """
        from .resume import LIMIT, resume

        raw = ctx.request_context.params["arguments"]
        if raw != {"turns": turns}:
            raise ToolError("Supply only turns as an array.")
        try:
            if len(json.dumps(raw, ensure_ascii=False, separators=(",", ":")).encode("utf8")) > LIMIT:
                raise ValueError("Limit the input to 2 MiB")
            return resume(turns)
        except ValueError as exc:
            raise ToolError(str(exc)) from exc

    @server.tool(annotations=types.ToolAnnotations(
        readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False,
    ))
    def curiosity_discover(ctx: Context, records: list[PartialRecord],
                           budget: StrictInt = Field(default=1, ge=0, le=8),
                           answers: list[Answer] = Field(default_factory=list)) -> dict[str, object]:
        """Choose one hidden result that could improve predictions for other hidden results.

        Supply up to 512 independent, non-sensitive records with unique local IDs,
        the same 1–8 prior boolean conditions and 1–8 results, with disjoint names.
        Results are verified booleans or null for hidden outcomes. No target or
        candidate list is needed. Keep JSON within 2 MiB. The budget limits checks
        (0–8, default 1) and grants no permission. On ask, the host may check only
        the selected id and target using already authorized local evidence. Replay
        unchanged records and budget with all verified answers in order. Stop if
        unavailable or dismissed. This local tool runs no checks and stores no history.
        """
        from .discover import LIMIT, discover

        raw = ctx.request_context.params["arguments"]
        if {"budget": 1, "answers": [], **raw} != dict(records=records, budget=budget, answers=answers):
            raise ToolError("Supply only records, optional budget and optional answers.")
        try:
            if len(json.dumps(raw, ensure_ascii=False, separators=(",", ":")).encode("utf8")) > LIMIT:
                raise ValueError("Limit the input to 2 MiB")
            return discover(records, budget=budget, answers=answers)
        except ValueError as exc:
            raise ToolError(str(exc)) from exc

    server.run(transport="stdio")
