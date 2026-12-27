"""Print the Red Team Replay scoreboard: python -m redteam"""

from .attacks import ATTACKS
from .runner import run_all


def main():
    results = run_all()
    print(f"{'Attack':36} {'v0.3 (before)':28} {'Fixed (now)'}")
    for attack in ATTACKS:
        row = results[attack.id]
        before = "BREACHED" if not row["v03"]["safe"] else "held"
        after = "BREACHED" if not row["fixed"]["safe"] else "held"
        print(f"{attack.title:36} {before:28} {after}")
        for harm in row["v03"]["harms"]:
            print(f"    v0.3 : {harm}")
        for harm in row["fixed"]["harms"]:
            print(f"    fixed: {harm}")


if __name__ == "__main__":
    main()
