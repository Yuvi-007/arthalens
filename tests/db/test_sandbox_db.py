from datetime import date

from retailedge_api.engine.facts import PostgresFacts
from retailedge_api.engine.sandbox import FactRef, Sandbox
from test_schema import ISIN, fact, seed

Q3, PRIOR = "FY2027-Q3", "FY2026-Q3"
PUBLISHED = date(2026, 10, 17)


async def test_yoy_from_real_point_in_time_facts(db):
    doc = await seed(db)
    async with db.owner() as o:
        await fact(o, doc, PUBLISHED, "19509.96", metric="net_profit", fiscal_period=Q3)
        await fact(o, doc, PUBLISHED, "18641.28", metric="net_profit", fiscal_period=PRIOR)
    async with db.app() as c:
        facts = PostgresFacts(c)
        result = await Sandbox(facts).yoy(FactRef(ISIN, "net_profit", "standalone", Q3), PUBLISHED)
        assert result.display == "4.66"
        assert result.inputs[0].page == 3
        assert result.inputs[0].bbox == ("1.00", "1.00", "9.00", "9.00")
        assert len(result.inputs[0].doc_id) == 64
        ref = FactRef(ISIN, "net_profit", "standalone", Q3)
        assert await facts.get(ref, date(2026, 10, 16)) is None


async def test_percent_facts_keep_reported_value(db):
    doc = await seed(db)
    async with db.owner() as o:
        await fact(
            o,
            doc,
            PUBLISHED,
            "1.11",
            metric="gross_npa_ratio",
            fiscal_period=Q3,
            original_unit="PERCENT",
            value_crores=None,
        )
    async with db.app() as c:
        got = await PostgresFacts(c).get(
            FactRef(ISIN, "gross_npa_ratio", "standalone", Q3), PUBLISHED
        )
    assert (str(got.value), got.unit) == ("1.11", "PERCENT")
