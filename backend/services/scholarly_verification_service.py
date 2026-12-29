
import json
import logging
import re
import ssl
import xml.etree.ElementTree as ET

import certifi

from difflib import SequenceMatcher
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen


logger = logging.getLogger(__name__)

CROSSREF_API = "https://api.crossref.org"
OPENALEX_API = "https://api.openalex.org"
ARXIV_API = "https://export.arxiv.org/api/query"

REQUEST_TIMEOUT = 15
USER_AGENT = "KlyrithAI/1.0 (scholarly metadata verification)"

SSL_CONTEXT = ssl.create_default_context(cafile=certifi.where())

ARXIV_DOI_PREFIX = "10.48550/arXiv."


# =========================================================
# NORMALIZATION
# =========================================================

def _normalize_text(value):
    if not isinstance(value, str):
        return ""

    value = value.lower().strip()
    value = re.sub(r"[^\w\s]", " ", value)

    return re.sub(r"\s+", " ", value)


def _normalize_doi(doi):
    if not isinstance(doi, str):
        return None

    doi = doi.strip()

    doi = re.sub(
        r"^https?://(dx\.)?doi\.org/",
        "",
        doi,
        flags=re.IGNORECASE
    )

    if not re.match(
        r"^10\.\d{4,9}/\S+$",
        doi,
        re.IGNORECASE
    ):
        return None

    return doi


def _title_similarity(first, second):
    first = _normalize_text(first)
    second = _normalize_text(second)

    if not first or not second:
        return 0.0

    return round(
        SequenceMatcher(None, first, second).ratio(),
        3
    )


def _normalize_author(name):
    return _normalize_text(name)


def _author_overlap(first, second):
    first_names = {
        _normalize_author(name)
        for name in first or []
        if name
    }

    second_names = {
        _normalize_author(name)
        for name in second or []
        if name
    }

    if not first_names or not second_names:
        return None

    return round(
        len(first_names.intersection(second_names))
        / min(len(first_names), len(second_names)),
        3
    )


# =========================================================
# IDENTIFIER EXTRACTION
# =========================================================

def _extract_arxiv_id(*values):
    patterns = [
        r"10\.48550/arxiv\.(\d{4}\.\d{4,5})(?:v\d+)?",
        r"arxiv(?:\.org)?/(?:abs|pdf)/(\d{4}\.\d{4,5})(?:v\d+)?",
        r"arxiv:\s*(\d{4}\.\d{4,5})(?:v\d+)?",
        r"\b(\d{4}\.\d{4,5})(?:v\d+)?\b",
    ]

    for value in values:
        if not isinstance(value, str):
            continue

        for pattern in patterns:
            match = re.search(
                pattern,
                value,
                flags=re.IGNORECASE
            )

            if match:
                return match.group(1)

    return None


def _is_url(value):
    if not isinstance(value, str):
        return False

    return bool(
        re.match(r"^https?://", value.strip(), re.IGNORECASE)
    )


# =========================================================
# HTTP REQUESTS
# =========================================================

def _request_json(url):
    request = Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/json"
        }
    )

    try:
        with urlopen(
            request,
            timeout=REQUEST_TIMEOUT,
            context=SSL_CONTEXT
        ) as response:
            return response.status, json.loads(
                response.read().decode("utf-8")
            )

    except HTTPError as error:
        logger.warning(
            "Scholarly provider returned HTTP %s",
            error.code
        )
        return error.code, None

    except (URLError, TimeoutError, OSError, ValueError):
        logger.exception("Scholarly metadata request failed.")
        return None, None


def _request_xml(url):
    request = Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/atom+xml"
        }
    )

    try:
        with urlopen(
            request,
            timeout=REQUEST_TIMEOUT,
            context=SSL_CONTEXT
        ) as response:
            return response.status, ET.fromstring(
                response.read()
            )

    except HTTPError as error:
        logger.warning(
            "arXiv returned HTTP %s",
            error.code
        )
        return error.code, None

    except (
        URLError,
        TimeoutError,
        OSError,
        ET.ParseError
    ):
        logger.exception("arXiv metadata request failed.")
        return None, None


# =========================================================
# ARXIV CANONICAL METADATA
# =========================================================

def _fetch_arxiv_record(arxiv_id):
    if not arxiv_id:
        return None

    params = urlencode({
        "id_list": arxiv_id
    })

    status, root = _request_xml(
        f"{ARXIV_API}?{params}"
    )

    if status != 200 or root is None:
        return None

    namespace = {
        "atom": "http://www.w3.org/2005/Atom",
        "arxiv": "http://arxiv.org/schemas/atom"
    }

    entry = root.find("atom:entry", namespace)

    if entry is None:
        return None

    title_element = entry.find("atom:title", namespace)

    title = (
        title_element.text.strip()
        if title_element is not None and title_element.text
        else ""
    )

    authors = []

    for author in entry.findall("atom:author", namespace):
        name_element = author.find("atom:name", namespace)

        if name_element is not None and name_element.text:
            authors.append(name_element.text.strip())

    published_element = entry.find(
        "atom:published",
        namespace
    )

    published = (
        published_element.text
        if published_element is not None
        else None
    )

    publication_year = None

    if published:
        match = re.match(r"(\d{4})", published)

        if match:
            publication_year = int(match.group(1))

    doi_element = entry.find(
        "arxiv:doi",
        namespace
    )

    actual_doi = (
        _normalize_doi(doi_element.text)
        if doi_element is not None and doi_element.text
        else None
    )

    if not actual_doi:
        actual_doi = f"{ARXIV_DOI_PREFIX}{arxiv_id}"

    id_element = entry.find("atom:id", namespace)

    canonical_url = (
        id_element.text.strip()
        if id_element is not None and id_element.text
        else f"https://arxiv.org/abs/{arxiv_id}"
    )

    return {
        "provider": "arXiv",
        "arxiv_id": arxiv_id,
        "title": title,
        "doi": actual_doi,
        "authors": authors,
        "publication_year": publication_year,
        "url": canonical_url
    }


# =========================================================
# CROSSREF
# =========================================================

def _extract_crossref_record(record):
    if not isinstance(record, dict):
        return None

    titles = record.get("title") or []
    title = titles[0] if titles else ""

    authors = []

    for author in record.get("author", []):
        if not isinstance(author, dict):
            continue

        name = " ".join(
            part for part in [
                author.get("given", ""),
                author.get("family", "")
            ]
            if part
        ).strip()

        if name:
            authors.append(name)

    containers = record.get("container-title") or []

    date_info = (
        record.get("published-print")
        or record.get("published-online")
        or record.get("published")
        or record.get("created")
        or {}
    )

    date_parts = date_info.get("date-parts", [[]])

    publication_year = (
        date_parts[0][0]
        if date_parts and date_parts[0]
        else None
    )

    return {
        "provider": "Crossref",
        "title": title,
        "doi": _normalize_doi(record.get("DOI")),
        "authors": authors,
        "journal": containers[0] if containers else None,
        "publisher": record.get("publisher"),
        "publication_year": publication_year,
        "record_type": record.get("type"),
        "url": record.get("URL"),
        "title_similarity": None,
        "author_overlap": None,
        "year_difference": None,
        "candidate_score": None
    }


def _search_crossref(title, doi=None, reference=None):
    """
    Search Crossref.

    When a DOI is supplied, resolve that exact DOI.

    When a reference is supplied, rank title-search candidates
    using title similarity, author overlap, and publication year.
    """

    if doi:
        url = (
            f"{CROSSREF_API}/works/"
            f"{quote(doi, safe='/')}"
        )

        status, data = _request_json(url)

        if status != 200 or not isinstance(data, dict):
            return None

        record = _extract_crossref_record(
            data.get("message", {})
        )

        if record:
            record["title_similarity"] = _title_similarity(
                title,
                record["title"]
            )

        return record

    params = urlencode({
        "query.title": title,
        "rows": 10
    })

    status, data = _request_json(
        f"{CROSSREF_API}/works?{params}"
    )

    if status != 200 or not isinstance(data, dict):
        return None

    items = data.get("message", {}).get("items", [])
    candidates = []

    for item in items:
        record = _extract_crossref_record(item)

        if not record or not record["title"]:
            continue

        similarity = _title_similarity(
            title,
            record["title"]
        )

        record["title_similarity"] = similarity

        score = similarity

        if reference:
            overlap = _author_overlap(
                record["authors"],
                reference.get("authors", [])
            )

            record["author_overlap"] = overlap

            if overlap is not None:
                score = (similarity * 0.60) + (overlap * 0.40)

            crossref_year = record.get("publication_year")
            reference_year = reference.get("publication_year")

            if crossref_year and reference_year:
                difference = abs(
                    crossref_year - reference_year
                )

                record["year_difference"] = difference

                if difference > 3:
                    score -= 0.20

                # A large year difference is a strong signal
                # that this is a different publication.
                if difference > 3:
                    record["candidate_score"] = round(
                        max(0.0, score),
                        3
                    )
                    continue

        if record.get("record_type") == "posted-content":
            score -= 0.15

        record["candidate_score"] = round(
            max(0.0, score),
            3
        )

        candidates.append(record)

    if not candidates:
        return None

    best = max(
        candidates,
        key=lambda item: item["candidate_score"]
    )

    if best["candidate_score"] < 0.80:
        return None

    # When we have a reference, require meaningful author
    # agreement whenever both records provide author lists.
    if reference:
        overlap = best.get("author_overlap")

        if overlap is not None and overlap < 0.50:
            return None

    return best


# =========================================================
# OPENALEX
# =========================================================

def _extract_openalex_record(item):
    if not isinstance(item, dict):
        return None

    title = item.get("title", "")

    if not title:
        return None

    authors = []

    for authorship in item.get("authorships", []):
        author = authorship.get("author", {})
        name = author.get("display_name")

        if name:
            authors.append(name)

    primary_location = item.get("primary_location") or {}
    source = primary_location.get("source") or {}

    return {
        "provider": "OpenAlex",
        "title": title,
        "doi": _normalize_doi(item.get("doi")),
        "authors": authors,
        "publication_year": item.get("publication_year"),
        "publication_type": item.get("type"),
        "journal": source.get("display_name"),
        "source_type": source.get("type"),
        "openalex_id": item.get("id"),
        "is_retracted": item.get("is_retracted"),
        "title_similarity": None
    }


def _search_openalex(title, doi=None, reference=None):
    """
    Search OpenAlex.

    Direct DOI resolution is used when a DOI is supplied.
    Otherwise, title candidates are ranked.
    """

    if doi:
        encoded_doi = quote(
            f"https://doi.org/{doi}",
            safe=""
        )

        status, data = _request_json(
            f"{OPENALEX_API}/works/{encoded_doi}"
        )

        if status != 200 or not isinstance(data, dict):
            return None

        record = _extract_openalex_record(data)

        if record:
            record["title_similarity"] = _title_similarity(
                title,
                record["title"]
            )

        return record

    params = urlencode({
        "search": title,
        "per-page": 10
    })

    status, data = _request_json(
        f"{OPENALEX_API}/works?{params}"
    )

    if status != 200 or not isinstance(data, dict):
        return None

    candidates = []

    for item in data.get("results", []):
        record = _extract_openalex_record(item)

        if not record:
            continue

        similarity = _title_similarity(
            title,
            record["title"]
        )

        record["title_similarity"] = similarity

        score = similarity

        if reference:
            overlap = _author_overlap(
                record["authors"],
                reference.get("authors", [])
            )

            if overlap is not None:
                score = (similarity * 0.60) + (overlap * 0.40)

            candidate_year = record.get("publication_year")
            reference_year = reference.get("publication_year")

            if candidate_year and reference_year:
                if abs(candidate_year - reference_year) > 3:
                    score -= 0.20

        record["candidate_score"] = round(
            max(0.0, score),
            3
        )

        candidates.append(record)

    if not candidates:
        return None

    best = max(
        candidates,
        key=lambda item: item["candidate_score"]
    )

    if best["candidate_score"] < 0.80:
        return None

    return best


# =========================================================
# RECORD COMPARISON
# =========================================================

def _compare_record_to_reference(record, reference):
    if not record or not reference:
        return {
            "matches_reference": None,
            "title_match": None,
            "author_overlap": None,
            "year_match": None,
            "doi_match": None
        }

    title_similarity = _title_similarity(
        reference.get("title"),
        record.get("title")
    )

    title_match = title_similarity >= 0.80

    overlap = _author_overlap(
        reference.get("authors"),
        record.get("authors")
    )

    reference_year = reference.get("publication_year")
    record_year = record.get("publication_year")

    year_match = None

    if reference_year and record_year:
        year_match = (
            abs(reference_year - record_year) <= 3
        )

    reference_doi = _normalize_doi(reference.get("doi"))
    record_doi = _normalize_doi(record.get("doi"))

    doi_match = None

    if reference_doi and record_doi:
        doi_match = (
            reference_doi.lower() == record_doi.lower()
        )

    matches = title_match

    if overlap is not None:
        matches = matches and overlap >= 0.50

    if year_match is False:
        matches = False

    if doi_match is False:
        matches = False

    return {
        "matches_reference": matches,
        "title_match": title_match,
        "title_similarity": title_similarity,
        "author_overlap": overlap,
        "year_match": year_match,
        "doi_match": doi_match
    }


def _compare_records(crossref, openalex):
    if not crossref or not openalex:
        return {
            "records_consistent": None,
            "title_match": None,
            "author_overlap": None,
            "year_match": None,
            "doi_match": None
        }

    title_match = (
        crossref.get("title_similarity", 0) >= 0.80
        and openalex.get("title_similarity", 0) >= 0.80
    )

    overlap = _author_overlap(
        crossref.get("authors"),
        openalex.get("authors")
    )

    crossref_year = crossref.get("publication_year")
    openalex_year = openalex.get("publication_year")

    year_match = None

    if crossref_year and openalex_year:
        year_match = (
            abs(crossref_year - openalex_year) <= 3
        )

    crossref_doi = crossref.get("doi")
    openalex_doi = openalex.get("doi")

    doi_match = None

    if crossref_doi and openalex_doi:
        doi_match = (
            crossref_doi.lower() == openalex_doi.lower()
        )

    consistency = title_match

    if overlap is not None:
        consistency = consistency and overlap >= 0.50

    if year_match is False:
        consistency = False

    if doi_match is False:
        consistency = False

    return {
        "records_consistent": consistency,
        "title_match": title_match,
        "author_overlap": overlap,
        "year_match": year_match,
        "doi_match": doi_match
    }


# =========================================================
# MAIN VERIFICATION
# =========================================================

def verify_scholarly_work(title, doi=None):
    """
    Verify scholarly bibliographic metadata.

    arXiv identifiers:
    1. Retrieve canonical metadata from arXiv.
    2. Resolve Crossref and OpenAlex using the canonical DOI.
    3. Compare provider results against the canonical record.

    General title searches:
    1. Search OpenAlex first.
    2. Use the OpenAlex result as a Crossref reference.
    3. Reject unrelated Crossref candidates.
    4. Report partial metadata if only one matching record remains.

    Metadata verification does not independently establish
    peer review or scientific correctness.
    """

    if not isinstance(title, str) or not title.strip():
        raise ValueError("A paper title is required.")

    original_title = title.strip()
    normalized_doi = _normalize_doi(doi)

    if doi and not normalized_doi:
        return {
            "verification_status": "invalid_doi",
            "peer_review_status": "not_established",
            "message": "The supplied DOI format is invalid.",
            "warnings": ["DOI format validation failed."]
        }

    arxiv_id = _extract_arxiv_id(
        original_title,
        normalized_doi
    )

    arxiv_record = None

    # -----------------------------------------------------
    # ARXIV IDENTIFIER-FIRST VERIFICATION
    # -----------------------------------------------------

    if arxiv_id:
        arxiv_record = _fetch_arxiv_record(arxiv_id)

        canonical_doi = (
            _normalize_doi(arxiv_record.get("doi"))
            if arxiv_record
            else f"{ARXIV_DOI_PREFIX}{arxiv_id}"
        )

        canonical_title = (
            arxiv_record.get("title")
            if arxiv_record and arxiv_record.get("title")
            else original_title
        )

        if _is_url(canonical_title):
            canonical_title = f"arXiv:{arxiv_id}"

        crossref_record = _search_crossref(
            canonical_title,
            canonical_doi
        )

        openalex_record = _search_openalex(
            canonical_title,
            canonical_doi
        )

        openalex_is_identifier_match = bool(
            not arxiv_record
            and openalex_record
            and _normalize_doi(openalex_record.get("doi"))
            and _normalize_doi(openalex_record.get("doi")).lower()
            == canonical_doi.lower()
            and openalex_record.get("title")
        )

        reference = arxiv_record

        if openalex_is_identifier_match:
            reference = dict(openalex_record)
            reference["provider"] = "OpenAlex (arXiv DOI fallback)"
            reference["metadata_source"] = "openalex_identifier_fallback"

        if arxiv_record:
            crossref_comparison = _compare_record_to_reference(
                crossref_record,
                reference
            )

            openalex_comparison = _compare_record_to_reference(
                openalex_record,
                reference
            )

        elif openalex_is_identifier_match:
            crossref_comparison = _compare_record_to_reference(
                crossref_record,
                reference
            )

            openalex_comparison = None

        else:
            crossref_comparison = None
            openalex_comparison = None

        provider_matches = []

        if crossref_record:
            provider_matches.append(crossref_comparison)

        if arxiv_record and openalex_record:
            provider_matches.append(openalex_comparison)

        warnings = []

        if not arxiv_record:
            warnings.append(
                "The arXiv identifier was detected, but canonical "
                "metadata could not be retrieved from arXiv."
            )

        if openalex_is_identifier_match:
            warnings.append(
                "OpenAlex supplied a fallback record with the exact "
                "arXiv DOI. Direct arXiv metadata retrieval should be "
                "retried when the service is available."
            )

        if not crossref_record:
            warnings.append(
                "Crossref did not return a record for the arXiv DOI."
            )

        if not openalex_record:
            warnings.append(
                "OpenAlex did not return a record for the arXiv DOI."
            )

        mismatched_providers = []

        if crossref_record and crossref_comparison:
            if not crossref_comparison["matches_reference"]:
                mismatched_providers.append("Crossref")

        if arxiv_record and openalex_record and openalex_comparison:
            if not openalex_comparison["matches_reference"]:
                mismatched_providers.append("OpenAlex")

        if mismatched_providers:
            warnings.append(
                "Provider results did not match the canonical reference: "
                + ", ".join(mismatched_providers) + "."
            )

        matching_count = sum(
            1
            for comparison in provider_matches
            if comparison
            and comparison.get("matches_reference") is True
        )

        if (
            arxiv_record
            and matching_count == len(provider_matches)
            and matching_count > 0
        ):
            if len(provider_matches) == 2:
                verification_status = "metadata_match"
            else:
                verification_status = "partial_metadata"

        elif arxiv_record and matching_count > 0:
            verification_status = "partial_metadata"

        elif openalex_is_identifier_match:
            if crossref_record and crossref_comparison:
                if crossref_comparison.get("matches_reference") is True:
                    verification_status = "partial_metadata"
                else:
                    verification_status = "provider_mismatch"
            else:
                verification_status = "openalex_identifier_match"

        elif provider_matches and mismatched_providers:
            verification_status = "provider_mismatch"

        elif arxiv_record:
            verification_status = "arxiv_record_found"

        else:
            verification_status = "identifier_metadata_unavailable"

        if openalex_record and openalex_record.get("is_retracted") is True:
            warnings.append(
                "OpenAlex indicates that the work is retracted."
            )

        return {
            "query": {
                "title": original_title,
                "doi": normalized_doi,
                "arxiv_id": arxiv_id
            },
            "verification_status": verification_status,
            "peer_review_status": "not_established",
            "peer_review_explanation": (
                "An arXiv record and bibliographic metadata do not "
                "independently establish whether a publication "
                "underwent peer review."
            ),
            "canonical_record": reference,
            "comparison": {
                "crossref_vs_arxiv": crossref_comparison,
                "openalex_vs_arxiv": openalex_comparison,
                "matching_provider_count": matching_count,
                "mismatched_providers": mismatched_providers
            },
            "crossref": crossref_record,
            "openalex": openalex_record,
            "warnings": warnings
        }

    # -----------------------------------------------------
    # GENERAL DOI / TITLE VERIFICATION
    # -----------------------------------------------------

    if normalized_doi:
        # An explicit DOI must be resolved directly by both
        # providers. Never replace it with a title candidate.
        crossref_record = _search_crossref(
            original_title,
            normalized_doi
        )

        openalex_record = _search_openalex(
            original_title,
            normalized_doi
        )

    else:
        # Step 1: Find the strongest OpenAlex title candidate.
        openalex_record = _search_openalex(
            original_title
        )

        # Step 2: Use its authors and publication year to
        # identify the corresponding Crossref record.
        crossref_record = _search_crossref(
            original_title,
            reference=openalex_record
        )

    comparison = _compare_records(
        crossref_record,
        openalex_record
    )

    records = [
        record
        for record in [crossref_record, openalex_record]
        if record is not None
    ]

    warnings = []

    if not records:
        verification_status = "not_found"

        warnings.append(
            "No matching records were found."
        )

    elif not crossref_record or not openalex_record:
        verification_status = "partial_metadata"

        warnings.append(
            "Only one matching scholarly provider returned a record. "
            "Independent metadata confirmation is unavailable."
        )

    elif comparison["records_consistent"]:
        verification_status = "metadata_match"

    else:
        verification_status = "conflicting_metadata"

        warnings.append(
            "Crossref and OpenAlex returned records with inconsistent "
            "bibliographic metadata. They must not be treated as the "
            "same verified publication."
        )

    if comparison.get("doi_match") is False:
        warnings.append(
            "The providers returned different DOI values."
        )

    if comparison.get("year_match") is False:
        warnings.append(
            "The publication years differ significantly."
        )

    if comparison.get("author_overlap") is not None:
        if comparison["author_overlap"] < 0.50:
            warnings.append(
                "The author lists have insufficient overlap."
            )

    if any(
        record.get("is_retracted") is True
        for record in records
    ):
        warnings.append(
            "OpenAlex indicates that the work is retracted."
        )

    return {
        "query": {
            "title": original_title,
            "doi": normalized_doi,
            "arxiv_id": None
        },
        "verification_status": verification_status,
        "peer_review_status": "not_established",
        "peer_review_explanation": (
            "Crossref and OpenAlex metadata cannot alone establish "
            "whether a publication underwent peer review."
        ),
        "comparison": comparison,
        "crossref": crossref_record,
        "openalex": openalex_record,
        "warnings": warnings
    }
