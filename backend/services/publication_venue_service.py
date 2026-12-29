
import ipaddress
import logging
import re
import socket

from functools import lru_cache
from html.parser import HTMLParser
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import (
    HTTPRedirectHandler,
    Request,
    build_opener,
)

from backend.services.web_search_service import search_web


logger = logging.getLogger(__name__)


# =========================================================
# CONFIGURATION
# =========================================================

MAX_VENUE_SEARCH_RESULTS = 5
MIN_TITLE_SIMILARITY = 0.90

REQUEST_TIMEOUT = 15
MAX_PAGE_SIZE = 1_000_000
MAX_REDIRECTS = 3

USER_AGENT = "Mozilla/5.0 (compatible; KlyrithAI/1.0)"

OFFICIAL_PUBLICATION_DOMAINS = {
    "aclanthology.org",
    "neurips.cc",
    "proceedings.neurips.cc",
    "proceedings.mlr.press",
    "openreview.net",
    "dl.acm.org",
    "ieeexplore.ieee.org",
    "link.springer.com",
    "springer.com",
    "nature.com",
    "science.org",
    "pnas.org",
    "sciencedirect.com",
    "wiley.com",
    "frontiersin.org",
    "cell.com",
    "journals.plos.org",
    "academic.oup.com",
    "oup.com",
    "cambridge.org",
    "royalsocietypublishing.org",
    "jmlr.org",
    "aaai.org",
    "ijcai.org",
    "usenix.org",
    "bmj.com",
    "jamanetwork.com",
    "nejm.org",
}

STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be",
    "by", "for", "from", "in", "into", "is",
    "it", "of", "on", "or", "the", "to",
    "using", "with",
}


# =========================================================
# HTML METADATA EXTRACTION
# =========================================================

class PublicationPageParser(HTMLParser):

    def __init__(self):
        super().__init__()

        self.page_title = ""
        self.metadata = {}

        self._inside_title = False
        self._title_parts = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)

        if tag.lower() == "title":
            self._inside_title = True

        if tag.lower() != "meta":
            return

        name = (
            attrs.get("name")
            or attrs.get("property")
            or attrs.get("itemprop")
            or ""
        ).strip().lower()

        content = (attrs.get("content") or "").strip()

        if name and content:
            self.metadata[name] = content

    def handle_endtag(self, tag):
        if tag.lower() == "title":
            self._inside_title = False

    def handle_data(self, data):
        if self._inside_title:
            self._title_parts.append(data)

    def close(self):
        super().close()

        self.page_title = re.sub(
            r"\s+",
            " ",
            " ".join(self._title_parts),
        ).strip()


# =========================================================
# NORMALIZATION
# =========================================================

def _normalize_title(value):
    if not isinstance(value, str):
        return ""

    value = value.lower()
    value = re.sub(r"https?://\S+", " ", value)
    value = re.sub(r"[^a-z0-9\s]", " ", value)
    value = re.sub(r"\s+", " ", value)

    return value.strip()


def _title_similarity(first, second):
    first_words = {
        word
        for word in _normalize_title(first).split()
        if word not in STOPWORDS
    }

    second_words = {
        word
        for word in _normalize_title(second).split()
        if word not in STOPWORDS
    }

    if not first_words or not second_words:
        return 0.0

    intersection = len(first_words & second_words)
    union = len(first_words | second_words)

    return intersection / union if union else 0.0


def _normalize_doi(value):
    if not isinstance(value, str):
        return ""

    value = value.strip().lower()

    value = re.sub(
        r"^https?://(dx\.)?doi\.org/",
        "",
        value,
    )

    value = re.sub(r"^doi:\s*", "", value)

    return value.rstrip(" .;,)")


def _get_hostname(url):
    try:
        hostname = (
            urlparse(url).hostname or ""
        ).lower().rstrip(".")

        if hostname.startswith("www."):
            hostname = hostname[4:]

        return hostname

    except (ValueError, TypeError):
        return ""


def _is_official_publication_domain(url):
    hostname = _get_hostname(url)

    if not hostname:
        return False

    return any(
        hostname == domain
        or hostname.endswith("." + domain)
        for domain in OFFICIAL_PUBLICATION_DOMAINS
    )


# =========================================================
# NETWORK SAFETY
# =========================================================

def _is_public_url(url):
    try:
        parsed = urlparse(url)

        if parsed.scheme not in {"http", "https"}:
            return False

        if not parsed.hostname:
            return False

        if parsed.username or parsed.password:
            return False

        port = parsed.port

        if port is not None:
            expected_port = (
                443 if parsed.scheme == "https" else 80
            )

            if port != expected_port:
                return False

        hostname = parsed.hostname.rstrip(".").lower()

        if hostname in {"localhost", "localhost.localdomain"}:
            return False

        try:
            addresses = [
                ipaddress.ip_address(hostname)
            ]

        except ValueError:
            try:
                resolved = socket.getaddrinfo(
                    hostname,
                    port or (
                        443 if parsed.scheme == "https" else 80
                    ),
                    type=socket.SOCK_STREAM,
                )

                addresses = [
                    ipaddress.ip_address(item[4][0])
                    for item in resolved
                ]

            except (OSError, ValueError):
                return False

        return bool(addresses) and all(
            address.is_global
            for address in addresses
        )

    except (ValueError, TypeError):
        return False


class SafeRedirectHandler(HTTPRedirectHandler):

    def __init__(self):
        super().__init__()
        self.redirect_count = 0

    def redirect_request(
        self,
        req,
        fp,
        code,
        msg,
        headers,
        newurl,
    ):
        self.redirect_count += 1

        if self.redirect_count > MAX_REDIRECTS:
            raise HTTPError(
                req.full_url,
                code,
                "Maximum redirects exceeded",
                headers,
                fp,
            )

        if not _is_public_url(newurl):
            raise HTTPError(
                newurl,
                403,
                "Unsafe redirect destination rejected",
                headers,
                fp,
            )

        if not _is_official_publication_domain(newurl):
            raise HTTPError(
                newurl,
                403,
                "Redirect left the approved publication domain",
                headers,
                fp,
            )

        return super().redirect_request(
            req,
            fp,
            code,
            msg,
            headers,
            newurl,
        )


# =========================================================
# NEURIPS PDF TO ABSTRACT PAGE DISCOVERY
# =========================================================

def _discover_alternative_official_urls(url):
    """
    Convert a NeurIPS proceedings PDF URL into its corresponding
    official abstract-page URL.

    Example:

    /paper_files/paper/2017/file/HASH-Paper.pdf

    becomes:

    /paper/2017/hash/HASH-Abstract.html
    """

    if not isinstance(url, str):
        return []

    parsed = urlparse(url)

    if parsed.hostname not in {
        "proceedings.neurips.cc",
        "neurips.cc",
    }:
        return []

    pattern = (
        r"/paper_files/paper/"
        r"(?P<year>\d{4})/file/"
        r"(?P<hash>[a-fA-F0-9]{32})-Paper\.pdf$"
    )

    match = re.search(pattern, parsed.path)

    if not match:
        return []

    year = match.group("year")
    paper_hash = match.group("hash")

    alternative_url = (
        "https://proceedings.neurips.cc/"
        f"paper/{year}/hash/"
        f"{paper_hash}-Abstract.html"
    )

    return [alternative_url]


# =========================================================
# OFFICIAL PAGE FETCHING
# =========================================================

def _extract_page_metadata(url):

    if not _is_official_publication_domain(url):
        return {
            "status": "rejected_domain",
            "inspected": False,
            "warnings": [
                "The URL is not on an approved publication domain."
            ],
        }

    if not _is_public_url(url):
        return {
            "status": "unsafe_url",
            "inspected": False,
            "warnings": [
                "The URL failed network safety validation."
            ],
        }

    request = Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "text/html,application/xhtml+xml",
        },
        method="GET",
    )

    opener = build_opener(SafeRedirectHandler())

    try:
        with opener.open(
            request,
            timeout=REQUEST_TIMEOUT,
        ) as response:

            final_url = response.geturl()

            if not _is_official_publication_domain(final_url):
                return {
                    "status": "rejected_redirect",
                    "inspected": False,
                    "warnings": [
                        "The final URL is not an approved publication domain."
                    ],
                }

            if not _is_public_url(final_url):
                return {
                    "status": "unsafe_final_url",
                    "inspected": False,
                    "warnings": [
                        "The final URL failed network safety validation."
                    ],
                }

            content_type = (
                response.headers.get("Content-Type", "")
                .lower()
            )

            if (
                "text/html" not in content_type
                and "application/xhtml+xml" not in content_type
            ):
                return {
                    "status": "unsupported_content_type",
                    "inspected": False,
                    "content_type": content_type,
                    "final_url": final_url,
                    "warnings": [
                        "The official result is not an HTML page."
                    ],
                }

            content_length = response.headers.get(
                "Content-Length"
            )

            if content_length:
                try:
                    if int(content_length) > MAX_PAGE_SIZE:
                        return {
                            "status": "page_too_large",
                            "inspected": False,
                            "warnings": [
                                "The official page exceeds the size limit."
                            ],
                        }
                except ValueError:
                    pass

            raw_content = response.read(MAX_PAGE_SIZE + 1)

            if len(raw_content) > MAX_PAGE_SIZE:
                return {
                    "status": "page_too_large",
                    "inspected": False,
                    "warnings": [
                        "The official page exceeds the size limit."
                    ],
                }

            charset = (
                response.headers.get_content_charset()
                or "utf-8"
            )

            try:
                html = raw_content.decode(
                    charset,
                    errors="replace",
                )
            except LookupError:
                html = raw_content.decode(
                    "utf-8",
                    errors="replace",
                )

            parser = PublicationPageParser()
            parser.feed(html)
            parser.close()

            metadata = parser.metadata

            page_title = (
                metadata.get("citation_title")
                or metadata.get("dc.title")
                or metadata.get("og:title")
                or parser.page_title
            )

            page_doi = (
                metadata.get("citation_doi")
                or metadata.get("dc.identifier")
                or metadata.get("prism.doi")
                or ""
            )

            page_venue = (
                metadata.get("citation_conference_title")
                or metadata.get("citation_journal_title")
                or metadata.get("citation_publication_title")
                or metadata.get("prism.publicationname")
                or metadata.get("dc.source")
                or ""
            )

            page_date = (
                metadata.get("citation_publication_date")
                or metadata.get("citation_date")
                or metadata.get("dc.date")
                or metadata.get("article:published_time")
                or ""
            )

            return {
                "status": "html_inspected",
                "inspected": True,
                "final_url": final_url,
                "content_type": content_type,
                "page_title": page_title,
                "page_doi": _normalize_doi(page_doi),
                "page_venue": page_venue,
                "published_date": page_date,
            }

    except HTTPError as exc:
        logger.warning(
            "Official page returned HTTP %s: %s",
            exc.code,
            url,
        )

        return {
            "status": "http_error",
            "inspected": False,
            "http_status": exc.code,
            "warnings": [
                f"The official page returned HTTP {exc.code}."
            ],
        }

    except (URLError, TimeoutError, OSError, ValueError) as exc:
        logger.warning(
            "Could not inspect official page %s: %s",
            url,
            exc,
        )

        return {
            "status": "fetch_failed",
            "inspected": False,
            "warnings": [
                "The official publication page could not be fetched."
            ],
        }

    except Exception:
        logger.exception(
            "Unexpected publication page inspection error: %s",
            url,
        )

        return {
            "status": "inspection_error",
            "inspected": False,
            "warnings": [
                "An unexpected error occurred during page inspection."
            ],
        }


# =========================================================
# PAGE VERIFICATION
# =========================================================

def _verify_inspected_page(
    paper_title,
    paper_doi,
    page_result,
):

    if not page_result.get("inspected"):
        return {
            "matches": False,
            "reason": "The HTML page was not inspected.",
        }

    page_title = page_result.get("page_title") or ""

    if not page_title:
        return {
            "matches": False,
            "reason": "The page did not expose a publication title.",
        }

    similarity = _title_similarity(
        paper_title,
        page_title,
    )

    exact_title_match = (
        _normalize_title(paper_title)
        == _normalize_title(page_title)
    )

    normalized_paper_doi = _normalize_doi(paper_doi)
    normalized_page_doi = _normalize_doi(
        page_result.get("page_doi")
    )

    doi_match = bool(
        normalized_paper_doi
        and normalized_page_doi
        and normalized_paper_doi == normalized_page_doi
    )

    if (
        normalized_paper_doi
        and normalized_page_doi
        and normalized_paper_doi != normalized_page_doi
    ):
        return {
            "matches": False,
            "title_similarity": round(similarity, 4),
            "doi_match": False,
            "reason": "The official page exposes a conflicting DOI.",
        }

    if (
        not exact_title_match
        and similarity < MIN_TITLE_SIMILARITY
    ):
        return {
            "matches": False,
            "title_similarity": round(similarity, 4),
            "doi_match": doi_match,
            "reason": "The inspected page title does not sufficiently match.",
        }

    return {
        "matches": True,
        "title_similarity": round(similarity, 4),
        "exact_title_match": exact_title_match,
        "doi_match": doi_match,
    }


# =========================================================
# SEARCH RESULT MATCHING
# =========================================================

def _result_matches_paper(paper_title, paper_doi, result):

    result_title = result.get("title", "")
    result_content = result.get("content", "")
    result_url = result.get("url", "")

    combined_text = " ".join([
        result_title,
        result_content,
        result_url,
    ])

    similarity = _title_similarity(
        paper_title,
        result_title,
    )

    normalized_paper_doi = _normalize_doi(paper_doi)

    exact_title_match = (
        _normalize_title(paper_title)
        == _normalize_title(result_title)
    )

    result_dois = re.findall(
        r"10\.\d{4,9}/[^\s\"<>]+",
        combined_text,
        flags=re.IGNORECASE,
    )

    normalized_result_dois = {
        _normalize_doi(item)
        for item in result_dois
    }

    normalized_result_dois.discard("")

    doi_match = bool(
        normalized_paper_doi
        and normalized_paper_doi in normalized_result_dois
    )

    if (
        normalized_paper_doi
        and normalized_result_dois
        and normalized_paper_doi not in normalized_result_dois
    ):
        return {
            "matches": False,
            "title_similarity": round(similarity, 4),
            "doi_match": False,
            "reason": "Conflicting DOI detected.",
        }

    if (
        not exact_title_match
        and similarity < MIN_TITLE_SIMILARITY
    ):
        return {
            "matches": False,
            "title_similarity": round(similarity, 4),
            "doi_match": doi_match,
        }

    return {
        "matches": True,
        "title_similarity": round(similarity, 4),
        "doi_match": doi_match,
        "exact_title_match": exact_title_match,
    }


# =========================================================
# SEARCH QUERY
# =========================================================

def _build_search_query(title, doi=None, venue_hint=None):

    query_parts = [f'"{title}"']

    if doi:
        query_parts.append(
            f'"{_normalize_doi(doi)}"'
        )

    if venue_hint:
        query_parts.append(
            f'"{venue_hint}"'
        )

    return " ".join(query_parts)


# =========================================================
# PUBLICATION VENUE VERIFICATION
# =========================================================

def verify_publication_venue(
    title,
    doi=None,
    venue_hint=None,
):
    """
    Verify a publication using:

    1. Official-domain search.
    2. Official HTML page inspection.
    3. NeurIPS PDF-to-abstract-page discovery when applicable.

    This service does not independently establish peer review.
    """

    if not isinstance(title, str) or not title.strip():
        return {
            "venue_verification_status": "venue_not_identified",
            "venue": venue_hint,
            "official_record_found": False,
            "official_page_inspected": False,
            "peer_review_status": "not_established",
            "evidence": [],
            "warnings": [
                "A valid paper title is required."
            ],
        }

    title = title.strip()

    query = _build_search_query(
        title,
        doi,
        venue_hint,
    )

    # -----------------------------------------------------
    # STAGE 1: SEARCH
    # -----------------------------------------------------

    try:
        search_result = search_web(
            query=query,
            max_results=MAX_VENUE_SEARCH_RESULTS,
            topic="general",
            search_depth="advanced",
        )

    except Exception:
        logger.exception(
            "Publication venue search failed for: %s",
            title,
        )

        return {
            "venue_verification_status": "verification_unavailable",
            "venue": venue_hint,
            "official_record_found": False,
            "official_page_inspected": False,
            "peer_review_status": "not_established",
            "evidence": [],
            "warnings": [
                "The publication venue search could not be completed."
            ],
        }

    candidates = []
    seen_urls = set()

    for result in search_result.get("results", []):

        if not isinstance(result, dict):
            continue

        url = result.get("url", "")

        if not url:
            continue

        if not _is_official_publication_domain(url):
            continue

        match = _result_matches_paper(
            paper_title=title,
            paper_doi=doi,
            result=result,
        )

        if not match.get("matches"):
            continue

        normalized_url = url.rstrip("/").lower()

        if normalized_url in seen_urls:
            continue

        seen_urls.add(normalized_url)

        candidates.append({
            "title": result.get("title"),
            "url": url,
            "domain": _get_hostname(url),
            "title_similarity": match.get("title_similarity"),
            "exact_title_match": match.get(
                "exact_title_match",
                False,
            ),
            "doi_match": match.get("doi_match", False),
            "published_date": result.get("published_date"),
            "evidence_type": "official_domain_search_result",
        })

    if not candidates:
        return {
            "venue_verification_status": (
                "venue_identified_unverified"
                if venue_hint
                else "venue_not_identified"
            ),
            "venue": venue_hint,
            "official_record_found": False,
            "official_page_inspected": False,
            "peer_review_status": "not_established",
            "evidence": [],
            "warnings": [
                "No matching result was found on the configured "
                "official publication domains."
            ],
        }

    # -----------------------------------------------------
    # STAGE 2: INSPECT ORIGINAL AND DISCOVERED HTML URLS
    # -----------------------------------------------------

    evidence = []
    inspected_match_found = False
    inspected_page_found = False

    for candidate in candidates:

        urls_to_inspect = [
            candidate["url"]
        ]

        alternative_urls = _discover_alternative_official_urls(
            candidate["url"]
        )

        for alternative_url in alternative_urls:
            if alternative_url not in urls_to_inspect:
                urls_to_inspect.append(alternative_url)

        inspected_urls = set()

        for inspection_url in urls_to_inspect:

            if inspection_url in inspected_urls:
                continue

            inspected_urls.add(inspection_url)

            page_result = _extract_page_metadata(
                inspection_url
            )

            page_verification = _verify_inspected_page(
                paper_title=title,
                paper_doi=doi,
                page_result=page_result,
            )

            inspected = page_result.get("inspected", False)

            if inspected:
                inspected_page_found = True

            page_matches = page_verification.get("matches", False)

            if inspected and page_matches:
                inspected_match_found = True

            item = dict(candidate)

            item["inspection_url"] = inspection_url

            item["page_inspection"] = {
                "status": page_result.get("status"),
                "inspected": inspected,
                "final_url": page_result.get("final_url"),
                "page_title": page_result.get("page_title"),
                "page_doi": page_result.get("page_doi"),
                "page_venue": page_result.get("page_venue"),
                "published_date": (
                    page_result.get("published_date")
                    or candidate.get("published_date")
                ),
            }

            item["page_verification"] = page_verification

            if inspected and page_matches:
                item["evidence_type"] = (
                    "official_publisher_page_inspected"
                )
                item["url"] = page_result.get(
                    "final_url",
                    inspection_url,
                )

            evidence.append(item)

            if inspected and page_matches:
                break

        if inspected_match_found:
            break

    # -----------------------------------------------------
    # STAGE 3: FINAL RESULT
    # -----------------------------------------------------

    if inspected_match_found:
        return {
            "venue_verification_status": "official_page_verified",
            "venue": venue_hint,
            "official_record_found": True,
            "official_page_inspected": True,
            "peer_review_status": "not_established",
            "evidence": evidence,
            "warnings": [
                "An official publication HTML page was fetched "
                "and its title matched the requested research paper.",
                "This verification does not independently establish "
                "peer review."
            ],
        }

    if inspected_page_found:
        return {
            "venue_verification_status": "official_page_mismatch",
            "venue": venue_hint,
            "official_record_found": False,
            "official_page_inspected": True,
            "peer_review_status": "not_established",
            "evidence": evidence,
            "warnings": [
                "An official HTML page was inspected, but its "
                "publication metadata did not sufficiently match.",
                "The search-result match was not accepted as "
                "confirmation of the publication record."
            ],
        }

    return {
        "venue_verification_status": "official_domain_search_match",
        "venue": venue_hint,
        "official_record_found": True,
        "official_page_inspected": False,
        "peer_review_status": "not_established",
        "evidence": evidence,
        "warnings": [
            "A matching search result was found on an approved "
            "publication domain, but no matching HTML page "
            "could be independently inspected.",
            "This result does not independently establish peer review."
        ],
    }
