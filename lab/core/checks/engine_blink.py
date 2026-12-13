"""Engine extension D, the beacon trooper's right-click blink (work/re/d/d_beacon1_rightclick.md: probe rounds 186-190,
then D249's finish). Two troopers (units/beacon.py as shipped: BLINK, no button, no host module) at the west field;
through the launcher ra3ext adds a blink of each ready selected one after a right-click move (`blinkrw:` lines),
without it they walk. No expectations: the simulator plays no bench clicks.
Probe readings (rounds 186-190, a CNVBlink host, one trooper): the right-click move 0x214 carries only the point; a
hand-clicked blink is one 1ff message (power, point, object under the cursor, caster); alone or boxed with others he
blinks, others walk; in his reload or past MaxDistance he walks (CampBlinkBlink_mcp_1122_221252 / _221709).
  blink  box both with the Guardians, right-click near (both blink, the tanks walk), boxed again in their reload
         (all walk), wait 60 s, boxed, ~300 away (past 200: walk); work/re/d249_blink.py plain: without the launcher
"""
from maps import island
from modkit.parts import Mission, Test
from units import beacon as bc

PULL = (-200.0, 100.0)                                              # a Peacekeeper in the shallows
SQUAD = (250.0, -60.0)                                              # four Guardians on land east of him


def mission():
    # look_as=None: retail's button picture (11-22: our CNA_* icons are gone from the SDK's Art)
    unit = bc.beacon('CNV_BlinkHost', look_as=None, hop=200, hop_reload='60s')
    m = Mission(name='CampBlink', map=island, units=[unit], facts={})
    m.ext, m.ext_logs = True, ('units',)
    m.put(unit.id, 'west field', 0, 0, name='UNIT - CNV Blink', role='beacon')
    m.put(unit.id, 'west field', -20, 0, name='UNIT - CNV Blink 2', role='beacon 2')
    m.put('AlliedAntiInfantryInfantry', 'west field', *PULL, role='pulled')
    for dx, dy in ((-40, -40), (40, -40), (-40, 40), (40, 40)):     # the 10-22 hand pull aimed on Guardians on land
        m.put('AlliedAntiVehicleVehicleTech1', 'west field', SQUAD[0] + dx, SQUAD[1] + dy, role='squad')
    return m


def blink(m):
    # screen pixels: the bench's world -> screen is off for infantry on this camera (11-22: the trooper drawn at
    # (527, 510), not where to_screen put him)
    w = lambda s: ('bench_watch', dict(seconds=s, every=2, sheet=False, lines=2))
    rc = lambda x, y: ('bench_click', dict(x=x, y=y, world=False, right=True, look=True))
    box = lambda x0, y0, x1, y1: ('bench_box', dict(x0=x0, y0=y0, x1=x1, y1=y1, world=False, look=True))
    t = Test()
    # a hop drops them from the selection (D249), so each right-click boxes again; the box takes the Guardians too
    every = (200, 250, 1000, 650)
    t.bench = [box(*every), rc(640, 470), w(3),                         # mixed, short: both blink, the tanks walk
               box(*every), rc(560, 540), w(4),                         # in their reload: everyone walks
               w(60), box(*every), rc(1050, 620), w(6)]                 # reloaded, ~300 away (past 200): walk
    t.expect = []
    return t


# the builds this module makes and their checks (core/modkit/registry.py)
MISSION = {'engine_blink': mission}
CHECKS = {'engine_blink': {'blink': blink}}
