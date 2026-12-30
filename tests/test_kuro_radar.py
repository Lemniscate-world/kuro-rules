"""Tests kuro_radar — veille MCP/skills + rapport persistant (R116)."""

import kuro_radar as radar


def test_tokens_mcp_skills_dans_lexique():
    assert "mcp" in radar.STRONG
    assert "skills" in radar.STRONG
    assert "mcp" in radar.SECTION_LEXICON["1"]
    assert "mcp" in radar.SECTION_LEXICON["9"]
    tokens = radar._tok("New MCP server for LLM agent skills")
    assert {"mcp", "server", "llm", "agent", "skills"} <= tokens


def test_github_searches_contiennent_mcp_et_skills():
    queries = " ".join(q for _, q, _, _ in radar.GITHUB_SEARCHES).lower()
    assert "mcp" in queries
    assert "agent skills" in queries


def test_write_report_persistant(tmp_path):
    target = radar.write_report("**Hacker News**\n- [x](https://x.test)", str(tmp_path), "2026-12-30",
                                root=tmp_path)
    assert target == tmp_path / "radar-2026-12-30.md"
    content = target.read_text(encoding="utf-8")
    assert "# Kuro Radar — 2026-12-30" in content
    assert (tmp_path / "radar-latest.md").read_text(encoding="utf-8") == content


def test_write_report_rejette_traversee(tmp_path):
    target = radar.write_report("x", "../../outside", "2026-12-30", root=tmp_path)
    assert target == tmp_path / "RESEARCH_MEMORY" / "radar-2026-12-30.md"
    assert not (tmp_path.parent / "outside").exists()
