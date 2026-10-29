import sys
sys.path.insert(0, "scripts")
import gen_x_posts as gx
print("strategy keys:", sorted(gx.POSTING_STRATEGIES.keys()))
print("Helium in strategies:", "helium" in gx.POSTING_STRATEGIES)
print("hub strategy:", gx.strategy_for("hub"))
