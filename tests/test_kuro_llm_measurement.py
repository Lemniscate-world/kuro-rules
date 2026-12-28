"""Tests hermétiques — mesure LLM kuro_llm (pricing v2, usage in/out/cached, stats, compare)."""

import json
from datetime import date

import pytest

import kuro_llm


def _write_usage(tmp_path, rows):
    path = tmp_path / "llm_usage.jsonl"
    path.write_text(
        "\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8"
    )
    return path


class TestPricingV2:
    def test_modeles_par_token(self):
        qwen = kuro_llm._model_rates("qwen4-35b-a3b", "modal")
        assert qwen is not None
        assert (qwen["input"], qwen["cached_input"], qwen["output"]) == (
            0.06, 0.003, 0.36,
        )
        assert qwen["key"] == "modal/qwen4-35b-a3b"
        assert kuro_llm._model_rates("modal/qwen4-35b-a3b", "modal")["output"] == 0.36
        # suffixe unique sans provider explicite
        assert kuro_llm._model_rates("qwen4-35b-a3b", "")["key"] == "modal/qwen4-35b-a3b"
        assert kuro_llm._model_rates("qwen4-35b-a3b", "inconnu")["key"] == \
            "modal/qwen4-35b-a3b"

    def test_honnetete_gratuit_et_inconnu(self):
        free = kuro_llm._model_rates("x/y:free", "openrouter")
        assert free["input"] == 0.0 and free["output"] == 0.0
        assert kuro_llm._model_rates("openai/gpt-4o", "openrouter") is None
        assert kuro_llm._model_rates("", "modal") is None
        assert kuro_llm._model_rates("", "groq")["input"] == 0.0

    def test_usage_cost_par_token_et_blended(self):
        cost, method = kuro_llm._usage_cost(
            "qwen4-35b-a3b", "modal", 1000, 800, 200, 100
        )
        assert method == "per_token"
        assert cost == round((700 * 0.06 + 100 * 0.003 + 200 * 0.36) / 1e6, 6)
        assert cost == 0.000114
        # Payant sans compteurs detailles : repli blendé legacy (deepseek=1.0/MTok)
        cost2, method2 = kuro_llm._usage_cost("", "deepseek", 1_000_000, None, None)
        assert (cost2, method2) == (1.0, "blended")
        # Prix inconnu : None, jamais 0
        cost3, method3 = kuro_llm._usage_cost("openai/gpt-4o", "openrouter", 100)
        assert cost3 is None and method3 == "unknown"
        free_cost, free_method = kuro_llm._usage_cost("x:free", "openrouter", 100)
        assert (free_cost, free_method) == (0.0, "free")

    def test_version_pricing_v2(self):
        kuro_llm._PRICING_CACHE.clear()
        version = kuro_llm.pricing_version()
        assert "v2" in version and "2026-12-24" in version
        kuro_llm._PRICING_CACHE.clear()


class TestUsageParsing:
    def test_openai_usage_detaille(self):
        parsed = kuro_llm._openai_usage({
            "usage": {
                "prompt_tokens": 30,
                "completion_tokens": 70,
                "total_tokens": 100,
                "prompt_tokens_details": {"cached_tokens": 12},
            }
        })
        assert parsed == {
            "total_tokens": 100,
            "prompt_tokens": 30,
            "completion_tokens": 70,
            "cached_tokens": 12,
        }

    def test_openai_usage_fallbacks_et_absent(self):
        assert kuro_llm._openai_usage({"usage": {"total_tokens": 50}}) == {
            "total_tokens": 50,
            "prompt_tokens": None,
            "completion_tokens": None,
            "cached_tokens": 0,
        }
        parsed = kuro_llm._openai_usage({
            "usage": {"prompt_tokens": 10, "completion_tokens": 5,
                      "prompt_cache_hit_tokens": 4}
        })
        assert parsed["cached_tokens"] == 4 and parsed["total_tokens"] == 15
        assert kuro_llm._openai_usage({"choices": []}) is None
        assert kuro_llm._openai_usage({}) is None

    def test_ollama_usage_detaille(self):
        assert kuro_llm._ollama_usage({
            "prompt_eval_count": 20, "eval_count": 80,
        }) == {
            "total_tokens": 100,
            "prompt_tokens": 20,
            "completion_tokens": 80,
            "cached_tokens": 0,
        }
        assert kuro_llm._ollama_usage({}) is None


class TestRecordUsage:
    def test_nouveau_schema_per_token(self, tmp_path):
        kuro_llm._record_usage(
            "modal", 1.2, "prompt", "reponse", 1000, [], "qwen4-35b-a3b",
            usage={
                "total_tokens": 1000,
                "prompt_tokens": 800,
                "completion_tokens": 200,
                "cached_tokens": 100,
            },
        )
        row = json.loads(
            (tmp_path / "llm_usage.jsonl").read_text(encoding="utf-8").splitlines()[-1]
        )
        assert row["engine"] == "modal"
        assert row["provider"] == "modal"
        assert row["model"] == "qwen4-35b-a3b"
        assert row["tokens"] == 1000 and row["tokens_reels"] is True
        assert (row["tokens_in"], row["tokens_out"], row["tokens_cached"]) == (
            800, 200, 100,
        )
        assert row["cost_method"] == "per_token"
        assert row["est_cost_usd"] == round(
            (700 * 0.06 + 100 * 0.003 + 200 * 0.36) / 1e6, 6
        )
        assert row["ok"] is True
        assert "v2" in row["price_version"]
        # Champs historiques conservés
        for key in ("day", "at", "latency_s", "prompt_chars", "resp_chars", "legs"):
            assert key in row

    def test_signature_legacy_et_cout_inconnu(self, tmp_path):
        kuro_llm._record_usage(
            "deepseek", 1.0, "prompt", "reponse", None,
            [["openrouter", "error"], ["deepseek", "ok"]], "",
        )
        row = json.loads(
            (tmp_path / "llm_usage.jsonl").read_text(encoding="utf-8").splitlines()[-1]
        )
        assert row["tokens"] == round((len("prompt") + len("reponse")) / 4)
        assert row["tokens_reels"] is False
        assert row["cost_method"] == "blended"
        assert row["est_cost_usd"] == round(row["tokens"] * 1.0 / 1e6, 6)

        kuro_llm._record_usage(
            "openrouter", 1.0, "p", "r", 100, [], "openai/gpt-4o",
        )
        rows = (tmp_path / "llm_usage.jsonl").read_text(encoding="utf-8").splitlines()
        unknown = json.loads(rows[-1])
        assert unknown["est_cost_usd"] is None
        assert unknown["cost_method"] == "unknown"

    def test_echec_ok_false(self, tmp_path):
        kuro_llm._record_usage(None, 0.5, "p", None, None, [["groq", "error"]], "")
        row = json.loads(
            (tmp_path / "llm_usage.jsonl").read_text(encoding="utf-8").splitlines()[-1]
        )
        assert row["engine"] == "deterministe"
        assert row["ok"] is False
        assert row["legs"] == [["groq", "error"]]


class TestStatsEtCompare:
    def _rows(self):
        today = date.today().isoformat()
        return [
            {
                "day": today, "engine": "modal", "provider": "modal",
                "model": "qwen4-35b-a3b", "tokens": 1000, "tokens_in": 800,
                "tokens_out": 200, "tokens_cached": 100,
                "est_cost_usd": 0.000114, "latency_s": 1.0, "ok": True,
                "legs": [["modal", "ok"]],
            },
            {
                "day": today, "engine": "openrouter", "model": "meta/llama:free",
                "tokens": 300, "tokens_in": 200, "tokens_out": 100,
                "tokens_cached": 0, "est_cost_usd": 0.0, "latency_s": 2.0,
                "ok": True, "fallback": True,
                "legs": [["groq", "error"], ["openrouter", "ok"]],
            },
            {"day": today, "engine": "cache", "latency_s": 0.0, "tokens": 0},
            {
                "day": today, "engine": "openrouter", "model": "x",
                "ok": False, "est_cost_usd": None, "latency_s": 5.0,
            },
        ]

    def test_stats_command_json(self, tmp_path, capsys):
        _write_usage(tmp_path, self._rows())
        assert kuro_llm.stats_command(as_json=True) == 0
        payload = json.loads(capsys.readouterr().out)
        assert payload["entries"] == 4
        assert payload["real_calls"] == 2
        assert payload["failed_calls"] == 1
        assert payload["cache_hits"] == 1
        assert payload["fallback_calls"] == 1
        assert payload["success_rate"] == 0.667
        assert payload["tokens"] == {
            "input": 1000,
            "cached_input": 100,
            "output": 300,
            "total": 1300,
        }
        assert set(payload["by_provider"]) == {"modal", "openrouter"}
        assert payload["by_model"]["qwen4-35b-a3b"]["tokens_cached"] == 100
        assert payload["by_leg"]["groq"] == {"error": 1}
        assert payload["by_leg"]["openrouter"] == {"ok": 1}
        assert "v2" in payload["pricing"]

    def test_stats_command_texte(self, tmp_path, capsys):
        _write_usage(tmp_path, self._rows())
        assert kuro_llm.stats_command() == 0
        out = capsys.readouterr().out
        assert "Journal :" in out and "Par modele :" in out
        assert "qwen4-35b-a3b" in out

    def test_entry_tokens_legacy(self):
        total, inp, out, cached = kuro_llm._entry_tokens({
            "tokens": 100, "prompt_chars": 300, "resp_chars": 100,
            "tokens_cached": 999,
        })
        assert (total, inp, out, cached) == (100, 75, 25, 75)

    def test_compare_command_what_if(self, tmp_path, capsys):
        _write_usage(tmp_path, [
            {
                "day": "2026-12-01", "engine": "openrouter",
                "model": "x:free", "tokens": 1_000_000, "tokens_in": 600_000,
                "tokens_out": 400_000, "tokens_cached": 0,
                "est_cost_usd": 0.0, "latency_s": 1.0, "ok": True, "legs": [],
            },
            {
                "day": "2026-12-10", "engine": "openrouter",
                "model": "x:free", "tokens": 1_000_000, "tokens_in": 400_000,
                "tokens_out": 600_000, "tokens_cached": 0,
                "est_cost_usd": None, "latency_s": 1.0, "ok": True, "legs": [],
            },
        ])
        assert kuro_llm.compare_command(
            "modal/qwen4-35b-a3b,modal/deepseek-v4-1-flash-1017,modal/nope,deepseek",
            since="2026-12-01", until="2026-12-10", as_json=True,
        ) == 0
        comp = json.loads(capsys.readouterr().out)
        assert comp["period_days"] == 10
        assert comp["observed"] == {
            "calls": 2,
            "tokens_in": 1_000_000,
            "tokens_cached": 0,
            "tokens_out": 1_000_000,
            "cost_usd": 0.0,
            "unknown_cost_calls": 1,
        }
        qwen, deepseek, nope, legacy = comp["candidates"]
        assert qwen["priced"] is True and qwen["pricing_mode"] == "per_token"
        assert qwen["cost_usd"] == pytest.approx(0.42)
        assert qwen["monthly_usd"] == pytest.approx(1.26)
        assert deepseek["cost_usd"] == pytest.approx(1.25)
        assert deepseek["monthly_usd"] == pytest.approx(3.75)
        assert nope["priced"] is False and nope["cost_usd"] is None
        assert legacy["priced"] is True and legacy["pricing_mode"] == "blended"
        assert legacy["cost_usd"] == pytest.approx(2.0)
        assert legacy["monthly_usd"] == pytest.approx(6.0)

    def test_compare_command_texte(self, tmp_path, capsys):
        _write_usage(tmp_path, self._rows())
        assert kuro_llm.compare_command("modal/qwen4-35b-a3b,modal/nope") == 0
        out = capsys.readouterr().out
        assert "What-if" in out and "prix inconnu" in out
