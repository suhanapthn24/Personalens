import os
import shutil
import tempfile
import unittest

from app.ingestion.chunking import chunk_text, clean_text
from app.ingestion.processors import extract_document, DocumentProcessingError, UnsupportedFileError
from app.ingestion.concept_extraction import extract_concepts_from_chunk, normalize_concept_name
from app.llm.mock_provider import MockLLMProvider
from app.retrieval.embeddings import EmbeddingService
from app.retrieval.vector_store import NumpyVectorStore


class TestChunking(unittest.TestCase):
    def test_clean_text_collapses_whitespace(self):
        self.assertEqual(clean_text("a   b\n\n\n\nc"), "a b\n\nc")

    def test_chunk_text_empty_returns_no_chunks(self):
        self.assertEqual(chunk_text("", doc_id="d", user_id="u", source_type="txt"), [])

    def test_chunk_text_preserves_provenance(self):
        chunks = chunk_text("Sentence one. Sentence two.", doc_id="doc1", user_id="user1",
                             source_type="txt", page_or_slide=3)
        self.assertTrue(all(c.doc_id == "doc1" for c in chunks))
        self.assertTrue(all(c.user_id == "user1" for c in chunks))
        self.assertTrue(all(c.page_or_slide == 3 for c in chunks))
        self.assertTrue(all(c.chunk_id for c in chunks))

    def test_chunk_text_respects_max_chars_roughly(self):
        long_text = ". ".join([f"Sentence number {i} about probability" for i in range(200)])
        chunks = chunk_text(long_text, doc_id="d", user_id="u", source_type="txt", max_chars=300)
        self.assertGreater(len(chunks), 1)
        # allow slack for overlap, but chunks shouldn't balloon far past the limit
        for c in chunks:
            self.assertLess(len(c.text), 500)


class TestDocumentProcessors(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_txt_extraction(self):
        path = os.path.join(self.tmpdir, "notes.txt")
        with open(path, "w") as f:
            f.write("Conditional Probability and Bayes Theorem.")
        pages = extract_document(path)
        self.assertEqual(len(pages), 1)
        self.assertIn("Bayes Theorem", pages[0].text)

    def test_empty_file_rejected(self):
        path = os.path.join(self.tmpdir, "empty.txt")
        open(path, "w").close()
        with self.assertRaises(DocumentProcessingError):
            extract_document(path)

    def test_unsupported_extension_rejected(self):
        path = os.path.join(self.tmpdir, "notes.xyz")
        with open(path, "w") as f:
            f.write("data")
        with self.assertRaises(UnsupportedFileError):
            extract_document(path)

    def test_missing_file_rejected(self):
        with self.assertRaises(DocumentProcessingError):
            extract_document(os.path.join(self.tmpdir, "does_not_exist.pdf"))

    def test_docx_extraction_real_file(self):
        import docx
        path = os.path.join(self.tmpdir, "notes.docx")
        d = docx.Document()
        d.add_paragraph("Naive Bayes assumes feature independence.")
        d.save(path)
        pages = extract_document(path)
        self.assertEqual(len(pages), 1)
        self.assertIn("Naive Bayes", pages[0].text)

    def test_pptx_extraction_real_file(self):
        from pptx import Presentation
        path = os.path.join(self.tmpdir, "slides.pptx")
        prs = Presentation()
        slide = prs.slides.add_slide(prs.slide_layouts[1])
        slide.shapes.title.text = "Decision Trees"
        slide.placeholders[1].text = "A decision tree splits data recursively."
        prs.save(path)
        pages = extract_document(path)
        self.assertEqual(len(pages), 1)
        self.assertIn("Decision Trees", pages[0].text)


class TestConceptExtraction(unittest.TestCase):
    def test_normalize_concept_name(self):
        self.assertEqual(normalize_concept_name("Bayes  Theorem!"), "bayes theorem")
        self.assertEqual(normalize_concept_name("bayes theorem"), "bayes theorem")

    def test_extraction_filters_stopwords_and_dedups(self):
        chunks = chunk_text(
            "Bayes Theorem is important. Bayes Theorem builds on Conditional Probability.",
            doc_id="d", user_id="u", source_type="txt",
        )
        llm = MockLLMProvider()
        all_names = []
        for c in chunks:
            concepts, _ = extract_concepts_from_chunk(c, llm)
            all_names.extend(x.normalized_name for x in concepts)
        # 'Bayes Theorem' must be deduplicated even though mentioned twice
        self.assertEqual(all_names.count("bayes theorem"), 1)
        # no bare stopword concepts
        self.assertNotIn("the", all_names)

    def test_extraction_preserves_chunk_provenance(self):
        chunks = chunk_text("Conditional Probability is a core topic.", doc_id="doc42", user_id="u",
                             source_type="txt")
        llm = MockLLMProvider()
        concepts, _ = extract_concepts_from_chunk(chunks[0], llm)
        self.assertTrue(all(c.source_doc_id == "doc42" for c in concepts))
        self.assertTrue(all(c.source_chunk_id == chunks[0].chunk_id for c in concepts))


class TestVectorStore(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        self.embed = EmbeddingService(allow_fallback=True)

    def tearDown(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_search_returns_most_similar_chunk_with_provenance(self):
        store = NumpyVectorStore(data_dir=self.tmpdir)
        docs = {
            "c1": "Bayes Theorem describes conditional probability updates.",
            "c2": "Decision trees split data using information gain.",
            "c3": "Neural networks use backpropagation to learn weights.",
        }
        for chunk_id, text in docs.items():
            store.add(chunk_id, self.embed.encode(text), {"doc_id": "docA", "text": text, "source_type": "txt", "page_or_slide": 1})

        results = store.search(self.embed.encode("Explain Bayes Theorem and conditional probability"), top_k=1)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].chunk_id, "c1")
        self.assertEqual(results[0].doc_id, "docA")  # provenance preserved

    def test_empty_store_returns_no_results(self):
        store = NumpyVectorStore(data_dir=self.tmpdir)
        results = store.search(self.embed.encode("anything"), top_k=3)
        self.assertEqual(results, [])

    def test_persist_and_reload_roundtrip(self):
        store = NumpyVectorStore(data_dir=self.tmpdir)
        store.add("c1", self.embed.encode("Bayes Theorem"), {"doc_id": "d1", "text": "Bayes Theorem", "source_type": "txt"})
        store.persist()

        reloaded = NumpyVectorStore(data_dir=self.tmpdir)
        reloaded.load()
        self.assertEqual(len(reloaded), 1)
        results = reloaded.search(self.embed.encode("Bayes Theorem"), top_k=1)
        self.assertEqual(results[0].chunk_id, "c1")


if __name__ == "__main__":
    unittest.main()
