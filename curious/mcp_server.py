"""Expose the stateless curiosity decision over the optional MCP SDK's stdio transport."""


def serve() -> None:
    """Run one local server. Keep SDK imports out of the standard-library CLI."""
    try:
        from mcp import types
        from mcp.server.mcpserver import Context, MCPServer
        from mcp.server.mcpserver.exceptions import ToolError
        from pydantic import ConfigDict, StrictFloat, with_config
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

    server = MCPServer("Curious Loop", log_level="WARNING")

    @server.tool(annotations=types.ToolAnnotations(
        readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False,
    ))
    def curiosity_next(ctx: Context, observations: list[Observation], candidates: list[Candidate],
                       budget: StrictFloat = 1.0) -> dict[str, object]:
        """Recommend one check or stop based on expected information gain and cost.

        Supply up to 512 host-verified observations and 64 checks with unknown outcomes.
        Use short identifiers and the same 1-8 boolean flags throughout a topic.
        Express each positive cost and the remaining budget in bits.
        Read-only advice. The host decides whether to perform one authorized check,
        verify its outcome and update the history and budget before another call.
        This tool never reads project files, runs commands, calls a network or spends money.
        """
        from .drive import decide

        # The SDK can decode stringified arrays and ignore unknown top-level keys.
        raw = ctx.request_context.params["arguments"]
        if {"budget": 1.0, **raw} != dict(observations=observations, candidates=candidates, budget=budget):
            raise ToolError("Supply only observations and candidates as arrays and an optional numeric budget.")
        try:
            return decide(observations, candidates, budget)
        except ValueError as exc:
            raise ToolError(str(exc)) from exc

    server.run(transport="stdio")
