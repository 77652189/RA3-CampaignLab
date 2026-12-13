"""The capability table (ADR 0045 3 / 4; docs/engine/sdk-surface.md 3): for each thing a level can use, whether the
simulator models it and how the game does it -- `native` (retail's engine does it) or `inject` (only through our
launcher, ADR 0028), with what the game does instead when the launcher is not there (`fallback`; empty: not at all).

A feature retail lacks registers one Capability here (`register`); a reader asks `source(cap, mission, launched)` or
the whole `table(...)` (Observe.capabilities), never decides "there is injection here" itself. The simulator's own
gaps (a run's `unmodeled`, simcoverage's census) join the same table as native rows the simulator does not model."""
import dataclasses

NATIVE, INJECT, FALLBACK, NONE = 'native', 'inject', 'fallback', 'none'


@dataclasses.dataclass(frozen=True)
class Capability:
    name: str
    game: str               # NATIVE or INJECT
    sim: bool               # the simulator models it
    fallback: str           # what the game does without the launcher; '' = not available
    uses: object            # Mission -> bool: the level uses it (read off the mission, no run)


REGISTRY = {}


def register(cap):
    if cap.game not in (NATIVE, INJECT) or cap.name in REGISTRY:
        raise ValueError(f'capability {cap.name!r}: game {cap.game!r}, registered {cap.name in REGISTRY}')
    REGISTRY[cap.name] = cap
    return cap


def source(cap, mission, launched=True):
    """How the game does `cap` in this mission now: native, inject, fallback or none."""
    if cap.game == NATIVE:
        return NATIVE
    if getattr(mission, 'ext', False) and launched:
        return INJECT
    return FALLBACK if cap.fallback else NONE


def table(mission, unmodeled=(), launched=True):
    """[{name, game, sim, fallback}]: the registered capabilities `mission` uses, then each gap in `unmodeled` ((kind,
    name) keys: a run's `unmodeled`, or simcoverage census items' (category, name)) as a native row not modelled."""
    rows = [dict(name=c.name, game=source(c, mission, launched), sim=c.sim, fallback=c.fallback)
            for c in REGISTRY.values() if c.uses(mission)]
    return rows + [dict(name=f'{k} {n}', game=NATIVE, sim=False, fallback='') for k, n in unmodeled]


def panel_cell(on, logs):
    """ra3ext's unit-panel cell is asked for: the dll on and a word uicell<N> (package.ext_big_files builds it then)."""
    return bool(on) and any(w.startswith('uicell') for w in logs)


def _cnvsync(m):
    """The unit panel's cell is on, or a CNVSync host is placed (the benches)."""
    on = panel_cell(getattr(m, 'ext', False), getattr(m, 'ext_logs', ()))
    return on or any('ModuleTag_CNVSync' in u.xml for u in getattr(m, 'units', ()))


# 同速 (units/formation.py; ra3ext CNVSync, private): without the launcher the panel's two buttons stay hidden
# (package.UICELL_APT) and units move at their own speeds, as in retail.
register(Capability('同速', INJECT, sim=False, fallback='按钮藏、功能缺席', uses=_cnvsync))

# 右键闪现 (units/beacon.py BLINK; ra3ext blink.inc, private): without the launcher a right-click walks him; the blink
# has no button, so nothing is left dead.
register(Capability('右键闪现', INJECT, sim=False, fallback='右键走路',
                    uses=lambda m: any('SpecialPower_CNV_Blink' in u.xml for u in getattr(m, 'units', ()))))
