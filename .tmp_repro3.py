import sys
sys.path.insert(0, "scripts")
import gen_x_posts as gx
print("DEFAULT_STRATEGY:", gx.DEFAULT_STRATEGY)
print("hub in strategies:", "hub" in gx.POSTING_STRATEGIES)
print("openquant never_add applied:", "contrefactuel" in gx.strategy_for("OpenQuant").get("never", []))
# un terme NEUF flagge doit etre capture par lint_post
import post_brain as pb, tempfile, os
tmp = tempfile.mkdtemp(); ov = os.path.join(tmp,"ov.json")
pb.flag_term("OpenQuant", "backtest_lit", path=ov)
pb.OVERRIDES = ov
import importlib
importlib.reload(gx)
print("after reload, openquant never has backtest_lit:", "backtest_lit" in gx.strategy_for("OpenQuant").get("never", []))
print("lint catches:", gx.lint_post("OpenQuant", "We ran a backtest_lit over 12 months, 42 commits."))
