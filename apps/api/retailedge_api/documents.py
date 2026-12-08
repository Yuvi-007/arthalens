"""Short-lived presigned links to Bronze PDFs for the viewer. The lookup runs as retailedge_app
with the caller's tenant set, so row-level security decides what is visible: a document the
tenant cannot see is indistinguishable from one that does not exist, and nothing is signed."""

import re
import uuid
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass
from typing import Any

_DOC_ID = re.compile(r"^[0-9a-f]{16,64}$")


@dataclass(frozen=True)
class DocumentLink:
    doc_id: str
    url: str
    expires_in: int
    company: str = ""
    doc_type: str = ""
    fiscal_year: str = ""


class DocumentLinks:
    def __init__(
        self,
        acquire: Callable[[], AbstractAsyncContextManager[Any]],
        s3: Any,
        bucket: str,
        expires: int = 300,
    ) -> None:
        self.acquire, self.s3, self.bucket, self.expires = acquire, s3, bucket, expires

    async def presign(self, doc_id: str, tenant: uuid.UUID | None) -> DocumentLink | None:
        if not _DOC_ID.match(doc_id):
            raise ValueError("doc_id must be 16-64 lowercase hex characters")
        async with self.acquire() as conn, conn.transaction():
            await conn.execute(
                "SELECT set_config('app.tenant_id', $1, true)", str(tenant) if tenant else ""
            )
            rows = await conn.fetch(
                """SELECT d.sha256, d.s3_key, d.doc_type, d.fiscal_year, c.name AS company
                   FROM documents d JOIN companies c ON c.isin = d.isin
                   WHERE d.sha256 LIKE $1 LIMIT 2""",
                doc_id + "%",
            )
        if len(rows) != 1:  # not visible, missing, or an ambiguous prefix
            return None
        url = self.s3.generate_presigned_url(
            "get_object",
            Params={"Bucket": self.bucket, "Key": rows[0]["s3_key"]},
            ExpiresIn=self.expires,
        )
        row = rows[0]
        return DocumentLink(
            row["sha256"], url, self.expires, row["company"], row["doc_type"], row["fiscal_year"]
        )
