"""Shared style and geometry access for the A-body drive comparison."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
V5 = HERE.parents[1]
sys.path[:0] = [str(V5 / d) for d in ("design", "modules/view", "shell", "motion")]

from plate import Page, INK, SUB, TEAL, RUST, RULE, PAPER, S, point
import interfaces

MODS = ("H1", "C1", "T1")
LEFT = (82, 1254)
LABEL = ("기존안", "저가안")
ID = ("M1", "E1")
ACCENT = (TEAL, RUST)


def models():
    from eco import modules_for as lowcost
    variants = [interfaces.modules_for("A"), lowcost("A")]
    for variant in variants:
        assert set(variant) == set(MODS)
        assert all(p.m.volume() > 0 for group in variant.values() for p in group.values())
    return variants


def intro(pg, title, sub):
    pg.text(82,79,title,66,INK,14)
    pg.text(82,153,sub,33,SUB,4)
    pg.line([(82,208),(2318,208)], RULE, 2)
    pg.text(2318,81,"말티즈   /   A안",34,TEAL,6,"rm")
    for i,x in enumerate(LEFT):
        pg.line([(x,208),(x+82,208)],ACCENT[i],7)
        pg.text(x,278,ID[i],49,ACCENT[i],14)
        pg.text(x+99,278,LABEL[i],48,INK,6)
