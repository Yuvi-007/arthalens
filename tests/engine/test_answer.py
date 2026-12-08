import uuid
from datetime import date
from decimal import Decimal

import pytest
from retailedge_api.engine.answer import NOT_DISCLOSED, AnswerEngine, numbers_in
from retailedge_api.engine.guardrail import REFUSAL
from retailedge_api.engine.retrieval import SearchResult
from retailedge_api.engine.sandbox import Fact, FactRef, MathResult, NotDisclosed

SHA = "1a25f460842bbd8e" + "0" * 48
HITS = [
    {
        "doc_id": SHA,
        "page": 2,
        "bbox": ["1.00", "2.00", "3.00", "4.00"],
        "isin": "INE040A01034",
        "text": "% of Gross NPAs to Gross Advances 1.11% as on September 30, 2026",
        "heading": "Notes",
    },
    {
        "doc_id": SHA,
        "page": 21,
        "bbox": ["5.00", "6.00", "7.00", "8.00"],
        "isin": "INE040A01034",
        "text": "Total Capital Adequacy Ratio was at 18.9% (20.0% a year ago).",
        "heading": None,
    },
]
REF = FactRef("INE040A01034", "net_profit", "standalone", "FY2027-Q2")
FACT = Fact(REF, Decimal("19509.96"), "INR_CRORE", SHA, 2, ("270.76", "360.96", "300.54", "365.84"))


class FakeRetriever:
    def __init__(self):
        self.calls = []

    def search(self, query, tenant_id, limit=5, rerank=False, expand=True):
        self.calls.append((query, tenant_id))
        return SearchResult(HITS, False, query)


class FakeLLM:
    def __init__(self, sentences=None, math=None, fail=False):
        self.sentences, self.math, self.fail, self.prompts = sentences or [], math or [], fail, []

    async def generate_json(self, system, prompt, schema):
        self.prompts.append(prompt)
        if self.fail:
            raise RuntimeError("model unavailable")
        if "math" in schema["properties"]:
            return {"math": self.math}
        return {"sentences": self.sentences}


class FakeSandbox:
    def __init__(self, error=None):
        self.error, self.requests = error, []

    async def run(self, request, as_of):
        self.requests.append((request, as_of))
        if self.error:
            raise self.error
        return MathResult(
            "yoy", Decimal("4.6599"), "percent", "(19509.96 / 18641.28 - 1) x 100", [FACT]
        )


async def catalog(isins, as_of):
    return [REF]


def engine(llm, sandbox=None, audit=None):
    return AnswerEngine(
        FakeRetriever(),
        sandbox or FakeSandbox(),
        llm,
        catalog,
        audit if audit is not None else [].append,
    )


async def run(eng, question="What is HDFC Bank's gross NPA ratio?", tenant=None):
    events = [e async for e in eng.answer(question, tenant, date(2026, 11, 30), uuid.uuid4())]
    return events, [e for e in events if e["type"] == "sentence"]


def test_numbers_in_ignores_labels_and_reads_commas():
    assert numbers_in("Q2 FY27 NII was ₹34,619.18 crore, up 4.66% in 2026") == {
        "34619.18",
        "4.66",
        "2026",
    }


async def test_blocked_question_never_reaches_retrieval_or_llm():
    log, llm = [], FakeLLM()
    eng = engine(llm, audit=log.append)
    events, _ = await run(eng, "Should I buy HDFC Bank?")
    assert events[-1] == {
        "type": "done",
        "status": "refused",
        "text": REFUSAL,
        **{k: events[-1][k] for k in ("request_id",)},
    }
    assert eng.retriever.calls == [] and llm.prompts == []
    assert [e["event_type"] for e in log] == ["query", "guardrail"]


async def test_cited_sentences_survive_with_rendered_citations():
    llm = FakeLLM([{"text": "HDFC Bank's gross NPA ratio was 1.11%.", "sources": ["C1"]}])
    _, sentences = await run(engine(llm))
    assert sentences == [
        {
            "type": "sentence",
            "text": "HDFC Bank's gross NPA ratio was 1.11%.",
            "citations": [f"[{SHA[:16]}:2:1.00,2.00,3.00,4.00]"],
        }
    ]


@pytest.mark.parametrize(
    "bad",
    [
        {"text": "Gross NPA ratio was 1.12%.", "sources": ["C1"]},
        {"text": "Gross NPA ratio was 1.11%.", "sources": []},
        {"text": "Gross NPA ratio was 1.11%.", "sources": ["C9"]},
        {"text": "Capital adequacy was 18.9%.", "sources": ["C1"]},
    ],
    ids=["number not in source", "no sources", "unknown source", "number only in uncited passage"],
)
async def test_unsupported_sentences_are_dropped(bad):
    good = {"text": "Gross NPA ratio was 1.11%.", "sources": ["C1"]}
    events, sentences = await run(engine(FakeLLM([good, bad])))
    assert [s["text"] for s in sentences] == [good["text"]]
    assert events[-1]["dropped"] == 1


async def test_nothing_supported_means_not_disclosed():
    events, sentences = await run(engine(FakeLLM([{"text": "It was 7.5%.", "sources": ["C1"]}])))
    assert sentences == []
    assert events[-1]["status"] == "not_disclosed" and events[-1]["text"] == NOT_DISCLOSED


async def test_llm_failure_fails_closed():
    events, sentences = await run(engine(FakeLLM(fail=True)))
    assert sentences == [] and events[-1]["status"] == "not_disclosed"


async def test_math_results_are_cited_and_numbers_must_match_exactly():
    llm = FakeLLM(
        [
            {"text": "Standalone net profit grew 4.66% year on year.", "sources": ["M1"]},
            {"text": "That is roughly 4.7% growth.", "sources": ["M1"]},
        ],
        math=[{"op": "yoy", "refs": [REF.__dict__]}],
    )
    sandbox = FakeSandbox()
    events, sentences = await run(engine(llm, sandbox))
    assert [s["text"] for s in sentences] == ["Standalone net profit grew 4.66% year on year."]
    assert sentences[0]["citations"] == [f"[{SHA[:16]}:2:270.76,360.96,300.54,365.84]"]
    assert sandbox.requests[0][1] == date(2026, 11, 30)
    assert "4.66" in llm.prompts[1] and "19509.96" not in llm.prompts[0].split("FACTS")[0]


async def test_math_that_is_not_disclosed_is_skipped_not_invented():
    llm = FakeLLM(
        [{"text": "Growth was 4.66%.", "sources": ["M1"]}],
        math=[{"op": "yoy", "refs": [REF.__dict__]}],
    )
    events, sentences = await run(engine(llm, FakeSandbox(NotDisclosed("prior year missing"))))
    assert sentences == [] and events[-1]["status"] == "not_disclosed"


async def test_advice_in_generated_answer_refuses_whole_answer():
    log = []
    llm = FakeLLM(
        [
            {"text": "Gross NPA ratio was 1.11%.", "sources": ["C1"]},
            {"text": "We recommend buying at 1.11% GNPA.", "sources": ["C1"]},
        ]
    )
    events, sentences = await run(engine(llm, audit=log.append))
    assert sentences == [] and events[-1]["status"] == "refused"
    assert "guardrail" in [e["event_type"] for e in log]


async def test_audit_trail_and_tenant_scoping():
    log, tenant = [], uuid.uuid4()
    llm = FakeLLM(
        [{"text": "Gross NPA ratio was 1.11%.", "sources": ["C1"]}],
        math=[{"op": "yoy", "refs": [REF.__dict__]}],
    )
    eng = engine(llm, audit=log.append)
    await run(eng, tenant=tenant)
    assert eng.retriever.calls[0][1] == tenant
    assert [e["event_type"] for e in log] == ["query", "retrieval", "sql_execution", "response"]
    assert all(e["tenant_id"] == tenant for e in log)
    assert log[1]["payload"]["chunks"][0] == f"[{SHA[:16]}:2:1.00,2.00,3.00,4.00]"
    assert log[2]["payload"]["operations"][0]["op"] == "yoy"


BAJAJ_HIT = {
    "doc_id": "839298835cabb23b" + "0" * 48,
    "page": 6,
    "bbox": ["1.00", "1.00", "2.00", "2.00"],
    "isin": "INE918I01026",
    "text": "Combined ratio was 104.5% this quarter.",
    "heading": None,
}


class ScopedRetriever(FakeRetriever):
    def search(self, query, tenant_id, limit=5, rerank=False, expand=True, isins=None):
        self.calls.append((query, tenant_id, isins))
        return SearchResult(HITS + [BAJAJ_HIT], False, query)


class Resolver:
    def resolve(self, question):
        from retailedge_api.engine.entities import Scope

        if "Infosys" in question:
            return Scope(set(), ["Infosys Limited"])
        return Scope({"INE040A01034"} if "HDFC" in question else set(), [])


def scoped(llm, log=None):
    return AnswerEngine(
        ScopedRetriever(),
        FakeSandbox(),
        llm,
        catalog,
        log.append if log is not None else [].append,
        resolver=Resolver(),
    )


async def test_unindexed_company_is_not_disclosed_without_retrieval():
    log, llm = [], FakeLLM()
    eng = scoped(llm, log)
    events, sentences = await run(eng, "What was Infosys's revenue?")
    assert sentences == [] and events[-1]["status"] == "not_disclosed"
    assert events[-1]["text"] == NOT_DISCLOSED
    assert eng.retriever.calls == [] and llm.prompts == []
    assert log[-1]["payload"]["unindexed"] == ["Infosys Limited"]


async def test_named_company_scopes_retrieval_and_drops_foreign_citations():
    llm = FakeLLM(
        [
            {"text": "Gross NPA ratio was 1.11%.", "sources": ["C1"]},
            {"text": "Combined ratio was 104.5% this quarter.", "sources": ["C3"]},
        ]
    )
    eng = scoped(llm)
    events, sentences = await run(eng, "What is HDFC Bank's gross NPA ratio?")
    assert eng.retriever.calls[0][2] == {"INE040A01034"}
    assert [s["text"] for s in sentences] == ["Gross NPA ratio was 1.11%."]
    assert events[-1]["dropped"] == 1
    assert "C3" not in llm.prompts[-1]


async def test_math_refs_outside_scope_are_refused():
    llm = FakeLLM([], math=[{"op": "yoy", "refs": [{**REF.__dict__, "isin": "INE918I01026"}]}])
    eng = scoped(llm)
    await run(eng, "How did HDFC Bank's profit grow?")
    assert eng.sandbox.requests == []


async def test_not_disclosed_says_why():
    failed, _ = await run(engine(FakeLLM(fail=True)))
    empty, _ = await run(engine(FakeLLM([{"text": "It was 7.5%.", "sources": ["C1"]}])))
    unindexed, _ = await run(scoped(FakeLLM()), "What was Infosys's revenue?")
    assert failed[-1]["reason"] == "model_error"
    assert empty[-1]["reason"] == "no_supported_sentences"
    assert unindexed[-1]["reason"] == "unindexed_company"


async def test_plan_prompt_states_each_operation_contract():
    llm = FakeLLM()
    await run(engine(llm))
    plan = llm.prompts[0]
    for contract in [
        "yoy(fact)",
        "change(fact)",
        "difference(fact_a, fact_b)",
        "same fiscal_period",
    ]:
        assert contract in plan


async def test_sentences_built_on_sandbox_results_carry_the_formula():
    llm = FakeLLM(
        [
            {"text": "Standalone net profit grew 4.66% year on year.", "sources": ["M1"]},
            {"text": "Gross NPA ratio was 1.11%.", "sources": ["C1"]},
        ],
        math=[{"op": "yoy", "refs": [REF.__dict__]}],
    )
    _, sentences = await run(engine(llm))
    assert sentences[0]["computed"] == ["yoy: (19509.96 / 18641.28 - 1) x 100 = 4.66 percent"]
    assert "computed" not in sentences[1]


async def test_forced_scope_overrides_the_question_and_skips_unindexed_check():
    llm = FakeLLM(
        [
            {"text": "Gross NPA ratio was 1.11%.", "sources": ["C1"]},
            {"text": "Combined ratio was 104.5% this quarter.", "sources": ["C3"]},
        ]
    )
    eng = scoped(llm)
    events, sentences = await run_forced(
        eng, "Compare with Infosys: gross NPA ratio?", {"INE040A01034"}
    )
    assert eng.retriever.calls[0][2] == {"INE040A01034"}
    assert [s["text"] for s in sentences] == ["Gross NPA ratio was 1.11%."]
    assert events[-1]["status"] == "answered"


async def run_forced(eng, question, isins):
    events = [
        e
        async for e in eng.answer(
            question, None, date(2026, 11, 30), uuid.uuid4(), scope_isins=isins
        )
    ]
    return events, [e for e in events if e["type"] == "sentence"]
