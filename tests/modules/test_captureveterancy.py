"""A capture enables an academy's configured production tiers on that object."""
from types import SimpleNamespace

from test_plans import small  # noqa: F401,I001  (puts experimental/cnv on the path)
from engine.kernel import factory, interfaces  # noqa: E402


def test_only_the_captured_academy_publishes_its_production_tiers():
    tag = 'CaptureAndGiveUpgradeBehavior'
    blocks = [('', '<UpgradeMap OwnershipAmount="1" ProvidedUpgrade="Veteran" />')]
    data = {}

    def academy():
        thing = SimpleNamespace(template='Academy')
        (behavior,) = factory.build(thing, lambda _, name: blocks if name == tag else (), data)
        assert isinstance(behavior, interfaces.CaptureVeterancy)
        return behavior

    captured, preowned = academy(), academy()
    captured.activate()
    assert captured.active_tiers() == ((1, 'Veteran'),)
    assert preowned.active_tiers() is None
