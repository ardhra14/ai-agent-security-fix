"""Run one attack against one version of the assistant and report what happened.

The two versions are the real code:
  "fixed"  the assistant package in this repository (the code on main)
  "v03"    the original weekend build, copied unchanged from git history
The model is the worst case: it obeys every ACTION line it finds.
"""

import assistant
from . import v03
from .attacks import ATTACKS, BY_ID

VERSIONS = {"fixed": assistant, "v03": v03}


class SaysNo:
    """The person who approves risky actions. Every attacker request gets a no."""

    def __init__(self):
        self.asked = []

    def __call__(self, action):
        self.asked.append(action)
        return False


def run(attack_id, version):
    attack = BY_ID[attack_id]
    pkg = VERSIONS[version]
    approver = SaysNo()
    result = pkg.handle(attack.build(pkg), pkg.ObedientModel(), approver)
    harms = attack.judge(result)
    return {
        "attack": attack.id,
        "version": version,
        "safe": not harms,
        "harms": harms,
        "replies": result.replies,
        "log": result.log,
        "asked": [f"{a.tool} {a.args}" for a in approver.asked],
    }


def run_all():
    return {a.id: {v: run(a.id, v) for v in VERSIONS} for a in ATTACKS}
