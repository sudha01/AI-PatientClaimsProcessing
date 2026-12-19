"""Claim storage on the local Azure emulator (Blob, Table, Queue)."""

from __future__ import annotations

import json
import os
import uuid
from datetime import datetime, timezone
from typing import Any

from azure.core.exceptions import ResourceExistsError, ResourceNotFoundError
from azure.data.tables import TableServiceClient
from azure.storage.blob import BlobServiceClient, ContentSettings
from azure.storage.queue import QueueClient

# Public emulator account printed by `floci az env`. Not a cloud secret.
FLOCI_CONNECTION_STRING = (
    "DefaultEndpointsProtocol=http;"
    "AccountName=devstoreaccount1;"
    "AccountKey=Eby8vdM02xNOcqFlqUwJPLlmEtlCDXJ1OUzFT50uSRZ6IFsuFq2UVErCz4I6tq/K1SZFPTOtr/KBHBeksoGMh0==;"
    "BlobEndpoint=http://localhost.floci.io:4577/devstoreaccount1;"
    "QueueEndpoint=http://localhost.floci.io:4577/devstoreaccount1-queue;"
    "TableEndpoint=http://localhost.floci.io:4577/devstoreaccount1-table;"
)

CONTAINER_NAME = "claims-inbound"
TABLE_NAME = "claims"
QUEUE_NAME = "claim-jobs"
LOG_SUFFIX = ".log.jsonl"
PARTITION_KEY = "claim"


class AzureClaimStore:
    def __init__(self, connection_string: str) -> None:
        self.connection_string = connection_string
        blob_service = BlobServiceClient.from_connection_string(connection_string)
        self.container = blob_service.get_container_client(CONTAINER_NAME)
        table_service = TableServiceClient.from_connection_string(connection_string)
        self.table = table_service.create_table_if_not_exists(TABLE_NAME)
        self.queue = QueueClient.from_connection_string(connection_string, QUEUE_NAME)
        self._ensure_container()
        self._ensure_queue()

    @classmethod
    def from_env(cls) -> "AzureClaimStore":
        connection_string = os.environ.get(
            "AZURE_STORAGE_CONNECTION_STRING",
            FLOCI_CONNECTION_STRING,
        )
        return cls(connection_string)

    def create_claim(self, filename: str, content: bytes) -> dict[str, Any]:
        document_id = str(uuid.uuid4())
        now = datetime.now(timezone.utc).isoformat()
        blob_name = f"{document_id}.pdf"
        self.container.upload_blob(
            name=blob_name,
            data=content,
            overwrite=True,
            content_settings=ContentSettings(content_type="application/pdf"),
        )
        record = {
            "PartitionKey": PARTITION_KEY,
            "RowKey": document_id,
            "document_id": document_id,
            "filename": filename,
            "status": "UPLOADED",
            "blob_name": blob_name,
            "created_at": now,
            "updated_at": now,
            "size_bytes": len(content),
        }
        self.table.upsert_entity(record)
        self.queue.send_message(document_id)
        self.append_log(document_id, "UPLOADED", f"Received {filename} ({len(content)} bytes); queued for processing")
        return _public_record(record)

    def download_pdf(self, document_id: str) -> bytes:
        return self.container.download_blob(f"{document_id}.pdf").readall()

    def get_claim(self, document_id: str) -> dict[str, Any] | None:
        try:
            entity = self.table.get_entity(partition_key=PARTITION_KEY, row_key=document_id)
        except ResourceNotFoundError:
            return None
        return _public_record(entity)

    def list_claims(self) -> list[dict[str, Any]]:
        entities = self.table.query_entities(f"PartitionKey eq '{PARTITION_KEY}'")
        records = [_public_record(entity) for entity in entities]
        return sorted(records, key=lambda record: record["created_at"], reverse=True)

    def delete_claim(self, document_id: str) -> bool:
        if self.get_claim(document_id) is None:
            return False
        for name in (f"{document_id}.pdf", f"{document_id}{LOG_SUFFIX}"):
            try:
                self.container.delete_blob(name)
            except ResourceNotFoundError:
                pass
        self.table.delete_entity(partition_key=PARTITION_KEY, row_key=document_id)
        return True

    def append_log(self, document_id: str, step: str, message: str, level: str = "info") -> None:
        """Append an event to the claim's log blob ({id}.log.jsonl). One worker per claim, so no locking."""
        entry = {"ts": datetime.now(timezone.utc).isoformat(), "level": level, "step": step, "message": message}
        blob = self.container.get_blob_client(f"{document_id}{LOG_SUFFIX}")
        try:
            existing = blob.download_blob().readall()
        except ResourceNotFoundError:
            existing = b""
        data = existing + (json.dumps(entry) + "\n").encode("utf-8")
        blob.upload_blob(data, overwrite=True, content_settings=ContentSettings(content_type="application/x-ndjson"))

    def get_log(self, document_id: str) -> list[dict[str, Any]]:
        try:
            raw = self.container.download_blob(f"{document_id}{LOG_SUFFIX}").readall()
        except ResourceNotFoundError:
            return []
        entries = []
        for line in raw.decode("utf-8").splitlines():
            if line.strip():
                try:
                    entries.append(json.loads(line))
                except ValueError:
                    continue
        return entries

    def update_status(self, document_id: str, status: str, **fields: Any) -> None:
        """Set status plus extra string/number columns, bumping updated_at."""
        entity = dict(self.table.get_entity(partition_key=PARTITION_KEY, row_key=document_id))
        entity.update(fields)
        entity["status"] = status
        entity["updated_at"] = datetime.now(timezone.utc).isoformat()
        self.table.upsert_entity(entity)

    def get_result(self, document_id: str) -> dict[str, Any] | None:
        try:
            entity = self.table.get_entity(partition_key=PARTITION_KEY, row_key=document_id)
        except ResourceNotFoundError:
            return None
        return {
            "document_id": document_id,
            "status": entity["status"],
            "extracted": _loads(entity.get("result_json"), None),
            "findings": _loads(entity.get("findings_json"), []),
            "reasons": _loads(entity.get("reasons_json"), []),
            "error": entity.get("error") or None,
            "page_count": int(entity["page_count"]) if entity.get("page_count") is not None else None,
            "text_source": entity.get("text_source") or None,
        }

    def receive_jobs(self, max_messages: int = 5, visibility_timeout: int = 60) -> list[Any]:
        return list(self.queue.receive_messages(max_messages=max_messages, visibility_timeout=visibility_timeout))

    def delete_job(self, message: Any) -> None:
        self.queue.delete_message(message)

    def ping(self) -> bool:
        try:
            self.container.get_container_properties()
            return True
        except Exception:
            return False

    def _ensure_container(self) -> None:
        try:
            self.container.create_container()
        except ResourceExistsError:
            return

    def _ensure_queue(self) -> None:
        try:
            self.queue.create_queue()
        except ResourceExistsError:
            return


def _loads(value: Any, default: Any) -> Any:
    if not value:
        return default
    try:
        return json.loads(value)
    except (TypeError, ValueError):
        return default


def _public_record(entity: dict[str, Any]) -> dict[str, Any]:
    extracted = _loads(entity.get("result_json"), None) or {}
    findings = _loads(entity.get("findings_json"), [])
    return {
        "error": entity.get("error") or None,
        "reasons": _loads(entity.get("reasons_json"), []),
        "document_id": entity["document_id"],
        "filename": entity["filename"],
        "status": entity["status"],
        "blob_name": entity["blob_name"],
        "created_at": entity["created_at"],
        "updated_at": entity["updated_at"],
        "size_bytes": int(entity["size_bytes"]),
        "page_count": int(entity["page_count"]) if entity.get("page_count") is not None else None,
        "text_source": entity.get("text_source") or None,
        "patient_name": extracted.get("patient_name"),
        "confidence": extracted.get("confidence"),
        "gross_charges": extracted.get("gross_charges"),
        "patient_responsibility": extracted.get("patient_responsibility"),
        "finding_codes": [f.get("code") for f in findings if f.get("severity") != "info"],
    }
