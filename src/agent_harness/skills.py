from importlib.resources import files

SKILLS = ("fixture-evidence",)


def load_skill(name: str) -> tuple[str, str]:
    if name not in SKILLS:
        raise ValueError("Unknown bundled skill.")
    resource = files("agent_harness").joinpath("skills", name, "SKILL.md")
    _, _, instructions = resource.read_text(encoding="utf-8").split("---", 2)
    return name, instructions.strip()
