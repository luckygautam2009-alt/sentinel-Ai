from app.core.decision_engine import DecisionEngine, RoutingSignals
from app.models.schemas import ConnectionState, Priority, RouteTarget

engine = DecisionEngine()


def test_offline_always_routes_to_edge():
    """Rule 1: no connection at all -> edge, no matter what priority."""
    signals = RoutingSignals(ConnectionState.OFFLINE, 0, 100, Priority.CRITICAL)
    assert engine.decide(signals) == RouteTarget.EDGE


def test_degraded_and_critical_routes_to_cloud():
    """Rule 2a: shaky connection but task is CRITICAL -> still try cloud."""
    signals = RoutingSignals(ConnectionState.DEGRADED, 600, 100, Priority.CRITICAL)
    assert engine.decide(signals) == RouteTarget.CLOUD


def test_degraded_and_not_critical_routes_to_edge():
    """Rule 2b: shaky connection, task NOT critical -> edge is safer."""
    signals = RoutingSignals(ConnectionState.DEGRADED, 600, 100, Priority.NORMAL)
    assert engine.decide(signals) == RouteTarget.EDGE


def test_low_battery_and_low_priority_routes_to_edge():
    """Rule 3: online, but battery low + priority low -> save power via edge."""
    signals = RoutingSignals(ConnectionState.ONLINE, 100, 10, Priority.LOW)
    assert engine.decide(signals) == RouteTarget.EDGE


def test_low_battery_but_high_priority_still_routes_to_cloud():
    """Rule 3 should NOT trigger if priority isn't also LOW."""
    signals = RoutingSignals(ConnectionState.ONLINE, 100, 10, Priority.HIGH)
    assert engine.decide(signals) == RouteTarget.CLOUD


def test_online_healthy_defaults_to_cloud():
    """Rule 4: healthy connection, no constraints -> cloud by default."""
    signals = RoutingSignals(ConnectionState.ONLINE, 120, 90, Priority.NORMAL)
    assert engine.decide(signals) == RouteTarget.CLOUD


def test_explain_returns_a_non_empty_string():
    """explain() should always produce human-readable text, for every route."""
    signals = RoutingSignals(ConnectionState.OFFLINE, 0, 100, Priority.LOW)
    explanation = engine.explain(signals)
    assert isinstance(explanation, str)
    assert len(explanation) > 0