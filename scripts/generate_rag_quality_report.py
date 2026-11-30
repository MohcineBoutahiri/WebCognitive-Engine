"""Révision documentaire de qualité RAG ; conserve le PDF initial de l'étape 8."""
import generate_final_report as report


class RevisionContents(report.CompactContents):
    """Garde les vingt-deux titres et la note de lecture sur une seule page."""
    def __setattr__(self,name,value):
        if name=="levelStyles":
            for style in value:
                style.fontSize=9
                style.leading=11.5
                style.spaceBefore=1
        object.__setattr__(self,name,value)


if __name__ == "__main__":
    report.CompactContents = RevisionContents
    report.ASSETS = report.ROOT / "docs/rag_quality_assets"
    report.SOURCE = report.ROOT / "docs/rapport_final_webcognitive_qualite_rag.md"
    report.PDF = report.ROOT / "docs/rapport_final_webcognitive_qualite_rag.pdf"
    report.REVIEW_REPORT = report.ROOT / "reports/rag_quality_20261115/review.json"
    report.TEST_REPORT = report.ROOT / "reports/rag_quality_20261115/final_pytest.xml"
    report.REPORT_DATE = "16 novembre 2026"
    report.main()
