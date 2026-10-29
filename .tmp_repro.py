import sys, os
sys.path.insert(0, "scripts")
import post_brain as pb
import gen_x_posts as gx

FR_EN = "Shipped the mesh MVP with 42 commits and 12 releases. Details here for the team."
print("--- DEFECT 1: review_draft drops lang ---")
det_en, iss_en = pb.deterministic_score("Helium", FR_EN, ["A","B"], lang="en")
print("deterministic_score(lang=en) direct:", det_en, iss_en)
rep = pb.review_draft("Helium", FR_EN, themes=["A","B"], lang="en")
print("review_draft(lang=en) score_det :", rep["score_det"], rep["issues"])
print("EXPECT score_det == direct      :", rep["score_det"] == det_en)

print()
print("--- DEFECT 2: global_context muted key mismatch ---")
import json, tempfile
tmp = tempfile.mkdtemp()
ov = os.path.join(tmp, "ov.json")
pb.flag_term("OpenQuant", "contrefactuel", path=ov)
print("overrides file written:", open(ov).read().strip().replace("\n"," "))
pb.OVERRIDES = ov
ctx = pb.global_context()
print("ctx['muted'] ->", ctx["muted"])
print("EXPECT non-empty muted:", bool(ctx["muted"]))
print("context_block contains muted terms:", "contrefactuel" in pb.context_block(ctx))
