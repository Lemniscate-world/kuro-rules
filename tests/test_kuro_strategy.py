"""Tests kuro_strategy — OKR, pipeline, décisions (logique pure)."""

import json
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "scripts"))

import kuro_strategy as ks  # noqa: E402

FINANCE = {"mrr_monthly": 50.0, "runway_months": 1.0, "burn_rate_monthly": 25.0, "starting_cash": 0.0, "status": "critical"}
METRICS = {"averages": {"velocity_per_week": 1.06, "lead_time_days": 47.2}}
PIPELINE = {"interviews_7d": 1, "total": 4}


def _payload(runway=2.0, velocity=1.5, okr_avg=60.0, hit="1/2", itw=2,
             ci_fail=1, decisions=("velocity",)):
    okrs = [{"pct": okr_avg, "hit": hit.startswith("2"),
             "label": "O", "target": 100, "current": okr_avg, "key": "o"}]
    return {"finance": {"runway_months": runway, "burn_rate_monthly": 10.0,
                        "mrr_monthly": 5.0},
            "execution": {"velocity": velocity, "lead_time": 3.0,
                          "ci": {"failures": ci_fail}},
            "okr": okrs,
            "pipeline": {"total": 4, "interviews_7d": itw},
            "decisions": [{"key": k, "text": k, "status": "OPEN", "age_days": 1}
                          for k in decisions]}


def test_snapshot_entry_champs():
    e = ks.snapshot_entry(_payload(), "2026-10-06")
    assert (e["date"], e["runway_months"], e["velocity"]) == ("2026-10-06", 2.0, 1.5)
    assert e["okr_avg_pct"] == 60.0 and e["decisions_open"] == ["velocity"]


def test_snapshot_entry_cles_legacy():
    legacy = _payload()
    legacy["execution"] = {"velocity_per_week": 4.0, "lead_time_days": 9.0}
    e = ks.snapshot_entry(legacy, "2026-10-06")
    assert (e["velocity"], e["lead_time"]) == (4.0, 9.0)


def test_append_snapshot_idempotent_et_prune(tmp_path, monkeypatch):
    hist = tmp_path / "h.json"
    monkeypatch.setattr(ks, "HISTORY_FILE", hist)
    ks.append_snapshot(_payload(runway=2.0), today="2026-10-06")
    ks.append_snapshot(_payload(runway=3.0), today="2026-10-06")
    rows = ks.load_history()
    assert len(rows) == 1 and rows[0]["runway_months"] == 3.0
    ks.append_snapshot(_payload(), today="2020-01-01")
    assert any(r["date"] == "2020-01-01" for r in ks.load_history())
    ks.append_snapshot(_payload(), today="2026-10-07")
    assert not any(r["date"] == "2020-01-01" for r in ks.load_history()), "prune >400 j"
    monkeypatch.setattr(ks, "HISTORY_FILE", tmp_path / "nope" / "h.json")
    assert ks.append_snapshot(_payload(), today="2026-10-06")["date"] == "2026-10-06"


def test_monthly_deux_mois_et_vide():
    old = ks.snapshot_entry(_payload(runway=1.0, velocity=1.0, okr_avg=40.0,
                                     itw=0, ci_fail=3, decisions=("a", "b")),
                            "2026-09-05")
    new = ks.snapshot_entry(_payload(runway=2.0, velocity=2.0, okr_avg=80.0,
                                     itw=2, ci_fail=0, decisions=("b", "c")),
                            "2026-10-06")
    d = ks.monthly_digest([old, new], today="2026-10-06")
    assert d["status"] == "ok" and (d["from"], d["to"]) == ("2026-09", "2026-10")
    assert (d["runway_delta"], d["velocity_delta"]) == (1.0, 1.0)
    assert d["okr_avg_delta"] == 40.0
    assert d["decisions_opened"] == ["c"] and d["decisions_resolved"] == ["a"]
    assert ks.monthly_digest([new], today="2026-10-06")["status"] == "needs-history"
    assert ks.monthly_digest([], today="2026-10-06")["status"] == "needs-history"
    txt = ks.render_monthly(d)
    assert "2026-09 -> 2026-10" in txt and "nouvelle : c" in txt
    assert "historique insuffisant" in ks.render_monthly({"status": "x", "snapshots": 1})


def test_resolve_metric_finance():
    assert ks.resolve_metric("finance.mrr", {}, FINANCE, METRICS, PIPELINE) == 50.0


def test_resolve_metric_runway_null_sur_infini():
    f = dict(FINANCE, runway_months=None)
    assert ks.resolve_metric("finance.runway", {}, f, METRICS, PIPELINE) is None


def test_resolve_metric_manual():
    assert ks.resolve_metric("manual", {"current": 2}, FINANCE, METRICS, PIPELINE) == 2.0


def test_resolve_metric_pipeline():
    assert ks.resolve_metric("pipeline.interviews_7d", {}, FINANCE, METRICS, PIPELINE) == 1.0


def test_resolve_metric_tresorerie_et_cash():
    assert ks.resolve_metric("finance.treasury", {}, {"cash": 12.5}, METRICS, PIPELINE) == 12.5
    assert ks.resolve_metric("finance.cash", {}, {"starting_cash": 3.0}, METRICS, PIPELINE) == 3.0
    assert ks.resolve_metric("finance.treasury", {}, {"starting_cash": 7.0}, METRICS, PIPELINE) == 7.0
    assert ks.resolve_metric("finance.treasury", {}, {}, METRICS, PIPELINE) is None


def test_collect_pipeline_compte_les_signaux(tmp_path, monkeypatch):
    today = date.today().isoformat()
    old = (date.today() - timedelta(days=30)).isoformat()
    p = tmp_path / "pipeline.local.json"
    p.write_text(json.dumps({"entries": [
        {"date": today, "type": "dm", "insight": "x"},
        {"date": today, "type": "interview", "insight": "y"},
        {"date": old, "type": "dm", "insight": "vieux"},
    ]}), encoding="utf-8")
    monkeypatch.setattr(ks, "PIPELINE_FILE", p)
    out = ks.collect_pipeline()
    assert out["signals_7d"] == 2 and out["interviews_7d"] == 1


def test_plan_compliance_separe_actifs_et_dormants(tmp_path, monkeypatch):
    (tmp_path / "Actif" / ".git").mkdir(parents=True)
    (tmp_path / "Dormant" / ".git").mkdir(parents=True)
    import kuro_metrics
    monkeypatch.setattr(kuro_metrics, "build_payload",
                        lambda **k: {"projects": [
                            {"name": "Actif", "velocity_per_week": 2.0, "tracked": True},
                            {"name": "Dormant", "velocity_per_week": 0.0, "tracked": True},
                        ]})
    out = ks.plan_compliance(tmp_path)
    assert out["sans_plan_actifs"] == ["Actif"]
    assert out["dormants_sans_plan"] == 1
    d = ks.decisions(FINANCE, METRICS, {"overall": "green", "total": 10, "failures": 0}, [], {"signals_7d": 2}, out)
    assert any("1 repo(s) actif(s) sans PLAN.md" in x for x in d)


def test_okr_progress_hit_et_miss():
    okrs = [
        {"key": "a", "label": "A", "target": 100, "metric": "finance.mrr"},
        {"key": "b", "label": "B", "target": 1, "metric": "pipeline.interviews_7d"},
    ]
    out = ks.okr_progress(okrs, FINANCE, METRICS, PIPELINE)
    assert out[0]["hit"] is False and out[0]["pct"] == 50
    assert out[1]["hit"] is True and out[1]["pct"] == 100


def test_decisions_runway_critique():
    d = ks.decisions(FINANCE, METRICS, {"overall": "green", "total": 10, "failures": 0}, [], {"interviews_7d": 1})
    assert any("Runway critique" in x for x in d)


def test_decisions_pipeline_vide():
    d = ks.decisions(FINANCE, METRICS, {"overall": "green", "total": 10, "failures": 0}, [], {"interviews_7d": 0})
    assert any("Pipeline vide" in x for x in d)


def test_decisions_okr_sous_50():
    okrs = [{"key": "m", "label": "MRR", "target": 100, "current": 10.0, "pct": 10, "hit": False}]
    d = ks.decisions(FINANCE, METRICS, {"overall": "green", "total": 10, "failures": 0}, okrs, {"interviews_7d": 2})
    assert any("MRR" in x for x in d)


def test_decisions_aucune_si_vert():
    okrs = [{"key": "m", "label": "MRR", "target": 100, "current": 100.0, "pct": 100, "hit": True}]
    d = ks.decisions(
        {"runway_months": 12, "status": "healthy"},
        {"averages": {"velocity_per_week": 5}},
        {"overall": "green", "total": 10, "failures": 0},
        okrs,
        {"interviews_7d": 3},
    )
    assert d == []


def test_track_new_reste_new_le_meme_jour(tmp_path, monkeypatch):
    monkeypatch.setattr(ks, "DECISIONS_FILE", tmp_path / "dec.json")
    first, _ = ks.track_decisions([("a", "Texte A")])
    assert first[0]["status"] == "NEW"
    second, _ = ks.track_decisions([("a", "Texte A")])
    assert second[0]["status"] == "NEW"
    assert second[0]["age_days"] == 0


def test_track_resolved_puis_reouverture(tmp_path, monkeypatch):
    import json
    from datetime import date, timedelta
    store = tmp_path / "dec.json"
    monkeypatch.setattr(ks, "DECISIONS_FILE", store)
    ks.track_decisions([("a", "Texte A"), ("b", "Texte B")])
    # Simule le lendemain : "a" devient OPEN avec age, "b" disparait -> RESOLVED
    raw = json.loads(store.read_text(encoding="utf-8"))
    yesterday = (date.today() - timedelta(days=1)).isoformat()
    for v in raw.values():
        v["first_seen"] = yesterday
    store.write_text(json.dumps(raw), encoding="utf-8")
    opened, resolved = ks.track_decisions([("a", "Texte A")])
    assert [(d["key"], d["status"], d["age_days"]) for d in opened] == [("a", "OPEN", 1)]
    assert [(r["key"], r["status"]) for r in resolved] == [("b", "RESOLVED")]
    reopened, still = ks.track_decisions([("a", "Texte A"), ("b", "Texte B v2")])
    assert {d["key"]: d["status"] for d in reopened} == {"a": "OPEN", "b": "NEW"}
    assert still == []


def test_render_contient_les_sections():
    payload = ks.build_payload.__wrapped__() if hasattr(ks.build_payload, "__wrapped__") else None
    sample = {
        "generated_at": "2026-08-24T10:00:00+02:00",
        "finance": {"cash": 0, "burn": 25.0, "mrr": 0.0, "runway_label": "0 (trésorerie vide)", "status": "critical"},
        "execution": {"velocity": 1.06, "lead_time": 47.2, "ci": {"overall": "green", "total": 38, "failures": 0}},
        "okr": [{"key": "a", "label": "A", "target": 3, "current": 1.0, "pct": 33, "hit": False}],
        "pipeline": {"total": 1, "interviews_7d": 1, "last_insight": "douleur X", "next_steps": ["suivi"]},
        "decisions": ["Runway critique"],
    }
    text = ks.render(sample)
    assert "DIGEST STRATÉGIQUE" in text
    assert "OKR:" in text
    assert "Pipeline" in text
    assert "Runway critique" in text
    assert payload is None  # build_payload n'est pas wrappé, garde-fou du test


def test_plan_compliance_detecte_sans_plan(tmp_path):
    (tmp_path / "RepoA" / ".git").mkdir(parents=True)
    (tmp_path / "RepoB" / ".git").mkdir(parents=True)
    (tmp_path / "RepoB" / "PLAN.md").write_text("# plan\n", encoding="utf-8")
    (tmp_path / "NotaRepo").mkdir()
    out = ks.plan_compliance(tmp_path)
    assert out["total"] == 2
    assert out["sans_plan"] == ["RepoA"]
    assert out["actifs_sans_cap"] == []  # velocite inconnue en test -> pas d'exigence


def test_plan_compliance_actifs_sans_cap(tmp_path, monkeypatch):
    (tmp_path / "Actif" / ".git").mkdir(parents=True)
    (tmp_path / "Actif" / "PLAN.md").write_text("# plan\n", encoding="utf-8")
    import kuro_metrics
    monkeypatch.setattr(kuro_metrics, "build_payload",
                        lambda **k: {"projects": [{"name": "Actif", "velocity_per_week": 3.0}]})
    out = ks.plan_compliance(tmp_path)
    assert out["actifs_sans_cap"] == ["Actif"]


def test_campaign_guerre_bataille_gate():
    metrics = {"averages": {"velocity_per_week": 2.0},
               "projects": [{"name": "Top", "velocity_per_week": 4.0, "ci_failures": 1}],
               "pivot_candidates": []}
    okrs = [{"key": "m", "label": "MRR", "target": 100, "current": 10.0, "pct": 10, "hit": False}]
    camp = ks.campaign(metrics, okrs, {"last": None}, {"sans_plan": ["X"]})
    assert "MRR" in camp["guerre"]
    assert "Top" in camp["bataille"]
    assert "CI en echec" in camp["gate_necessite"]
    assert "R105" in camp["gate_consequences"]
    assert "sans PLAN" in camp["arene"]


def test_decisions_plans_et_render_campagne():
    d = ks.decisions(FINANCE, METRICS, {"overall": "green", "total": 10, "failures": 0}, [],
                     {"interviews_7d": 2},
                     {"sans_plan": ["A", "B"], "actifs_sans_cap": ["C"]})
    assert any("sans PLAN.md" in x for x in d)
    assert any("sans sous-plan" in x for x in d)
    text = ks.render({
        "generated_at": "2026-09-20T10:00:00+02:00",
        "finance": {"cash": 0, "burn": 1, "mrr": 0, "runway_label": "x", "status": "s"},
        "execution": {"velocity": 1, "lead_time": 2, "ci": {"total": 1, "failures": 0}},
        "okr": [], "pipeline": {"total": 0, "interviews_7d": 0, "last_insight": None, "next_steps": []},
        "decisions": [],
        "campaign": {"guerre": "G", "bataille": "B", "arene": "A",
                     "gate_necessite": "N", "gate_consequences": "C"},
        "plans": {"sans_plan": ["A"], "actifs_sans_cap": []},
    })
    assert "Campagne" in text and "Gate" in text and "sans PLAN.md" in text


def test_add_blocker_puis_promotion_et_completion(tmp_path, monkeypatch):
    store = tmp_path / "blockers.local.json"
    monkeypatch.setattr(ks, "BLOCKERS_FILE", store)
    t1 = ks.add_blocker("OpenQuant", "Pas de preuve de paiement", "1 test payant", today="2026-12-30")
    assert t1["id"] == "S-001" and t1["status"] == "active"
    t2 = ks.add_blocker("NeuralDBG", "0 PR mergée", "1 PR mergée", today="2026-12-30")
    assert t2["id"] == "S-002" and t2["status"] == "pending"
    # Sans preuve -> refusé, rien ne bouge.
    bad = ks.complete_blocker("S-001", "", today="2026-12-31")
    assert bad["ok"] is False and "preuve" in bad["error"]
    # Seule la tâche active peut être clôturée.
    bad2 = ks.complete_blocker("S-002", "preuve valide", today="2026-12-31")
    assert bad2["ok"] is False and "active" in bad2["error"]
    ok = ks.complete_blocker("S-001", "facture #12 payée 10$", today="2026-12-31")
    assert ok["ok"] is True
    assert ok["done"]["status"] == "done" and ok["done"]["done_at"] == "2026-12-31"
    assert ok["next"]["id"] == "S-002" and ok["next"]["status"] == "active"
    board = ks.load_blockers()
    assert board["active_id"] == "S-002"
    assert board["history"][0]["proof"] == "facture #12 payée 10$"
    # Clôturer la dernière tâche vide la file proprement.
    ok2 = ks.complete_blocker("S-002", "PR #701 mergée", today="2027-01-02")
    assert ok2["ok"] is True and ok2["next"] is None
    assert ks.load_blockers()["active_id"] == ""


def test_blocker_summary_un_par_projet_et_file(tmp_path, monkeypatch):
    store = tmp_path / "blockers.local.json"
    monkeypatch.setattr(ks, "BLOCKERS_FILE", store)
    ks.add_blocker("OpenQuant", "B1", "D1", today="2026-12-30")
    ks.add_blocker("NeuralDBG", "B2", "D2", today="2026-12-30")
    ks.add_blocker("OpenQuant", "B3", "D3", today="2026-12-30")
    summary = ks.blocker_summary(today="2027-01-01")
    assert summary["active"]["id"] == "S-001" and summary["active"]["age_days"] == 2
    assert summary["queue_total"] == 2
    assert list(summary["by_project"].keys()) == ["OpenQuant", "NeuralDBG"]
    assert summary["by_project"]["OpenQuant"]["id"] == "S-001"
    assert summary["by_project"]["NeuralDBG"]["id"] == "S-002"
    assert set(summary["by_project"]["OpenQuant"]) == {"id", "blocker", "done_when", "status"}
    text = ks.render_blockers(summary)
    assert "S-001" in text and "OpenQuant" in text and "PAR PROJET" in text


def test_campaign_priorite_au_blocage_actif():
    metrics = {"averages": {"velocity_per_week": 2.0},
               "projects": [{"name": "Top", "velocity_per_week": 9.0, "ci_failures": 0}],
               "pivot_candidates": []}
    okrs = [{"key": "m", "label": "MRR", "target": 100, "current": 10.0, "pct": 10, "hit": False}]
    blockers = {"active": {"id": "S-001", "project": "OpenQuant", "blocker": "Pas de client",
                          "done_when": "1 paiement", "age_days": 4}}
    camp = ks.campaign(metrics, okrs, {"last": None}, {"sans_plan": []}, blockers)
    assert "S-001" in camp["bataille"] and "OpenQuant" in camp["bataille"]
    assert "Top" not in camp["bataille"]
    assert "1 paiement" in camp["gate_necessite"]


def test_tache_carried_reste_visible_et_reprend_apres_active(tmp_path, monkeypatch):
    store = tmp_path / "blockers.local.json"
    monkeypatch.setattr(ks, "BLOCKERS_FILE", store)
    ks.add_blocker("OpenQuant", "B1", "D1", today="2026-12-30")
    ks.add_blocker("Epure", "B2", "D2", today="2026-12-30")
    board = ks.load_blockers()
    board["tasks"][0]["status"] = "carried"
    board["tasks"][0]["carried_at"] = "2026-12-30"
    board["tasks"].append({
        "id": "S-003", "project": "TokenWise", "blocker": "B3", "done_when": "D3",
        "status": "active", "created_at": "2026-12-30", "started_at": "2026-12-30",
        "done_at": "", "proof": "",
    })
    board["active_id"] = "S-003"
    ks.save_blockers(board)
    summary = ks.blocker_summary(today="2026-12-30")
    assert summary["active"]["id"] == "S-003"
    assert [t["id"] for t in summary["queue"]] == ["S-001", "S-002"]
    assert summary["queue"][0]["status"] == "carried"
    assert summary["carried"][0]["id"] == "S-001"
    assert set(summary["by_project"]) == {"OpenQuant", "Epure", "TokenWise"}
    assert "reporté" in ks.render_blockers(summary)
    res = ks.complete_blocker("S-003", "preuve valide", today="2026-12-31")
    assert res["ok"] is True and res["next"]["id"] == "S-001"
    assert res["next"]["status"] == "active"


def test_render_affiche_tache_strategique():
    text = ks.render({
        "generated_at": "2026-12-30T10:00:00+01:00",
        "finance": {"cash": 0, "burn": 1, "mrr": 0, "runway_label": "x", "status": "s"},
        "execution": {"velocity": 1, "lead_time": 2, "ci": {"total": 1, "failures": 0}},
        "okr": [], "pipeline": {"total": 0, "interviews_7d": 0, "last_insight": None, "next_steps": []},
        "decisions": [],
        "blockers": {"active": {"id": "S-001", "project": "OpenQuant", "blocker": "Pas de client",
                                "done_when": "1 paiement", "age_days": 2},
                     "queue": [{"id": "S-002", "project": "LifeTrack", "blocker": "Friction"}],
                     "queue_total": 1, "by_project": {"OpenQuant": {}}, "done_count": 0, "total": 2},
        "group": {"messages_7d": 3, "total": 5, "signals_total": 1,
                  "last_signal": {"text": "Il faut parler aux clients"}},
    })
    assert "Tâche stratégique active" in text and "S-001" in text
    assert "Preuve attendue : 1 paiement" in text
    assert "File (1)" in text and "LifeTrack" in text
    assert "Groupe startup" in text


def test_collect_group_lit_messages_et_signaux(tmp_path, monkeypatch):
    from datetime import datetime, timezone
    msg_file = tmp_path / "group_messages.local.jsonl"
    sig_file = tmp_path / "group_signals.local.json"
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    msg_file.write_text(json.dumps({"ts": now, "sender": "A", "text": "bug bloquant"}) + "\n",
                        encoding="utf-8")
    sig_file.write_text(json.dumps({"signals": [{"ts": now, "text": "bug bloquant", "kind": "probleme"}],
                                    "last": {"ts": now, "text": "bug bloquant"}}), encoding="utf-8")
    monkeypatch.setattr(ks, "GROUP_MSG_FILE", msg_file)
    monkeypatch.setattr(ks, "GROUP_SIGNALS_FILE", sig_file)
    out = ks.collect_group()
    assert out["total"] == 1 and out["messages_7d"] == 1
    assert out["last_signal"]["text"] == "bug bloquant"
