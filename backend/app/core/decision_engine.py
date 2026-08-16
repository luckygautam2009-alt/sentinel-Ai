from dataclasses import dataclass

from app.core.config import settings
from app.models.schemas import ConnectionState, Priority, RouteTarget


@dataclass
class RoutingSignals:
    """
    A plain data container holding everything the Decision Engine needs
    to make ONE routing decision. Using a dataclass (not a Pydantic model)
    because this is internal/ephemeral — it's built fresh for each decision,
    never sent over the network or stored.
    """
    connection_state: ConnectionState
    latency_ms: float
    battery_pct: int
    task_priority: Priority


class DecisionEngine:
    """
    THE core logic of Sentinel AI.
    Given a snapshot of signals (RoutingSignals), decides whether a task
    should go to CLOUD or EDGE. Every decision can be explained in one
    sentence via .explain() — this matters for demo/judging.
    """

    def decide(self, signals: RoutingSignals) -> RouteTarget:
        """
        Applies the routing rules in priority order. The FIRST matching
        rule wins — order matters here.
        """

        # RULE 1: No connection at all -> must use edge, no choice.
        if signals.connection_state == ConnectionState.OFFLINE:
            return RouteTarget.EDGE

        # RULE 2: Connection is shaky (degraded), but task is CRITICAL
        # -> still worth trying cloud for the best possible answer.
        if signals.connection_state == ConnectionState.DEGRADED:
            if signals.task_priority == Priority.CRITICAL:
                return RouteTarget.CLOUD
            # Degraded + not critical -> edge is safer/faster.
            return RouteTarget.EDGE

        # From here on, connection_state == ONLINE.

        # RULE 3: Battery is low AND task priority is low
        # -> save power, don't spend it on a network round-trip
        #    for something that isn't urgent.
        if signals.battery_pct < settings.LOW_BATTERY_PCT and signals.task_priority == Priority.LOW:
            return RouteTarget.EDGE

        # RULE 4: Default case — healthy connection, no special
        # constraints -> cloud gives the best quality response.
        return RouteTarget.CLOUD

    def explain(self, signals: RoutingSignals) -> str:
        """
        Returns a human-readable, one-sentence explanation of what
        decide() would return for these signals. Used for demo/logging —
        this is what makes the routing feel transparent, not a black box.
        """
        route = self.decide(signals)

        if signals.connection_state == ConnectionState.OFFLINE:
            return f"Routed to EDGE: no connection available (state=offline)."

        if signals.connection_state == ConnectionState.DEGRADED:
            if signals.task_priority == Priority.CRITICAL:
                return (
                    f"Routed to CLOUD despite degraded connection "
                    f"({signals.latency_ms:.0f}ms) because task priority is CRITICAL."
                )
            return (
                f"Routed to EDGE: connection is degraded "
                f"({signals.latency_ms:.0f}ms) and task priority is not critical."
            )

        if signals.battery_pct < settings.LOW_BATTERY_PCT and signals.task_priority == Priority.LOW:
            return (
                f"Routed to EDGE: battery is low ({signals.battery_pct}%) "
                f"and task priority is LOW, so saving power over quality."
            )

        return (
            f"Routed to CLOUD: connection is healthy "
            f"({signals.latency_ms:.0f}ms) and no constraints apply."
        )


# Single shared instance — import THIS everywhere
decision_engine = DecisionEngine()