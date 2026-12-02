from typing import List
from uuid import UUID

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.entities.document import DocumentChunk
from app.domain.interfaces.document_chunk_repository import (
    DocumentChunkRepository,
)
from app.infrastructure.db.models import DocumentChunk as DocumentChunkModel


class DbDocumentChunkRepository(DocumentChunkRepository):
    """SQLAlchemy implementation of DocumentChunkRepository."""

    def __init__(self, db_session: AsyncSession):
        self.db_session = db_session

    async def add_chunks(
        self,
        document_id: UUID,
        session_id: UUID,
        chunks: List[DocumentChunk],
        embeddings: List[List[float]],
    ) -> int:
        if len(chunks) != len(embeddings):
            raise ValueError("Number of chunks and embeddings must match")

        db_chunks = [
            DocumentChunkModel(
                document_id=document_id,
                session_id=session_id,
                content=chunk.content,
                embedding=embedding,
                chunk_index=chunk.metadata.get("chunk_index", i),
            )
            for i, (chunk, embedding) in enumerate(zip(chunks, embeddings))
        ]

        self.db_session.add_all(db_chunks)
        await self.db_session.commit()
        return len(db_chunks)

    async def delete_by_document_id(self, document_id: UUID) -> None:
        stmt = delete(DocumentChunkModel).where(
            DocumentChunkModel.document_id == document_id
        )
        await self.db_session.execute(stmt)
        await self.db_session.commit()

    async def get_chunks_by_document_id(
        self, document_id: UUID
    ) -> List[DocumentChunk]:
        stmt = (
            select(DocumentChunkModel)
            .where(DocumentChunkModel.document_id == document_id)
            .order_by(DocumentChunkModel.chunk_index)
        )
        result = await self.db_session.execute(stmt)
        db_chunks = result.scalars().all()
        return [self._to_domain_entity(c) for c in db_chunks]

    async def retrieve_similar_chunks(
        self,
        session_id: UUID,
        query_embedding: List[float],
        query_text: str,
        k: int = 5,
    ) -> List[DocumentChunk]:
        # stmt = (
        #     select(DocumentChunkModel)
        #     .where(DocumentChunkModel.session_id == session_id)
        #     .order_by(
        #         DocumentChunkModel.embedding.l2_distance(query_embedding)
        #     )
        #     .limit(k)
        # )

        dense = (
            select(
                DocumentChunkModel.id.label("id"),
                func.row_number()
                .over(
                    order_by=DocumentChunkModel.embedding.l2_distance(
                        query_embedding
                    )
                )
                .label("dense_rank"),
            )
            .where(DocumentChunkModel.session_id == session_id)
            .limit(k * 3)
            .cte("dense")
        )
        ts_query = func.websearch_to_tsquery("english", query_text)
        sparse = (
            select(
                DocumentChunkModel.id.label("id"),
                func.row_number()
                .over(
                    order_by=func.ts_rank_cd(
                        DocumentChunkModel.search_vector, ts_query
                    ).desc()
                )
                .label("sparse_rank"),
            )
            .where(
                DocumentChunkModel.session_id == session_id,
                DocumentChunkModel.search_vector.op("@@")(ts_query),
            )
            .limit(k * 3)
            .cte("sparse")
        )
        rrf_score = func.coalesce(
            1.0 / (60 + dense.c.dense_rank), 0.0
        ) + func.coalesce(1.0 / (60 + sparse.c.sparse_rank), 0.0)
        stmt = (
            select(DocumentChunkModel)
            .select_from(
                dense.outerjoin(sparse, dense.c.id == sparse.c.id, full=True)
            )
            .join(
                DocumentChunkModel,
                DocumentChunkModel.id
                == func.coalesce(dense.c.id, sparse.c.id),
            )
            .order_by(rrf_score.desc())
            .limit(k)
        )
        result = await self.db_session.execute(stmt)
        return [self._to_domain_entity(c) for c in result.scalars().all()]

    def _to_domain_entity(self, db_chunk: DocumentChunkModel) -> DocumentChunk:
        return DocumentChunk(
            content=db_chunk.content,
            metadata={
                "document_id": str(db_chunk.document_id),
                "session_id": str(db_chunk.session_id),
                "chunk_index": db_chunk.chunk_index,
            },
        )
