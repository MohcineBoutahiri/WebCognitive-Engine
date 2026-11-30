import pytest
from src.services.retrieval_evaluator import RetrievalEvaluator
from src.services.passage_selector import PassageSelector
from src.services.context_builder import ContextBuilder


def test_metrics_and_grades():
    evaluator = RetrievalEvaluator()
    assert evaluator.calculate_precision_at_k(["x", "a"], ["a", "b"], 2) == .5
    assert evaluator.calculate_recall_at_k(["x", "a"], ["a", "b"], 2) == .5
    assert evaluator.calculate_mrr(["x", "a"], ["a"]) == .5
    result = evaluator.evaluate_query({"id": "q", "question": "q", "judgments": {"a": 2, "b": 1, "c": 0}},
                                     [{"chunk_id": identifier} for identifier in ["a", "b", "c", "u"]], 4)
    assert [result[k] for k in ["direct", "partial", "irrelevant", "unjudged"]] == [1, 1, 1, 1]
    assert result["judgment_coverage"] == .75
    with pytest.raises(ValueError): evaluator.calculate_precision_at_k([], [], 0)
    with pytest.raises(ValueError): evaluator.calculate_recall_at_k([], [])


def test_selection_noise_and_duplicates(passage):
    noise = dict(passage, chunk_id="noise", text="SOMMAIRE Notre support Autres fiches Envoyer par mail")
    duplicate = dict(passage, chunk_id="duplicate")
    selected = PassageSelector().select("Comment protéger les sauvegardes ?", [noise, passage, duplicate], 5)
    assert len(selected) == 1
    assert selected[0]["source_path"] == passage["source_path"]
    assert PassageSelector().select("Cuisine japonaise", [passage]) == []


def test_context_metadata_and_limit(passage):
    builder = ContextBuilder(max_characters=1200)
    context = builder.build_context([passage, passage])
    assert len(context["sources"]) == 1
    assert context["sources"][0]["chunk_id"] == "chunk_a"
    assert context["sources"][0]["page"] == 2
    assert context["sources"][0]["citation_id"] == "S1"
    assert passage["text"] in context["text"]
    assert builder.validate_context(context)
    assert ContextBuilder(100).build_context([passage])["sources"] == []
    with pytest.raises(ValueError): ContextBuilder(99)


def test_dataframe_report(tmp_path):
    evaluator = RetrievalEvaluator()
    frame = evaluator.evaluate_dataset([{"id": "q", "question": "q", "judgments": {"a": 2}}], lambda q, k: [{"chunk_id": "a"}])
    evaluator.generate_report(frame, tmp_path / "report.csv")
    assert (tmp_path / "report.csv").exists()
    assert frame.iloc[0].recall_known_at_k == 1


def test_infographic_fragment_is_not_substantive_context(passage):
    fragment = dict(passage, text="Les rançongiciels en infographie\nApprenez grâce à notre infographie.\nPublié le 18/08/2025\nTélécharger Lire\n7. Protégez vos sauvegardes")
    assert PassageSelector().is_noise(fragment)


def test_keywords_only_in_link_title_are_not_evidence(passage):
    mixed = dict(passage, text="Le dépôt de plainte permet aux enquêteurs de conserver les preuves de l'incident.\nÀ lire aussi\nComment protéger ses données grâce aux sauvegardes ?\nVoir l’actualité")
    assert PassageSelector().select("Comment protéger les sauvegardes ?", [mixed]) == []
