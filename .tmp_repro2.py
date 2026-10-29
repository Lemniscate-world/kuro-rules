import sys, types
sys.path.insert(0, "scripts")
fake = types.ModuleType("kuro_llm")
def _boom(*a, **k):
    raise RuntimeError("no engine")
fake.ask = _boom
sys.modules["kuro_llm"] = fake
import post_brain as pb

# Draft EN (hub) qui contient du francais non traduit -> doit etre penalise
TXT = "Shipped the mesh MVP with 42 commits. Les resultats avec des donnees ici, 12 releases."
det_en, iss_en = pb.deterministic_score("hub", TXT, ["A", "B"], lang="en")
print("deterministic_score(lang=en) :", det_en, iss_en)
rep = pb.review_draft("hub", TXT, themes=["A", "B"], lang="en")
print("review_draft(lang=en)        :", rep["score_det"], rep["issues"])
print("MISMATCH (bug) :", rep["score_det"] != det_en, "| expected equal:", rep["score_det"] == det_en)
print()
print("--- review_draft lang='fr' (base FR) ---")
det_fr, iss_fr = pb.deterministic_score("hub", TXT, ["A", "B"], lang="fr")
rep_fr = pb.review_draft("hub", TXT, themes=["A", "B"], lang="fr")
print("det fr:", det_fr, "| review_draft fr:", rep_fr["score_det"], "| equal:", det_fr == rep_fr["score_det"])
