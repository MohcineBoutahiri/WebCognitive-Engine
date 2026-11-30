"""Régressions génériques des défauts observés, sans réponses métier embarquées."""
from types import SimpleNamespace
import json
import numpy as np
import pytest
from src.services.rag_service import RAGService
from src.services.search_service import SearchService
from src.services.passage_selector import words


@pytest.mark.parametrize("text", [
    "Évitez les usages personnels (téléphone, clé USB, etc.) sur le réseau professionnel.",
    "Les sauvegardes peuvent échouer. Vérifiez leur restauration dans le système original.",
    "Une copie complète contient toutes les données. Une copie incrémentale contient les modifications.",
])
def test_complete_claims_remain_exact_with_offsets(passage, fake_llm, text):
    rag = RAGService(SimpleNamespace(semantic_search=lambda *args: []),fake_llm)
    catalog = rag.build_excerpts({"sources":[{"citation_id":"S1","text":text}]})
    assert catalog
    for item in catalog:
        assert text[item["start"]:item["end"]] == item["text"]
    if "etc." in text:
        assert [e["text"] for e in catalog] == [text]
    else:
        assert len(catalog) == 3
        assert catalog[0]["text"] == text


def test_lowercase_list_is_not_lost_and_truncated_tail_is_refused(fake_llm):
    text = "Les possibilités sont les suivantes :\n\naprès réception d'une pièce jointe non vérifiée ;\n\nlors de la visite d'un site compromis ;\n\nsuite à une intrusion dans le réseau interne.\n\nune fin de chunk sans ponctuation"
    rag = RAGService(None,fake_llm)
    excerpts = rag.build_excerpts({"sources":[{"citation_id":"S1","text":text}]})
    assert len(excerpts) >= 3
    assert any("après réception" in e["text"] and "lors de la visite" in e["text"] and "suite à une intrusion" in e["text"] for e in excerpts)
    assert "Les possibilités" in excerpts[0]["text"]
    assert all(text[e["start"]:e["end"]] == e["text"] for e in excerpts)
    assert all("fin de chunk" not in e["text"] for e in excerpts)


def test_numbered_name_and_inflection_are_comparison_keys_only():
    assert words("EXERCICE42") == words("Exercice 42")
    assert words("infection") == words("infecté")


def test_lexical_candidate_uses_existing_vector_distance_without_encoding_corpus():
    metadata = {"document_id":"d", "source":"source.txt", "source_path":"txt/source.txt", "format":"txt",
                "pages_json":"[]", "sections_json":"[]", "metadata_json":"{}", "start_char":0,"end_char":60}
    records = {"ids":["dense","rare"],"documents":["Les données sont utiles dans une organisation.","Le protocole QUARTZ autorise la restauration du terminal."],
               "metadatas":[metadata,metadata],"embeddings":np.array([[1.,0.],[.8,.6]])}
    calls=[]
    class Embedder:
        model_name="model";dimension=2
        def encode_texts(self,texts):
            calls.extend(texts)
            return np.array([[1.,0.]])
        def validate_embeddings(self,values): return True
    store=SimpleNamespace(dimension=2,collection_name="test",count=lambda:2,
        collection_metadata=lambda:{"wce_expected":2,"wce_state":"complete","wce_model":"model","wce_dimension":2},
        search=lambda vector,k:[{"chunk_id":"dense","text":records["documents"][0],"metadata":metadata,"distance":0.}],
        read_records=lambda:records)
    service=SearchService(store,Embedder())
    candidates=service.rag_candidates("Comment restaurer QUARTZ ?")
    found=next(p for p in candidates if p["chunk_id"]=="rare")
    assert found["distance"] == pytest.approx(.2)
    assert calls == ["Comment restaurer QUARTZ ?"]
    assert found["text"] == records["documents"][1]


def test_invalid_annotated_citation_is_not_repaired(passage,fake_llm):
    fake_llm.output={"selections":["E1 (S1)"],"insufficient":False}
    rag=RAGService(SimpleNamespace(semantic_search=lambda *args:[passage]),fake_llm)
    reply=rag.answer_question("Comment protéger les sauvegardes ?")
    assert reply["status"] == "generation_rejected" and not reply["sources"]


@pytest.mark.parametrize("question",["Quelle est la date de naissance de ma sœur ?","Combien notre association a-t-elle versé hier ?"])
def test_unknown_personal_facts_abstain_without_model(passage,fake_llm,question):
    rag=RAGService(SimpleNamespace(semantic_search=lambda *args:[passage]),fake_llm)
    reply=rag.answer_question(question)
    assert reply["status"] == "insufficient_evidence" and not reply["sources"]
    assert fake_llm.calls == 0


def test_personal_advice_is_not_classified_as_private_fact():
    assert not RAGService.requests_private_fact("Comment protéger mon ordinateur ?")
    assert not RAGService.requests_private_fact("Pourquoi sauvegarder mes fichiers ?")


def test_focus_preserves_topic_identifier_without_borrowing_another_group(fake_llm):
    rag=RAGService(None,fake_llm)
    context={"sources":[{"citation_id":"S1","document":"alpha.txt","text":"Le groupe ALPHA42 emploie un outil spécialisé."},
                        {"citation_id":"S2","document":"beta.txt","text":"Le groupe BETA19 emploie un autre outil spécialisé."}],
             "excerpts":[{"excerpt_id":f"E{i}","citation_id":"S1" if i==1 else "S2","text":"Le groupe ALPHA42 emploie un outil spécialisé." if i==1 else "Le groupe BETA19 emploie un autre outil spécialisé.","start":0,"end":40} for i in range(1,11)]}
    focused=rag.focus_excerpts("Quel outil le groupe ALPHA42 emploie-t-il ?",context)
    assert focused and all(e["citation_id"]=="S1" for e in focused)


def test_multi_paragraph_quote_is_checked_as_exact_unit():
    from scripts.validate_step5_answers import check_answer
    text="Les options sont les suivantes :\n\naprès validation de la demande par le responsable ;"
    result={"status":"answered","answer":text+" [S1]","sources":[{"citation_id":"S1","text":text}]}
    assert check_answer(result)==1
    result["answer"]="Une affirmation inventée.\n\n"+text+" [S1]"
    with pytest.raises(AssertionError): check_answer(result)


def test_list_after_sentence_keeps_introduction_and_first_item(fake_llm):
    text="Un préambule donne ici quelques indications générales. Les options sont les suivantes :\n\naprès validation de la demande par le responsable ;"
    catalog=RAGService(None,fake_llm).build_excerpts({"sources":[{"citation_id":"S1","text":text}]})
    assert any("Les options sont les suivantes" in e["text"] and "après validation" in e["text"] for e in catalog)


def test_ollama_grammar_restricts_choices_to_catalog():
    import httpx
    from src.llm.ollama_client import OllamaClient
    def handler(request):
        if request.url.path=="/api/tags":
            return httpx.Response(200,json={"models":[{"name":"llama3.2:latest"}]})
        body=json.loads(request.content)
        assert body["format"]["properties"]["selections"]["items"]["enum"] == ["E1","E3"]
        return httpx.Response(200,json={"done":True,"message":{"content":'{"selections":["E3"],"insufficient":false}'}})
    client=OllamaClient(transport=httpx.MockTransport(handler))
    assert "E3" in client.generate([{"role":"user","content":"EXTRAITS :\nE1 (S1): Premier extrait.\n\nE3 (S2): Autre extrait."}])


@pytest.mark.parametrize("text,expected",[
    ("Isolez vos copies externes des services connectés.",True),
    ("Ces dispositions entreront en vigueur au cours de l'année prochaine.",False)])
def test_advice_can_inherit_topic_but_plain_unrelated_claim_cannot(passage,fake_llm,text,expected):
    item=dict(passage,source="guide_rancongiciels.txt",text=text)
    rag=RAGService(SimpleNamespace(semantic_search=lambda *a:[item]),fake_llm)
    answer=rag.answer_question("Comment se protéger des rançongiciels ?")
    assert (answer["status"]=="answered") == expected
    if expected:
        assert answer["answer"]==text+" [S1]"
    else:
        assert not answer["sources"]


def test_infinitive_subject_is_not_an_instruction_but_list_action_is():
    from src.services.passage_selector import PassageSelector
    assert not PassageSelector.is_actionable("Observer un incident ne suffit pas à comprendre son origine.")
    assert PassageSelector.is_actionable("1. Vérifiez les journaux et les accès inhabituels.")
    assert PassageSelector.is_actionable("Mesures possibles :\n• observer les journaux et documenter les accès ;")
