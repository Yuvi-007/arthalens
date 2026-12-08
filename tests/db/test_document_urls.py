"""Presigned links are only issued for documents the caller's tenant can see (RLS)."""

from retailedge_api.documents import DocumentLinks
from test_schema import A, B, private_docs, seed


class FakeS3:
    def __init__(self):
        self.keys = []

    def generate_presigned_url(self, op, Params, ExpiresIn):  # noqa: N803 - boto3 signature
        self.keys.append((op, Params["Key"], ExpiresIn))
        return f"https://s3.test/{Params['Key']}?sig=x"


def links(db, s3):
    return DocumentLinks(lambda: db.app_with_context(), s3, "bucket", expires=300)


async def sha_of(db, tenant):
    async with db.superuser() as su:
        return await su.fetchval(
            "SELECT sha256 FROM documents WHERE tenant_id IS NOT DISTINCT FROM $1", tenant
        )


async def test_public_document_link_for_anyone(db):
    await seed(db)
    s3, sha = FakeS3(), "a" * 64
    for tenant in (None, A):
        link = await links(db, s3).presign(sha[:16], tenant)
        assert link.url.startswith("https://s3.test/") and link.expires_in == 300
    assert s3.keys[0] == ("get_object", f"{sha}.pdf", 300)


async def test_own_private_document(db):
    await private_docs(db)
    sha = await sha_of(db, A)
    link = await links(db, FakeS3()).presign(sha[:16], A)
    assert link.doc_id == sha
    assert (link.company, link.doc_type, link.fiscal_year) == ("HDFC Bank", "results", "FY2025")


async def test_other_tenants_document_is_invisible(db):
    await private_docs(db)
    sha = await sha_of(db, A)
    s3 = FakeS3()
    assert await links(db, s3).presign(sha[:16], B) is None
    assert await links(db, s3).presign(sha[:16], None) is None
    assert s3.keys == []  # nothing was signed


async def test_full_sha_also_works(db):
    await seed(db)
    assert (await links(db, FakeS3()).presign("a" * 64, None)).doc_id == "a" * 64
