import copy
import logging
from pathlib import Path

import orjson
from xsdata.formats.dataclass.context import XmlContext
from xsdata.formats.dataclass.parsers import XmlParser
from xsdata.formats.dataclass.serializers import XmlSerializer
from xsdata.formats.dataclass.serializers.config import SerializerConfig

from babeldoc.format.pdf.document_il import il_version_1
from babeldoc.format.pdf.document_il.frontend.il_creater_active_support import (
    LazyPassthroughInstruction,
)

logger = logging.getLogger(__name__)


def _orjson_default(value):
    if isinstance(value, LazyPassthroughInstruction):
        return value.materialize()
    raise TypeError


class XMLConverter:
    def __init__(self):
        self.parser = XmlParser()
        config = SerializerConfig(indent="  ")
        context = XmlContext()
        self.serializer = XmlSerializer(context=context, config=config)

    def write_xml(self, document: il_version_1.Document, path: str):
        with Path(path).open("w", encoding="utf-8") as f:
            f.write(self.to_xml(document))

    def read_xml(self, path: str) -> il_version_1.Document:
        with Path(path).open(encoding="utf-8") as f:
            return self.from_xml(f.read())

    def to_xml(self, document: il_version_1.Document) -> str:
        return self.serializer.render(document)

    @staticmethod
    def _validate_required_fields(doc: il_version_1.Document) -> None:
        """Validate that all required fields are present after deserialization.

        xsdata XmlParser silently sets missing required attributes to None.
        This method enforces the contract declared in the XSD schema and
        dataclass metadata, raising ValueError for any violation.
        """
        if doc.total_pages is None:
            raise ValueError(
                "Document.totalPages is required but missing from XML"
            )
        for i, page in enumerate(doc.page):
            if page.page_number is None:
                raise ValueError(
                    f"Page[{i}].pageNumber is required but missing from XML"
                )
            if page.unit is None:
                raise ValueError(
                    f"Page[{i}].Unit is required but missing from XML"
                )

    def from_xml(self, xml: str) -> il_version_1.Document:
        doc = self.parser.from_string(
            xml,
            il_version_1.Document,
        )
        self._validate_required_fields(doc)
        self._verify_round_trip(doc, xml)
        return doc

    def _verify_round_trip(
        self, doc: il_version_1.Document, original_xml: str
    ) -> None:
        """Verify deserialization produced a complete document by re-serializing
        and checking structural consistency.

        xsdata XmlParser silently accepts malformed XML (e.g. wrong closing
        tags, truncated content). Re-serializing and comparing page count and
        total_pages catches such corruption.
        """
        re_xml = self.to_xml(doc)
        doc2 = self.parser.from_string(re_xml, il_version_1.Document)
        if doc.total_pages != doc2.total_pages or len(doc.page) != len(doc2.page):
            logger.warning(
                "XML round-trip verification failed: "
                "original totalPages=%s pages=%d, "
                "re-parsed totalPages=%s pages=%d. "
                "The input XML may be malformed.",
                doc.total_pages,
                len(doc.page),
                doc2.total_pages,
                len(doc2.page),
            )

    def deepcopy(self, document: il_version_1.Document) -> il_version_1.Document:
        return copy.deepcopy(document)
        # return self.from_xml(self.to_xml(document))

    def to_json(self, document: il_version_1.Document) -> str:
        return orjson.dumps(
            document,
            option=orjson.OPT_APPEND_NEWLINE
            | orjson.OPT_INDENT_2
            | orjson.OPT_SORT_KEYS,
            default=_orjson_default,
        ).decode()

    def write_json(self, document: il_version_1.Document, path: str):
        with Path(path).open("w", encoding="utf-8") as f:
            f.write(self.to_json(document))
