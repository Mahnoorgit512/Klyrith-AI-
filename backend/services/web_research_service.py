import copy
import hashlib
import ipaddress
import logging
import re
from html.parser import HTMLParser
from urllib.error import HTTPError, URLError
from urllib.parse import (
    parse_qsl,
    urlencode,
    urlparse,
    urlunparse,
)
from urllib.request import Request, urlopen

from backend.services.web_search_service import search_web
from backend.services.scholarly_verification_service import (
    verify_scholarly_work,
)
from backend.services.publication_venue_service import (
    verify_publication_venue,
)


logger = logging.getLogger(__name__)


# =========================================================
# CONFIGURATION
# =========================================================

REQUEST_TIMEOUT = 20
MAX_PAGE_SIZE = 2 * 1024 * 1024
MAX_CONTENT_LENGTH = 12000
MIN_CONTENT_LENGTH = 100

MAX_SCHOLARLY_VERIFICATIONS = 3
MAX_PUBLICATION_VENUE_VERIFICATIONS = 3

MIN_VERIFIED_TITLE_SIMILARITY = 0.90

TRACKING_PARAMETERS = {
    "utm_source", "utm_medium", "utm_campaign",
    "utm_term", "utm_content", "fbclid", "gclid",
    "mc_cid", "mc_eid",
}

OFFICIAL_DOMAINS = {
    "openai.com",
    "anthropic.com",
    "deepmind.google",
    "ai.google.dev",
    "huggingface.co",
    "pytorch.org",
    "python.org",
    "developer.mozilla.org",
    "microsoft.com",
}

GOVERNMENT_SUFFIXES = (
    ".gov",
    ".gov.uk",
    ".gov.pk",
)

SCHOLARLY_PUBLISHERS = {
    "aclanthology.org",
    "dl.acm.org",
    "ieeexplore.ieee.org",
    "nature.com",
    "science.org",
    "pnas.org",
    "pubmed.ncbi.nlm.nih.gov",
    "journals.plos.org",
    "springer.com",
    "link.springer.com",
    "sciencedirect.com",
    "wiley.com",
    "frontiersin.org",
    "cell.com",
}

ACADEMIC_PREPRINT_DOMAINS = {
    "arxiv.org",
    "biorxiv.org",
    "medrxiv.org",
    "chemrxiv.org",
}

ACADEMIC_REVIEW_PLATFORMS = {
    "openreview.net",
}

ACADEMIC_INDEX_DOMAINS = {
    "semanticscholar.org",
    "crossref.org",
    "doi.org",
}

# Known unofficial mirrors and non-canonical scholarly hosts.
# These domains must not establish scholarly authority by themselves.

SCHOLARLY_MIRRORS = {
    "arxiv-txt.org": {
        "source_type": "scholarly_mirror",
        "credibility_label": (
            "Unofficial arXiv mirror; verify the paper against "
            "the authoritative arXiv record"
        ),
        "credibility_level": "unverified",
        "peer_review_status": "not_established",
        "domain_authority": "unofficial_mirror",
        "authoritative_domain": "arxiv.org",
    },
}

NON_CANONICAL_SCHOLARLY_HOSTS = {
    "web3.arxiv.org": {
        "source_type": "non_canonical_scholarly_host",
        "credibility_label": (
            "Non-canonical arXiv host; verify the record against "
            "the official arXiv domain"
        ),
        "credibility_level": "unverified",
        "peer_review_status": "not_established",
        "domain_authority": "non_canonical_host",
        "authoritative_domain": "arxiv.org",
    },
}

ACADEMIC_SUFFIXES = (
    ".edu",
    ".ac.uk",
    ".ac.in",
    ".edu.au",
)

NEWS_DOMAINS = {
    "reuters.com",
    "apnews.com",
    "bbc.com",
    "bbc.co.uk",
    "theguardian.com",
    "nytimes.com",
    "techcrunch.com",
    "arstechnica.com",
    "technologyreview.com",
}

INDUSTRY_PUBLISHERS = {
    "honeyhive.ai": {
        "source_type": "industry_vendor_article",
        "credibility_label": "AI industry vendor publication",
        "credibility_level": "medium",
        "peer_review_status": "not_established",
    },
}

CONTENT_PLATFORMS = {
    "daily.dev": {
        "source_type": "developer_content_aggregator",
        "credibility_label": "Developer content aggregation platform",
        "credibility_level": "medium",
        "peer_review_status": "not_applicable",
    },
}

EDITORIAL_NEWS_PUBLISHERS = {
    "agentry.news": {
        "source_type": "industry_news",
        "credibility_label": (
            "AI industry news publisher; editorial review is "
            "publisher-reported, not independently verified"
        ),
        "credibility_level": "medium",
        "peer_review_status": "not_applicable",
    },
}

SCHOLARLY_SOURCE_TYPES = {
    "academic_preprint",
    "academic_review_platform",
    "scholarly_publication",
    "academic_index",
    "research_article_metadata",
    "research_content_with_doi",
}


# =========================================================
# DOMAIN HELPERS
# =========================================================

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


def _domain_matches(hostname, domains):
    return any(
        hostname == domain
        or hostname.endswith("." + domain)
        for domain in domains
    )


def _get_publisher_classification(hostname, publishers):
    """Match a publisher domain and all its subdomains."""

    for domain, classification in publishers.items():
        if (
            hostname == domain
            or hostname.endswith("." + domain)
        ):
            return classification.copy()

    return None


def _get_scholarly_domain_assessment(url):
    """
    Identify authoritative scholarly hosts, unofficial mirrors,
    and non-canonical scholarly hosts.

    A domain classification is a provenance signal, not proof
    that a particular paper is genuine or peer reviewed.
    """

    hostname = _get_hostname(url)

    if not hostname:
        return {
            "domain_authority": "unknown",
            "is_unofficial_mirror": False,
            "authoritative_domain": None,
        }

    mirror = _get_publisher_classification(
        hostname,
        SCHOLARLY_MIRRORS,
    )

    if mirror:
        return {
            **mirror,
            "is_unofficial_mirror": True,
        }

    non_canonical = NON_CANONICAL_SCHOLARLY_HOSTS.get(
        hostname
    )

    if non_canonical:
        return {
            **non_canonical.copy(),
            "is_unofficial_mirror": False,
        }

    # arXiv is deliberately strict: arbitrary subdomains are
    # not automatically treated as the canonical repository.
    if hostname in {
        "arxiv.org",
        "export.arxiv.org",
    }:
        return {
            "domain_authority": "authoritative_repository",
            "is_unofficial_mirror": False,
            "authoritative_domain": "arxiv.org",
        }

    if _domain_matches(
        hostname,
        {
            "biorxiv.org",
            "medrxiv.org",
            "chemrxiv.org",
        },
    ):
        return {
            "domain_authority": "recognized_preprint_repository",
            "is_unofficial_mirror": False,
            "authoritative_domain": hostname.split(".", 1)[-1],
        }

    if _domain_matches(
        hostname,
        SCHOLARLY_PUBLISHERS,
    ):
        return {
            "domain_authority": "recognized_publisher_domain",
            "is_unofficial_mirror": False,
            "authoritative_domain": hostname,
        }

    if _domain_matches(
        hostname,
        ACADEMIC_INDEX_DOMAINS,
    ):
        return {
            "domain_authority": "recognized_academic_index",
            "is_unofficial_mirror": False,
            "authoritative_domain": hostname,
        }

    return {
        "domain_authority": "unclassified",
        "is_unofficial_mirror": False,
        "authoritative_domain": None,
    }


# =========================================================
# HTML EXTRACTION
# =========================================================

class WebpageParser(HTMLParser):
    """Extract page text, title, and useful metadata."""

    IGNORED_TAGS = {
        "script", "style", "noscript", "svg",
        "nav", "footer", "header", "aside",
    }

    BLOCK_TAGS = {
        "p", "div", "article", "section", "br",
        "h1", "h2", "h3", "h4", "li",
    }

    METADATA_KEYS = {
        "author",
        "article:author",
        "article:published_time",
        "article:modified_time",
        "article:section",
        "og:site_name",
        "og:type",
        "citation_author",
        "citation_publication_date",
        "citation_journal_title",
        "citation_doi",
        "dc.type",
        "dc.creator",
        "dc.date",
        "description",
    }

    def __init__(self):
        super().__init__()

        self.text_parts = []
        self.title_parts = []
        self.metadata = {}
        self.canonical_url = None

        self.ignored_depth = 0
        self.inside_title = False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)

        if tag in self.IGNORED_TAGS:
            self.ignored_depth += 1

        if tag == "title":
            self.inside_title = True

        if tag == "meta":
            key = (
                attrs.get("property")
                or attrs.get("name")
                or attrs.get("itemprop")
                or ""
            ).lower()

            content = attrs.get("content", "").strip()

            if key in self.METADATA_KEYS and content:
                self.metadata[key] = content

        if tag == "link":
            rel = attrs.get("rel", "").lower()

            if "canonical" in rel:
                self.canonical_url = attrs.get("href")

        if tag in self.BLOCK_TAGS:
            self.text_parts.append("\n")

    def handle_endtag(self, tag):
        if tag in self.IGNORED_TAGS and self.ignored_depth:
            self.ignored_depth -= 1

        if tag == "title":
            self.inside_title = False

        if tag in self.BLOCK_TAGS:
            self.text_parts.append("\n")

    def handle_data(self, data):
        if self.inside_title:
            self.title_parts.append(data)

        if not self.ignored_depth:
            cleaned = data.strip()

            if cleaned:
                self.text_parts.append(cleaned)

    @property
    def title(self):
        return " ".join(self.title_parts).strip()

    @property
    def text(self):
        content = " ".join(self.text_parts)
        content = re.sub(r"\s+", " ", content)
        return content.strip()


# =========================================================
# URL VALIDATION
# =========================================================

def _is_public_url(url):
    """Reject unsupported schemes, credentials, and local IPs."""

    try:
        parsed = urlparse(url)

        if parsed.scheme.lower() not in ("http", "https"):
            return False

        if not parsed.hostname:
            return False

        if parsed.username is not None or parsed.password is not None:
            return False

        hostname = parsed.hostname.lower().rstrip(".")

        if hostname in {
            "localhost",
            "localhost.localdomain",
        }:
            return False

        _ = parsed.port

        try:
            address = ipaddress.ip_address(hostname)

            if not address.is_global:
                return False

        except ValueError:
            pass

        return True

    except (ValueError, TypeError):
        return False


def _normalize_url(url):
    """Normalize URLs for duplicate detection."""

    try:
        parsed = urlparse(url)

        if parsed.username is not None or parsed.password is not None:
            return url

        hostname = _get_hostname(url)

        if not hostname:
            return url

        scheme = parsed.scheme.lower()
        port = parsed.port

        if port and not (
            (scheme == "http" and port == 80)
            or (scheme == "https" and port == 443)
        ):
            netloc = f"{hostname}:{port}"
        else:
            netloc = hostname

        filtered_params = [
            (key, value)
            for key, value in parse_qsl(
                parsed.query,
                keep_blank_values=True,
            )
            if key.lower() not in TRACKING_PARAMETERS
        ]

        normalized_query = urlencode(filtered_params)
        path = parsed.path.rstrip("/") or "/"

        return urlunparse((
            scheme,
            netloc,
            path,
            "",
            normalized_query,
            "",
        ))

    except (ValueError, TypeError):
        return url


# =========================================================
# WEBPAGE EXTRACTION
# =========================================================

def extract_webpage(url):
    """Download and extract readable content and metadata."""

    if not _is_public_url(url):
        return None

    request = Request(
        url,
        headers={
            "User-Agent": "KlyrithAI/1.0 (Web Research Bot)",
            "Accept": "text/html",
        },
    )

    try:
        with urlopen(
            request,
            timeout=REQUEST_TIMEOUT,
        ) as response:

            final_url = response.geturl()

            if not _is_public_url(final_url):
                return None

            content_type = response.headers.get(
                "Content-Type",
                "",
            )

            if "text/html" not in content_type.lower():
                return None

            html = response.read(MAX_PAGE_SIZE + 1)

            if len(html) > MAX_PAGE_SIZE:
                html = html[:MAX_PAGE_SIZE]

            encoding = (
                response.headers.get_content_charset()
                or "utf-8"
            )

            html = html.decode(
                encoding,
                errors="replace",
            )

        parser = WebpageParser()
        parser.feed(html)

        content = parser.text[:MAX_CONTENT_LENGTH]

        if len(content) < MIN_CONTENT_LENGTH:
            return None

        canonical_url = parser.canonical_url

        if canonical_url:
            if not canonical_url.startswith(("http://", "https://")):
                canonical_url = None
            elif not _is_public_url(canonical_url):
                canonical_url = None

        return {
            "title": parser.title or "Untitled webpage",
            "url": final_url,
            "canonical_url": canonical_url,
            "content": content,
            "page_metadata": parser.metadata,
            "extraction_status": "success",
        }

    except (
        HTTPError,
        URLError,
        TimeoutError,
        OSError,
        ValueError,
    ):
        logger.warning(
            "Could not extract webpage: %s",
            url,
        )
        return None


# =========================================================
# SOURCE CLASSIFICATION
# =========================================================

def classify_source(url, title="", metadata=None):
    """
    Classify publisher and content signals.

    Classification is heuristic. It does not prove factual
    accuracy or peer-review status.
    """

    metadata = metadata or {}

    hostname = _get_hostname(url)
    normalized_title = (title or "").lower()
    path = urlparse(url).path.lower()

    if not hostname:
        return {
            "source_type": "unknown",
            "credibility_label": "Unknown source",
            "credibility_level": "unverified",
            "peer_review_status": "unknown",
            "domain_authority": "unknown",
            "is_unofficial_mirror": False,
            "authoritative_domain": None,
        }

    # -----------------------------------------------------
    # STEP 1: SCHOLARLY DOMAIN IDENTITY
    # -----------------------------------------------------

    domain_assessment = _get_scholarly_domain_assessment(url)

    if domain_assessment.get("is_unofficial_mirror"):
        return domain_assessment

    if domain_assessment.get("domain_authority") == "non_canonical_host":
        return domain_assessment

    if hostname in {
        "arxiv.org",
        "export.arxiv.org",
    }:
        return {
            "source_type": "academic_preprint",
            "credibility_label": (
                "Official arXiv repository; peer-review status "
                "not established by repository hosting"
            ),
            "credibility_level": "medium",
            "peer_review_status": "not_established",
            **domain_assessment,
        }

    if _domain_matches(
        hostname,
        {
            "biorxiv.org",
            "medrxiv.org",
            "chemrxiv.org",
        },
    ):
        return {
            "source_type": "academic_preprint",
            "credibility_label": (
                "Recognized academic preprint repository; "
                "peer-review status not established"
            ),
            "credibility_level": "medium",
            "peer_review_status": "not_established",
            **domain_assessment,
        }

    if _domain_matches(hostname, ACADEMIC_REVIEW_PLATFORMS):
        return {
            "source_type": "academic_review_platform",
            "credibility_label": (
                "Academic review platform; individual review "
                "status requires verification"
            ),
            "credibility_level": "medium",
            "peer_review_status": "requires_page_verification",
            **domain_assessment,
        }

    if _domain_matches(hostname, SCHOLARLY_PUBLISHERS):
        return {
            "source_type": "scholarly_publication",
            "credibility_label": (
                "Scholarly publisher or publication platform; "
                "individual review status not independently verified"
            ),
            "credibility_level": "high",
            "peer_review_status": "publisher_or_proceedings_platform",
            **domain_assessment,
        }

    if _domain_matches(hostname, ACADEMIC_INDEX_DOMAINS):
        return {
            "source_type": "academic_index",
            "credibility_label": (
                "Academic index or research metadata service"
            ),
            "credibility_level": "medium",
            "peer_review_status": "not_applicable_to_index",
            **domain_assessment,
        }

    # -----------------------------------------------------
    # STEP 2: KNOWN PUBLISHER CLASSIFICATIONS
    # -----------------------------------------------------

    publisher_groups = (
        CONTENT_PLATFORMS,
        INDUSTRY_PUBLISHERS,
        EDITORIAL_NEWS_PUBLISHERS,
    )

    for publishers in publisher_groups:
        classification = _get_publisher_classification(
            hostname,
            publishers,
        )

        if classification:
            return {
                **classification,
                **domain_assessment,
            }

    # -----------------------------------------------------
    # STEP 3: GOVERNMENT AND OFFICIAL DOMAINS
    # -----------------------------------------------------

    if hostname.endswith(GOVERNMENT_SUFFIXES):
        return {
            "source_type": "government",
            "credibility_label": "Government domain",
            "credibility_level": "high",
            "peer_review_status": "not_applicable",
            **domain_assessment,
        }

    is_official_domain = _domain_matches(
        hostname,
        OFFICIAL_DOMAINS,
    )

    is_documentation_subdomain = (
        hostname.startswith("docs.")
        or hostname.startswith("developer.")
        or hostname.startswith("developers.")
    )

    documentation_markers = (
        "/docs",
        "/documentation",
        "/api",
        "/reference",
        "/developers",
        "/developer",
    )

    is_documentation_path = any(
        marker in path
        for marker in documentation_markers
    )

    if is_official_domain and (
        is_documentation_subdomain or is_documentation_path
    ):
        return {
            "source_type": "official_documentation",
            "credibility_label": "Official technical documentation",
            "credibility_level": "high",
            "peer_review_status": "not_applicable",
            **domain_assessment,
        }

    if is_official_domain:
        return {
            "source_type": "official_organization",
            "credibility_label": "Official organization or project website",
            "credibility_level": "high",
            "peer_review_status": "not_applicable",
            **domain_assessment,
        }

    if hostname.endswith(ACADEMIC_SUFFIXES):
        return {
            "source_type": "academic_institution",
            "credibility_label": (
                "Academic or educational institution domain"
            ),
            "credibility_level": "medium",
            "peer_review_status": "not_established",
            **domain_assessment,
        }

    if _domain_matches(hostname, NEWS_DOMAINS):
        return {
            "source_type": "news",
            "credibility_label": (
                "Established news or technology publisher"
            ),
            "credibility_level": "medium",
            "peer_review_status": "not_applicable",
            **domain_assessment,
        }

    if _domain_matches(hostname, {"github.com"}):
        return {
            "source_type": "code_repository",
            "credibility_label": (
                "Code hosting platform; repository owner varies"
            ),
            "credibility_level": "unverified",
            "peer_review_status": "not_applicable",
            **domain_assessment,
        }

    # -----------------------------------------------------
    # STEP 4: PAGE METADATA SIGNALS
    # -----------------------------------------------------

    doi = (
        metadata.get("citation_doi")
        or metadata.get("doi")
        or ""
    )

    journal = metadata.get(
        "citation_journal_title",
        "",
    )

    publication_type = (
        metadata.get("dc.type", "")
        or metadata.get("og:type", "")
    ).lower()

    if doi and journal:
        return {
            "source_type": "research_article_metadata",
            "credibility_label": (
                "Page provides DOI and journal metadata; "
                "publication status still requires verification"
            ),
            "credibility_level": "medium",
            "peer_review_status": "requires_verification",
            **domain_assessment,
        }

    if doi:
        return {
            "source_type": "research_content_with_doi",
            "credibility_label": (
                "DOI metadata detected; publication status not established"
            ),
            "credibility_level": "medium",
            "peer_review_status": "requires_verification",
            **domain_assessment,
        }

    if "research" in publication_type:
        return {
            "source_type": "research_content",
            "credibility_label": (
                "Page metadata identifies research content; "
                "publication status not established"
            ),
            "credibility_level": "unverified",
            "peer_review_status": "not_established",
            **domain_assessment,
        }

    # -----------------------------------------------------
    # STEP 5: BLOGS AND INDUSTRY CONTENT
    # -----------------------------------------------------

    if _domain_matches(
        hostname,
        {
            "medium.com",
            "substack.com",
            "blogspot.com",
            "wordpress.com",
        },
    ):
        return {
            "source_type": "blog",
            "credibility_label": "Blog or independent publication",
            "credibility_level": "unverified",
            "peer_review_status": "not_applicable",
            **domain_assessment,
        }

    research_markers = (
        "research",
        "whitepaper",
        "white paper",
        "benchmark",
        "technical report",
        "study",
        "survey",
        "expert report",
        "reliability framework",
    )

    if any(
        marker in normalized_title
        for marker in research_markers
    ):
        return {
            "source_type": "industry_research_report",
            "credibility_label": (
                "Research-style or industry report; "
                "methodology and claims require verification"
            ),
            "credibility_level": "unverified",
            "peer_review_status": "not_established",
            **domain_assessment,
        }

    industry_markers = (
        "ai",
        "agent",
        "technology",
        "software",
        "engineering",
    )

    if any(
        marker in normalized_title
        for marker in industry_markers
    ):
        return {
            "source_type": "industry_article",
            "credibility_label": (
                "Industry-related article; publisher not independently classified"
            ),
            "credibility_level": "unverified",
            "peer_review_status": "not_applicable",
            **domain_assessment,
        }

    return {
        "source_type": "general",
        "credibility_label": "Unclassified website",
        "credibility_level": "unverified",
        "peer_review_status": "unknown",
        **domain_assessment,
    }


# =========================================================
# CONTENT NORMALIZATION AND DUPLICATE DETECTION
# =========================================================

def _normalize_content(content):
    content = (content or "").lower()

    content = re.sub(
        r"https?://\S+",
        "",
        content,
    )

    content = re.sub(
        r"[^a-z0-9\s]",
        " ",
        content,
    )

    content = re.sub(
        r"\s+",
        " ",
        content,
    )

    return content.strip()


def _content_fingerprint(content):
    normalized = _normalize_content(content)

    return hashlib.sha256(
        normalized.encode("utf-8")
    ).hexdigest()


def _similarity(first, second):
    first_words = set(_normalize_content(first).split())
    second_words = set(_normalize_content(second).split())

    if not first_words or not second_words:
        return 0.0

    intersection = len(first_words & second_words)
    union = len(first_words | second_words)

    return intersection / union if union else 0.0


def _mark_duplicates(sources):
    """Mark duplicate URLs and highly similar source content."""

    seen_urls = {}
    accepted_content = []

    for index, source in enumerate(sources, start=1):

        source["duplicate"] = False
        source["duplicate_of"] = None

        normalized_url = _normalize_url(source["url"])

        if normalized_url in seen_urls:
            source["duplicate"] = True
            source["duplicate_of"] = seen_urls[normalized_url]
            continue

        seen_urls[normalized_url] = index

        fingerprint = _content_fingerprint(
            source.get("content", "")
        )

        source["content_fingerprint"] = fingerprint

        duplicate_match = None

        for previous_index, previous_content in accepted_content:

            if fingerprint == _content_fingerprint(previous_content):
                duplicate_match = previous_index
                break

            if _similarity(
                source.get("content", ""),
                previous_content,
            ) >= 0.85:
                duplicate_match = previous_index
                break

        if duplicate_match is not None:
            source["duplicate"] = True
            source["duplicate_of"] = duplicate_match
        else:
            accepted_content.append((
                index,
                source.get("content", ""),
            ))


# =========================================================
# SCHOLARLY CANDIDATE SELECTION
# =========================================================

def _is_scholarly_candidate(source):
    """
    Select sources for bibliographic verification.

    Unofficial mirrors cannot establish scholarly identity by themselves.
    A mirror with DOI metadata may still be checked against authoritative
    bibliographic providers.
    """

    if source.get("is_unofficial_mirror"):
        metadata = source.get("page_metadata", {}) or {}

        doi = (
            metadata.get("citation_doi")
            or metadata.get("doi")
            or ""
        )

        return bool(str(doi).strip())

    if source.get("source_type") == "non_canonical_scholarly_host":
        metadata = source.get("page_metadata", {}) or {}

        doi = (
            metadata.get("citation_doi")
            or metadata.get("doi")
            or ""
        )

        return bool(str(doi).strip())

    source_type = source.get("source_type", "")
    metadata = source.get("page_metadata", {}) or {}

    doi = (
        metadata.get("citation_doi")
        or metadata.get("doi")
        or ""
    )

    journal = (
        metadata.get("citation_journal_title")
        or ""
    )

    has_doi = bool(str(doi).strip())

    if source_type in SCHOLARLY_SOURCE_TYPES:
        return True

    if source_type == "research_content_with_doi" and has_doi:
        return True

    if has_doi and str(journal).strip():
        return True

    return False


# =========================================================
# PUBLICATION VENUE CANDIDATE VALIDATION
# =========================================================

def _get_verified_venue_candidate(verification):
    """
    Extract a venue hint only from a sufficiently matching OpenAlex record.

    OpenAlex metadata guides the official-domain search.
    It is not treated as proof of publication or peer review.
    """

    if not isinstance(verification, dict):
        return None

    allowed_statuses = {
        "metadata_match",
        "partial_metadata",
        "openalex_identifier_match",
    }

    if verification.get("verification_status") not in allowed_statuses:
        return None

    openalex = verification.get("openalex")

    if not isinstance(openalex, dict):
        return None

    title_similarity = openalex.get("title_similarity")

    if not isinstance(title_similarity, (int, float)):
        return None

    if title_similarity < MIN_VERIFIED_TITLE_SIMILARITY:
        return None

    if openalex.get("is_retracted") is True:
        return None

    venue = openalex.get("journal")

    source_type = (
        openalex.get("source_type") or ""
    ).lower()

    publication_type = (
        openalex.get("publication_type") or ""
    ).lower()

    if not isinstance(venue, str) or not venue.strip():
        return None

    if source_type not in {"conference", "journal"}:
        return None

    if publication_type not in {
        "conference-paper",
        "journal-article",
    }:
        return None

    return {
        "title": openalex.get("title"),
        "doi": openalex.get("doi"),
        "venue": venue.strip(),
        "publication_type": publication_type,
        "source_type": source_type,
        "publication_year": openalex.get("publication_year"),
    }


# =========================================================
# SCHOLARLY TITLE RECOVERY
# =========================================================

def _recover_verified_scholarly_title(source, verification):
    """
    Recover a missing, generic, or URL-like source title.

    Prefer the canonical bibliographic record. OpenAlex is only
    used as a fallback when its title and identifier evidence match.
    Meaningful search-result titles are never overwritten.
    """

    current_title = (
        source.get("title") or ""
    ).strip()

    unusable_title = (
        not current_title
        or current_title.lower() in {
            "untitled source",
            "untitled webpage",
            "untitled",
        }
        or bool(
            re.match(
                r"^https?://",
                current_title,
                re.IGNORECASE,
            )
        )
    )

    if not unusable_title:
        return False

    if not isinstance(verification, dict):
        return False

    allowed_statuses = {
        "metadata_match",
        "partial_metadata",
        "openalex_identifier_match",
    }

    if verification.get("verification_status") not in allowed_statuses:
        return False

    candidates = []

    canonical_record = verification.get("canonical_record")

    if isinstance(canonical_record, dict):
        canonical_title = canonical_record.get("title")

        if isinstance(canonical_title, str):
            candidates.append(canonical_title)

    openalex_record = verification.get("openalex")

    if isinstance(openalex_record, dict):
        openalex_title = openalex_record.get("title")
        title_similarity = openalex_record.get("title_similarity")

        metadata = source.get("page_metadata", {}) or {}

        source_doi = (
            metadata.get("citation_doi")
            or metadata.get("doi")
        )

        openalex_doi = openalex_record.get("doi")

        doi_matches = (
            bool(source_doi)
            and bool(openalex_doi)
            and _normalize_doi(source_doi)
            == _normalize_doi(openalex_doi)
        )

        identifier_match = (
            verification.get("verification_status")
            == "openalex_identifier_match"
        )

        sufficiently_similar = (
            isinstance(title_similarity, (int, float))
            and title_similarity >= MIN_VERIFIED_TITLE_SIMILARITY
        )

        if (
            isinstance(openalex_title, str)
            and (
                identifier_match
                or doi_matches
                or sufficiently_similar
            )
        ):
            candidates.append(openalex_title)

    for candidate in candidates:

        if not isinstance(candidate, str):
            continue

        candidate = candidate.strip()

        if not candidate:
            continue

        if candidate.lower() in {
            "untitled",
            "untitled source",
            "untitled webpage",
        }:
            continue

        if re.match(
            r"^https?://",
            candidate,
            re.IGNORECASE,
        ):
            continue

        source["original_search_title"] = current_title
        source["title"] = candidate

        return True

    return False


# =========================================================
# PUBLICATION IDENTITY AND DEDUPLICATION
# =========================================================

def _normalize_doi(doi):
    """Normalize DOI values for reliable publication identity matching."""

    if not doi:
        return ""

    normalized = str(doi).strip().lower()

    normalized = re.sub(
        r"^(https?://)?(dx\.)?doi\.org/",
        "",
        normalized,
    )

    normalized = normalized.replace(" ", "")

    return normalized.rstrip(".,;)")


def _normalize_publication_title(title):
    """Normalize paper titles while retaining meaningful words."""

    normalized = (title or "").lower().strip()

    normalized = re.sub(
        r"[^a-z0-9\s]",
        " ",
        normalized,
    )

    normalized = re.sub(
        r"\s+",
        " ",
        normalized,
    )

    return normalized.strip()


def _publication_identity_key(candidate):
    """
    Generate a stable key for venue verification caching.

    DOI takes priority because it is a stronger publication identifier.
    Normalized title is used when DOI is unavailable.
    """

    doi = _normalize_doi(candidate.get("doi"))

    if doi:
        return f"doi:{doi}"

    title = _normalize_publication_title(
        candidate.get("title")
    )

    if title:
        return f"title:{title}"

    return None


# =========================================================
# SCHOLARLY AND VENUE VERIFICATION
# =========================================================

def _verify_scholarly_sources(sources):
    """
    Run bibliographic verification and independent official-domain
    venue discovery.

    Venue verification is deduplicated by DOI or normalized title.
    Peer review is never inferred from venue matching alone.
    """

    verified_count = 0
    conflicting_count = 0

    venue_verification_count = 0
    venue_search_match_count = 0
    official_page_verification_count = 0

    venue_result_cache = {}

    for source in sources:

        source["scholarly_verification"] = None
        source["publication_venue_verification"] = None

        source["scholarly_peer_review_status"] = (
            "not_established"
        )

        source["publication_venue_verification_note"] = None

        if source.get("duplicate"):
            continue

        if not _is_scholarly_candidate(source):
            continue

        if verified_count >= MAX_SCHOLARLY_VERIFICATIONS:
            source["scholarly_verification_note"] = (
                "Scholarly verification limit reached for this research request."
            )
            continue

        title = (source.get("title") or "").strip()

        if not title or title == "Untitled source":
            continue

        metadata = source.get("page_metadata", {}) or {}

        doi = (
            metadata.get("citation_doi")
            or metadata.get("doi")
        )

        # -------------------------------------------------
        # STEP 1: BIBLIOGRAPHIC VERIFICATION
        # -------------------------------------------------

        try:
            result = verify_scholarly_work(
                title=title,
                doi=doi,
            )

            if not isinstance(result, dict):
                result = {
                    "verification_status": "invalid_response",
                    "peer_review_status": "not_established",
                    "warnings": [
                        "Scholarly verification returned an invalid response."
                    ],
                }

            source["scholarly_verification"] = result

            source["scholarly_peer_review_status"] = (
                result.get("peer_review_status")
                or "not_established"
            )

            verified_count += 1

            # Recover a title only when the original title is unusable.
            title_recovered = _recover_verified_scholarly_title(
                source,
                result,
            )

            if title_recovered:
                logger.info(
                    "Recovered scholarly title: %s",
                    source["title"],
                )

            if result.get("verification_status") in {
                "conflicting_metadata",
                "provider_mismatch",
            }:
                conflicting_count += 1

        except Exception:
            logger.exception(
                "Scholarly verification failed for: %s",
                title,
            )

            source["scholarly_verification"] = {
                "verification_status": "verification_unavailable",
                "peer_review_status": "not_established",
                "warnings": [
                    "Scholarly metadata verification could not be completed."
                ],
            }

            source["scholarly_peer_review_status"] = (
                "not_established"
            )

            verified_count += 1
            continue

        # -------------------------------------------------
        # STEP 2: VALIDATE THE OPENALEX VENUE HINT
        # -------------------------------------------------

        venue_candidate = _get_verified_venue_candidate(
            result
        )

        if not venue_candidate:
            source["publication_venue_verification_note"] = (
                "No sufficiently matching OpenAlex conference or "
                "journal record was available for venue verification."
            )
            continue

        # -------------------------------------------------
        # STEP 3: IDENTIFY THE PUBLICATION
        # -------------------------------------------------

        identity_key = _publication_identity_key(
            venue_candidate
        )

        if not identity_key:
            source["publication_venue_verification_note"] = (
                "A stable DOI or paper title was unavailable. "
                "Venue verification was skipped."
            )
            continue

        # -------------------------------------------------
        # STEP 4: REUSE AN EXISTING VENUE RESULT
        # -------------------------------------------------

        if identity_key in venue_result_cache:

            source["publication_venue_verification"] = (
                copy.deepcopy(
                    venue_result_cache[identity_key]
                )
            )

            source["publication_venue_verification_note"] = (
                "Venue verification result reused from another "
                "source identifying the same publication."
            )

            continue

        # -------------------------------------------------
        # STEP 5: ENFORCE THE UNIQUE VENUE SEARCH LIMIT
        # -------------------------------------------------

        if (
            venue_verification_count
            >= MAX_PUBLICATION_VENUE_VERIFICATIONS
        ):
            source["publication_venue_verification_note"] = (
                "Publication venue verification limit reached "
                "for this research request."
            )
            continue

        # -------------------------------------------------
        # STEP 6: OFFICIAL-DOMAIN VENUE SEARCH
        # -------------------------------------------------

        try:
            venue_result = verify_publication_venue(
                title=venue_candidate["title"] or source.get("title") or title,
                doi=venue_candidate["doi"],
                venue_hint=venue_candidate["venue"],
            )

            if not isinstance(venue_result, dict):
                venue_result = {
                    "venue_verification_status": "invalid_response",
                    "venue": venue_candidate["venue"],
                    "official_record_found": False,
                    "peer_review_status": "not_established",
                    "evidence": [],
                    "warnings": [
                        "The venue verification service returned an invalid response."
                    ],
                }

            venue_verification_count += 1

            venue_result_cache[identity_key] = (
                copy.deepcopy(venue_result)
            )

            source["publication_venue_verification"] = (
                copy.deepcopy(venue_result)
            )

            status = venue_result.get(
                "venue_verification_status"
            )

            if status == "official_domain_search_match":
                venue_search_match_count += 1

            if status == "official_page_verified":
                official_page_verification_count += 1

        except Exception:
            logger.exception(
                "Publication venue verification failed for: %s",
                title,
            )

            venue_result = {
                "venue_verification_status": "verification_unavailable",
                "venue": venue_candidate["venue"],
                "official_record_found": False,
                "official_page_inspected": False,
                "peer_review_status": "not_established",
                "evidence": [],
                "warnings": [
                    "Publication venue verification could not be completed."
                ],
            }

            venue_verification_count += 1

            venue_result_cache[identity_key] = (
                copy.deepcopy(venue_result)
            )

            source["publication_venue_verification"] = (
                copy.deepcopy(venue_result)
            )

    return {
        "scholarly_verifications": verified_count,
        "conflicting_scholarly_records": conflicting_count,
        "publication_venue_verifications": venue_verification_count,
        "official_domain_search_matches": venue_search_match_count,
        "official_page_verifications": official_page_verification_count,
    }


# =========================================================
# SOURCE QUALITY SCORING
# =========================================================

def assess_source_quality(source):
    """Calculate a heuristic score, not a probability of truth."""

    score = 0
    reasons = []

    if source.get("is_unofficial_mirror"):
        reasons.append(
            "Unofficial scholarly mirror; authoritative record required"
        )

    elif source.get("domain_authority") == "non_canonical_host":
        reasons.append(
            "Non-canonical scholarly host; authoritative record required"
        )

    content_length = len(source.get("content", ""))

    if source.get("extraction_status") == "success":
        score += 30
        reasons.append("Full webpage extraction succeeded")

    elif source.get("extraction_status") == "search_snippet":
        score += 10
        reasons.append("Only search-result content was available")

    if content_length >= 2000:
        score += 15
        reasons.append("Substantial readable content available")

    elif content_length >= 500:
        score += 10
        reasons.append("Moderate content available")

    elif content_length >= MIN_CONTENT_LENGTH:
        score += 5
        reasons.append("Limited content available")
    else:
        reasons.append("Insufficient extracted content")

    credibility = source.get("credibility_level")

    if credibility == "high":
        score += 25
        reasons.append(
            "Recognized official, government, or scholarly domain"
        )

    elif credibility == "medium":
        score += 15
        reasons.append("Recognized publisher or platform")

    else:
        score += 5
        reasons.append("Domain credibility is not established")

    search_score = source.get("search_score")

    if isinstance(search_score, (int, float)):
        score += round(
            max(0, min(search_score, 1)) * 15
        )
        reasons.append("Tavily relevance score considered")

    if source.get("published_date"):
        score += 5
        reasons.append("Publication date provided")

    if source.get("title") and source["title"] != "Untitled source":
        score += 5
        reasons.append("Source title available")

    if source.get("duplicate"):
        score -= 25
        reasons.append("Duplicate source detected")

    # Apply provenance penalties before final score clamping.
    if source.get("is_unofficial_mirror"):
        score -= 20

    elif source.get("domain_authority") == "non_canonical_host":
        score -= 15

    score = max(0, min(score, 100))

    if score >= 70:
        quality_label = "strong"
    elif score >= 45:
        quality_label = "moderate"
    else:
        quality_label = "weak"

    return {
        "quality_score": score,
        "quality_label": quality_label,
        "quality_reasons": reasons,
    }


# =========================================================
# RESEARCH PIPELINE
# =========================================================

def research_web(
    query,
    max_results=5,
    search_depth="basic",
):
    """
    Search, extract, classify, deduplicate, verify scholarly
    records, verify publication venues, and score sources.
    """

    search_result = search_web(
        query=query,
        max_results=max_results,
        search_depth=search_depth,
    )

    research_sources = []

    for result in search_result.get("results", []):

        url = result.get("url")

        if not url or not _is_public_url(url):
            continue

        webpage = extract_webpage(url)

        if webpage:
            source = webpage
        else:
            snippet = result.get("content", "")

            source = {
                "title": result.get("title", "Untitled source"),
                "url": url,
                "canonical_url": None,
                "content": snippet,
                "page_metadata": {},
                "extraction_status": (
                    "search_snippet" if snippet else "failed"
                ),
            }

        source["search_score"] = result.get("score")
        source["published_date"] = result.get("published_date")

        page_metadata = source.get("page_metadata", {})

        classification_url = (
            source.get("url")
            or url
        )

        source.update(
            classify_source(
                classification_url,
                source.get("title", ""),
                page_metadata,
            )
        )

        research_sources.append(source)

    # -----------------------------------------------------
    # STEP 1: DUPLICATE DETECTION
    # -----------------------------------------------------

    _mark_duplicates(research_sources)

    # -----------------------------------------------------
    # STEP 2: SCHOLARLY + PUBLICATION VENUE VERIFICATION
    # -----------------------------------------------------

    scholarly_summary = _verify_scholarly_sources(
        research_sources
    )

    # -----------------------------------------------------
    # STEP 3: SOURCE QUALITY
    # -----------------------------------------------------

    for source in research_sources:
        source.update(
            assess_source_quality(source)
        )

    # -----------------------------------------------------
    # STEP 4: WARNINGS AND SUMMARY
    # -----------------------------------------------------

    warnings = []

    if not research_sources:
        warnings.append("No usable web sources were retrieved.")

    snippet_count = sum(
        1 for source in research_sources
        if source["extraction_status"] == "search_snippet"
    )

    failed_count = sum(
        1 for source in research_sources
        if source["extraction_status"] == "failed"
    )

    duplicate_count = sum(
        1 for source in research_sources
        if source["duplicate"]
    )

    weak_count = sum(
        1 for source in research_sources
        if source["quality_label"] == "weak"
    )

    mirror_count = sum(
        1 for source in research_sources
        if source.get("is_unofficial_mirror")
    )

    non_canonical_count = sum(
        1 for source in research_sources
        if source.get("domain_authority") == "non_canonical_host"
    )

    authoritative_domain_count = sum(
        1 for source in research_sources
        if source.get("domain_authority") in {
            "authoritative_repository",
            "recognized_preprint_repository",
            "recognized_publisher_domain",
        }
    )

    if snippet_count:
        warnings.append(
            f"{snippet_count} source(s) used search snippets "
            "because full webpage extraction was unsuccessful."
        )

    if failed_count:
        warnings.append(
            f"{failed_count} source(s) had no usable extracted content."
        )

    if duplicate_count:
        warnings.append(
            f"{duplicate_count} duplicate source(s) detected."
        )

    if mirror_count:
        warnings.append(
            f"{mirror_count} unofficial scholarly mirror(s) detected. "
            "These sources are secondary evidence and must not independently "
            "establish scholarly publication or peer-review status."
        )

    if non_canonical_count:
        warnings.append(
            f"{non_canonical_count} non-canonical scholarly host(s) detected. "
            "Verify their records against the authoritative repository."
        )

    if weak_count:
        warnings.append(
            f"{weak_count} source(s) received a weak quality assessment."
        )

    if scholarly_summary["conflicting_scholarly_records"]:
        warnings.append(
            f"{scholarly_summary['conflicting_scholarly_records']} "
            "scholarly candidate(s) had conflicting bibliographic "
            "metadata. Do not treat those records as the same "
            "verified publication."
        )

    if scholarly_summary["publication_venue_verifications"]:
        warnings.append(
            "Publication venue searches were performed separately "
            "from scholarly metadata verification. Official-domain "
            "search matches and official-page inspections do not "
            "independently establish peer review."
        )

    unique_sources = [
        source
        for source in research_sources
        if not source["duplicate"] and source["content"]
    ]

    if len(unique_sources) < 2 and research_sources:
        warnings.append(
            "Research has limited independent source coverage."
        )

    # -----------------------------------------------------
    # STEP 5: FINAL RESULT
    # -----------------------------------------------------

    return {
        "query": query,
        "provider": "Tavily",
        "total_sources": len(research_sources),
        "unique_sources": len(unique_sources),
        "sources": research_sources,
        "warnings": warnings,

        "scholarly_verifications": (
            scholarly_summary["scholarly_verifications"]
        ),

        "conflicting_scholarly_records": (
            scholarly_summary["conflicting_scholarly_records"]
        ),

        "publication_venue_verifications": (
            scholarly_summary["publication_venue_verifications"]
        ),

        "official_domain_search_matches": (
            scholarly_summary["official_domain_search_matches"]
        ),

        "official_page_verifications": (
            scholarly_summary["official_page_verifications"]
        ),

        "scholarly_source_identity_summary": {
            "unofficial_mirrors": mirror_count,
            "non_canonical_hosts": non_canonical_count,
            "authoritative_scholarly_domains": authoritative_domain_count,
        },

        "source_quality_summary": {
            "strong": sum(
                1 for source in research_sources
                if source["quality_label"] == "strong"
            ),
            "moderate": sum(
                1 for source in research_sources
                if source["quality_label"] == "moderate"
            ),
            "weak": weak_count,
            "duplicates": duplicate_count,
            "snippet_only": snippet_count,
            "failed": failed_count,
        },
    }