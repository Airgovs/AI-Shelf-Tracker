"""Load and validate the YAML configuration."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
CONFIG_DIR = ROOT / "config"


@dataclass
class Alias:
    text: str
    case_sensitive: bool = False


@dataclass
class Brand:
    name: str
    aliases: list[Alias]
    domains: list[str] = field(default_factory=list)
    is_target: bool = False


@dataclass
class Prompt:
    id: str
    market: str
    language: str
    region: str
    intent: str
    branded: bool
    text: str
    demand: float


@dataclass
class Config:
    target: Brand
    competitors: list[Brand]
    markets: dict
    intents: dict
    prompts: list[Prompt]
    settings: dict
    providers: dict

    @property
    def brands(self) -> list[Brand]:
        return [self.target, *self.competitors]


def _load_yaml(path: Path) -> dict:
    with open(path, encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


def _parse_brand(raw: dict, is_target: bool) -> Brand:
    aliases = []
    for a in raw.get("aliases") or [raw["name"]]:
        if isinstance(a, dict):
            aliases.append(Alias(a["text"], bool(a.get("case_sensitive", False))))
        else:
            aliases.append(Alias(str(a)))
    return Brand(
        name=raw["name"],
        aliases=aliases,
        domains=[d.lower() for d in raw.get("domains", [])],
        is_target=is_target,
    )


def load_config(config_dir: Path | str = CONFIG_DIR, brands_file: str = "brands.yaml") -> Config:
    config_dir = Path(config_dir)
    brands_raw = _load_yaml(config_dir / brands_file)
    prompts_raw = _load_yaml(config_dir / "prompts.yaml")
    settings = _load_yaml(config_dir / "settings.yaml")
    providers = _load_yaml(config_dir / "providers.yaml")

    target = _parse_brand(brands_raw["target"], True)
    competitors = [_parse_brand(b, False) for b in brands_raw.get("competitors", [])]

    markets = prompts_raw["markets"]
    intents = {k: v.replace("{target}", target.name) for k, v in prompts_raw["intents"].items()}
    demand_defaults = settings.get("intent_demand", {})

    prompts: list[Prompt] = []
    seen: dict[str, int] = {}
    for p in prompts_raw["prompts"]:
        market = p["market"]
        if market not in markets:
            raise ValueError(f"Prompt uses unknown market '{market}': {p['text']}")
        if p["intent"] not in intents:
            raise ValueError(f"Prompt uses unknown intent '{p['intent']}': {p['text']}")
        base_id = p.get("id") or f"{market}-{p['intent']}"
        seen[base_id] = seen.get(base_id, 0) + 1
        pid = base_id if seen[base_id] == 1 else f"{base_id}-{seen[base_id]}"
        branded = "{target}" in p["text"]
        prompts.append(
            Prompt(
                id=pid,
                market=market,
                language=markets[market]["language"],
                region=markets[market].get("region", ""),
                intent=p["intent"],
                branded=branded,
                text=p["text"].replace("{target}", target.name),
                demand=float(p.get("demand", demand_defaults.get(p["intent"], 3))),
            )
        )

    return Config(
        target=target,
        competitors=competitors,
        markets=markets,
        intents=intents,
        prompts=prompts,
        settings=settings,
        providers=providers,
    )
