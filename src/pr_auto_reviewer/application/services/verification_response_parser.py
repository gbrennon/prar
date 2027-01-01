"""Parse JSON and narrative verifier responses."""

from __future__ import annotations

import json
import re
from typing import Any

from pr_auto_reviewer.application.services.balanced_json_extractor import (
    BalancedJsonExtractor,
)
from pr_auto_reviewer.application.services.verification_json_parser import (
    VerificationJsonParser,
)

_FINDING_RESULT_LINE = re.compile(
    r"(?:- |#### )?\*?\*?(?:Finding|Item)\s*(\d+)\*?\*?\s*[:—-]\s*(.+)",
    re.IGNORECASE,
)


class VerificationResponseParser:
    """Parse verifier result lists and exploration-tool call objects."""

    def __init__(self) -> None:
        self._extractor = BalancedJsonExtractor()
        self._json_parser = VerificationJsonParser()

    def parse(self, content: str) -> list[dict[str, Any]] | dict[str, Any] | None:
        """Parse JSON or fall back to the supported narrative result format."""
        extracted = self._extract_outermost_json(content)
        if extracted is not None:
            parsed = self.parse_json(extracted)
            if parsed is not None:
                return parsed
        recovered = self._recover_truncated_results(content)
        if recovered:
            return recovered
        return self._parse_prose(content)

    def parse_json(self, content: str) -> list[dict[str, Any]] | dict[str, Any] | None:
        """Parse one extracted JSON object or result array."""
        return self._json_parser.parse(content)

    def parse_prose(self, content: str) -> list[dict[str, Any]] | None:
        """Parse narrative finding-result lines without JSON coercion."""
        return self._parse_prose(content)

    def _extract_outermost_json(self, text: str) -> str | None:
        """Extract balanced JSON from a fenced block or surrounding prose."""
        fence_match = re.search(
            r"```(?:json)?\s*([\s\S]*?)\s*```", text, re.IGNORECASE,
        )
        candidates = [fence_match.group(1).strip()] if fence_match else []
        candidates.append(text)
        for candidate in candidates:
            parsed = self._extractor.extract(candidate)
            if parsed is not None:
                return parsed
        return None

    def _recover_truncated_results(
        self, content: str,
    ) -> list[dict[str, Any]] | None:
        """Recover complete result objects when the model response is truncated."""
        position = self._result_array_start(content)
        if position is None:
            return None
        recovered: list[dict[str, Any]] = []
        decoder = json.JSONDecoder()
        while position is not None:
            result, position = self._decode_result(content, position, decoder)
            if result is not None:
                recovered.append(result)
        return recovered or None

    def _result_array_start(self, content: str) -> int | None:
        """Return the position immediately after a results array opening."""
        marker = re.search(r'"results"\s*:\s*\[', content)
        return marker.end() if marker is not None else None

    def _decode_result(
        self, content: str, position: int, decoder: json.JSONDecoder,
    ) -> tuple[dict[str, Any] | None, int | None]:
        """Decode one complete result and return the next scan position."""
        position = self._skip_result_separator(content, position)
        if position >= len(content) or content[position] != "{":
            return None, None
        try:
            value, consumed = decoder.raw_decode(content[position:])
        except json.JSONDecodeError:
            return None, None
        if not isinstance(value, dict):
            return None, None
        return value, position + consumed

    def _skip_result_separator(self, content: str, position: int) -> int:
        """Skip whitespace and one result separator."""
        while position < len(content) and content[position].isspace():
            position += 1
        if position < len(content) and content[position] == ",":
            position += 1
        while position < len(content) and content[position].isspace():
            position += 1
        return position

    def _parse_prose(self, content: str) -> list[dict[str, Any]] | None:
        """Parse ``Finding N: ...`` lines into verification result records."""
        results: list[dict[str, Any]] = []
        for match in _FINDING_RESULT_LINE.finditer(content):
            rest = match.group(2).strip().lower()
            verified = not any(
                keyword in rest
                for keyword in (
                    "refuted",
                    "not found",
                    "doesn't exist",
                    "hallucinated",
                    "cannot verify",
                    "unable to",
                )
            )
            results.append({
                "finding_index": int(match.group(1)),
                "verified": verified,
                "reasoning": match.group(2).strip()[:200],
            })
        return results if results else None
