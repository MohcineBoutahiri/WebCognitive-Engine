"""Régressions : attribution exacte, portée des phrases et refus de fabrication."""
from copy import deepcopy
from types import SimpleNamespace
import re
import pytest
from src.services.rag_service import RAGService
from src.llm.ollama_client import OllamaError


def service_for(passages, llm):
    return RAGService(SimpleNamespace(semantic_search=lambda q, k: passages), llm)


def test_only_cited_sources_and_claim_local_markers(passage, fake_llm):
    second = dict(passage, chunk_id="b", document_id="b", source="b.pdf", page=9,
                  text="Les sauvegardes isolées doivent être testées régulièrement.")
    rag = service_for([passage, second], fake_llm)
    _, context = rag.retrieve_context("Sauvegardes isolées ?")
    citation = next(s["citation_id"] for s in context["sources"] if s["chunk_id"] == "b")
    fake_llm.output["selections"] = [next(e["excerpt_id"] for e in context["excerpts"] if e["citation_id"] == citation)]
    result = rag.answer_question("Sauvegardes isolées ?")
    assert result["status"] == "answered"
    assert result["answer"] == second["text"] + f" [{citation}]"
    assert [s["citation_id"] for s in result["sources"]] == [citation]
    assert result["sources"][0]["chunk_id"] == "b"
    assert result["sources"][0]["page"] == 9
    assert result["sources"][0]["pages"] == second["pages"]


def test_payment_regression_cannot_publish_invented_conclusion(passage, fake_llm):
    text = ("Payer la rançon ne garantit pas la récupération des données, expose l'organisation "
            "à de futures attaques, et finance directement les cybercriminels.")
    passage = dict(passage, text=text)
    # Même si un modèle ajoute du texte hors contrat, il n'est jamais publié.
    fake_llm.output.update(answer="Le paiement favorise le blanchiment et coûte moins cher.",
                           citations=["S99"])
    result = service_for([passage], fake_llm).answer_question("Pourquoi payer une rançon ?")
    assert result["answer"] == text + " [S1]"
    assert "blanchiment" not in result["answer"]


def test_conditions_dates_and_countries_are_not_shortened(passage, fake_llm):
    text = ("En octobre 2020, le Département du Trésor américain a rappelé que ces paiements "
            "seraient sanctionnés, en particulier si leurs destinataires étaient soumis aux sanctions américaines.")
    rag = service_for([dict(passage, text=text)], fake_llm)
    catalog = rag.build_excerpts({"sources": [{"citation_id": "S1", "text": text}]})
    assert len(catalog) == 1
    assert catalog[0]["text"] == text
    assert "si leurs destinataires" in catalog[0]["text"]


def test_truncated_fragments_and_questions_are_excluded(passage, fake_llm):
    rag = service_for([passage], fake_llm)
    text = "des sauvegardes isolées et régulières. Pourquoi isoler les sauvegardes ? Une sauvegarde sans fin"
    assert rag.build_excerpts({"sources": [{"citation_id": "S1", "text": text}]}) == []


def test_list_intro_and_full_item_preserve_scope(passage, fake_llm):
    rag = service_for([passage], fake_llm)
    text = "Pour réduire les attaques, et notamment Egregor :\n• sauvegarder les données hors réseau en lieu sûr ;\n• suite tronquée"
    catalog = rag.build_excerpts({"sources": [{"citation_id": "S1", "text": text}]})
    assert len(catalog) == 1
    assert catalog[0]["text"] == text[:text.index(";") + 1]


def test_altered_evidence_and_source_limit_rejected(passage, fake_llm):
    rag = service_for([passage], fake_llm)
    _, context = rag.retrieve_context("Sauvegardes isolées ?", 1)
    assert rag.validate_citations(fake_llm.output, context)
    altered = deepcopy(context)
    altered["excerpts"][0]["text"] = "Une affirmation ajoutée sans preuve."
    assert not rag.validate_citations(fake_llm.output, altered)
    altered = deepcopy(context)
    altered["source_limit"] = 0
    assert not rag.validate_citations(fake_llm.output, altered)


@pytest.mark.parametrize("output", [{"answer": "Texte sans preuve", "citations": ["S1"], "insufficient": False},
                                    {"selections": [12], "insufficient": False}])
def test_legacy_free_prose_or_malformed_selections_are_refused(passage, fake_llm, output):
    fake_llm.output = output
    with pytest.raises(OllamaError):
        service_for([passage], fake_llm).answer_question("Sauvegardes isolées ?")


def test_every_paragraph_has_one_real_citation(passage, fake_llm):
    passage = dict(passage, text=passage["text"] + " Les sauvegardes isolées doivent être testées régulièrement.")
    fake_llm.output["selections"] = ["E1", "E2"]
    result = service_for([passage], fake_llm).answer_question("Sauvegardes isolées ?")
    paragraphs = result["answer"].split("\n\n")
    assert len(paragraphs) == 2
    for paragraph in paragraphs:
        assert re.search(r" \[S1\]$", paragraph)
        assert paragraph[:-5] in passage["text"]
    assert len(result["sources"]) == 1


def test_duplicate_model_choices_are_rendered_only_once(passage, fake_llm):
    fake_llm.output["selections"] = ["E1", "E1", "E1"]
    result = service_for([passage], fake_llm).answer_question("Sauvegardes isolées ?")
    assert result["status"] == "answered"
    assert result["answer"] == passage["text"] + " [S1]"
    assert result["trace"]["generated"]["raw_selections"] == ["E1"] * 3


def test_parenthesized_abbreviation_does_not_create_a_truncated_claim(passage, fake_llm):
    rag = service_for([passage], fake_llm)
    text = "Utiliser des outils contre les programmes malveillants (ex. antivirus) sur les machines."
    catalog = rag.build_excerpts({"sources": [{"citation_id": "S1", "text": text}]})
    assert len(catalog) == 1
    assert catalog[0]["text"] == text  # phrase complète, aucune demi-phrase


def test_exact_but_unrelated_sentence_is_not_published(passage, fake_llm):
    text = passage["text"] + " Ces dispositions entreront en vigueur au cours de l'année prochaine."
    fake_llm.output["selections"] = ["E1", "E2"]
    result = service_for([dict(passage, text=text)], fake_llm).answer_question("Sauvegardes isolées ?")
    assert result["answer"] == passage["text"] + " [S1]"
    assert result["trace"]["generated"]["excluded_selections"] == ["E2"]
