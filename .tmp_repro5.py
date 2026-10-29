import sys, os, tempfile
sys.path.insert(0, "scripts")
import post_brain as pb, gen_x_posts as gx

tmp = tempfile.mkdtemp(); ov = os.path.join(tmp, "ov.json")
pb.flag_term("hub", "secretterm", path=ov)
pb.OVERRIDES = ov
import importlib; importlib.reload(gx)
print("hub in POSTING_STRATEGIES:", "hub" in gx.POSTING_STRATEGIES)
print("hub strategy never:", gx.strategy_for("hub").get("never"))
print("lint_post('hub', contains secretterm):", gx.lint_post("hub", "Shipped 42 commits with secretterm inside, 12 releases."))
print()
print("--- apply_overrides on a project NOT in the registry ---")
strat = {"openquant": {"never": ["edge"]}}
pb.OVERRIDES = ov
pb.apply_overrides(strat)
print("strategies after apply_overrides:", strat)
print("openquant got muted term?", "secretterm" in strat.get("openquant", {}).get("never", []))
print()
print("--- case-sensitivity of flag_term ---")
ov2 = os.path.join(tmp, "ov2.json")
print("first flag OpenQuant:", pb.flag_term("OpenQuant", "contrefactuel", path=ov2))
print("then flag openquant (same term, other case):", pb.flag_term("openquant", "contrefactuel", path=ov2))
print(open(ov2, encoding="utf-8").read())
