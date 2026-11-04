"""Conservative, deterministic validation; never echo rejected free text."""
import re
import unicodedata

FORBIDDEN = re.compile(
    r'[<>@]|&(?:[a-z]+|#\d+|#x[0-9a-f]+);|%[0-9a-f]{2}'
    r'|https?://|www\.|mailto:'
    r'|[-+]?\d{1,3}[.,]\d{2,}'
    r'|(?:\+?\d[\s().-]*){7,}'
    r'|\b[0-9a-f]{12,}\b'
    r'|\b[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}\b'
    r'|\b(?:meu nome|me chamo|my name|sou o|sou a)\b'
    r'|\b(?:nome|name|email|e-mail|telefone|phone|whatsapp|cpf|rg|imei|imsi|device.?id|android.?id|latitude|longitude|lat|lon|h3)\s*[:=]',
    re.IGNORECASE,
)
PERSON_NAME = re.compile(r'\b[A-ZÀ-Ý][a-zà-ÿ]+(?:\s+(?:da|de|do|das|dos))?\s+[A-ZÀ-Ý][a-zà-ÿ]+\b')


def normalize_comment(value):
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError('INVALID_FEEDBACK')
    value = unicodedata.normalize('NFKC', value).strip()
    if not value:
        return None
    if len(value) > 500 or any(unicodedata.category(c).startswith('C') and c not in '\n\r\t' for c in value):
        raise ValueError('INVALID_FEEDBACK')
    candidate = value
    # Product names are not personal names. This heuristic is deliberately limited.
    names = candidate.replace('Cuidado Aí', '').replace('Google Maps', '')
    if FORBIDDEN.search(candidate) or PERSON_NAME.search(names):
        raise ValueError('INVALID_FEEDBACK')
    return value


POSITIVE_REASONS = frozenset({'EASY_TO_UNDERSTAND', 'GUIDANCE_USEFUL', 'MAP_HELPFUL',
                              'ENOUGH_DETAIL', 'HELPED_DECISION', 'OTHER'})
NEGATIVE_REASONS = frozenset({'DID_NOT_UNDERSTAND', 'DATA_SEEMS_WRONG', 'WANTED_MORE_DETAIL',
                              'MAP_NOT_HELPFUL', 'GUIDANCE_NOT_USEFUL', 'OTHER'})
FEEDBACK_REASONS_VERSION = '2.0.0'
LEGACY_REASONS = frozenset({'NOT_UNDERSTOOD', 'INCORRECT_DATA', 'MORE_DETAILS',
                          'MAP_UNHELPFUL', 'USEFUL', 'OTHER'})


def valid_reason(helpful, reason, taxonomy_version=None):
    if type(helpful) is not bool:
        return False
    if taxonomy_version is not None and (type(taxonomy_version) is not int or taxonomy_version not in (1, 2)):
        return False
    allowed = POSITIVE_REASONS if helpful else NEGATIVE_REASONS
    if taxonomy_version == 1:
        allowed = LEGACY_REASONS
    elif taxonomy_version is None:
        allowed = allowed | LEGACY_REASONS
    return reason is None or (isinstance(reason, str) and reason in allowed)


def infer_taxonomy(reason):
    """Missing wire version: exclusive v2 codes imply v2; shared/legacy imply v1."""
    return 2 if reason in (POSITIVE_REASONS | NEGATIVE_REASONS) - LEGACY_REASONS else 1

