from enum import StrEnum


# Legacy plugin mapping vocabularies. These classification dimensions are not
# part of the current openCost profile; they remain until the FOLIO mapper is
# rewritten for the publication/contract contract.
class ResourceType(StrEnum):
    BOOK = "book"
    JOURNAL = "journal"
    DATABASE = "database"
    AGGREGATOR = "aggregator"
    AV_MEDIUM = "av-medium"
    NEWSPAPER = "newspaper"
    LOOSE_LEAF = "loose-leaf"
    MICROFORM = "microform"
    CONSUMABLE = "consumable"
    SERVICE = "service"
    OTHER = "other"


class Scope(StrEnum):
    LOCAL = "local"
    CONSORTIAL = "consortial"


class PublicationCostType(StrEnum):
    GOLD_OA = "gold-oa"
    VAT = "vat"
    COLOUR_CHARGE = "colour charge"
    COVER_CHARGE = "cover charge"
    HYBRID_OA = "hybrid-oa"
    OTHER = "other"
    PAGE_CHARGE = "page charge"
    PERMISSION = "permission"
    PUBLICATION_CHARGE = "publication charge"
    REPRINT = "reprint"
    SUBMISSION_FEE = "submission fee"
    PAYMENT_FEE = "payment fee"


class ContractCostType(StrEnum):
    PUBLISH = "publish"
    READ = "read"
    PUBLISH_AND_READ = "publish and read"
    SERVICE_FEE = "service fee"
    VAT = "vat"


class PublicationPrimaryIdType(StrEnum):
    DOI = "doi"
    HANDLE = "handle"
    URN = "urn"
    ISBN = "isbn"
    ARXIV = "arxiv"
    ARK = "ark"


class PublicationSecondaryIdType(StrEnum):
    DOI = "doi"
    HANDLE = "handle"
    URN = "urn"
    ISBN = "isbn"
    PMID = "pmid"
    PMC = "pmc"
    ARXIV = "arxiv"
    OAI = "oai"
    LOCAL = "local"
    ARK = "ark"
    PURL = "purl"


class ContractPrimaryIdType(StrEnum):
    ESAC = "ESAC"
    OPENCOSTID = "opencostid"


class ContractSecondaryIdType(StrEnum):
    OAI = "oai"
    EZB = "ezb"
    LOCAL = "local"
    ESAC = "ESAC"
    OPENCOSTID = "opencostid"


class PaymentStatus(StrEnum):
    PAYMENT_INSTRUCTED = "payment instructed"
    PAYMENT_COMPLETED = "payment completed"
    IN_PROGRESS = "in progress"
    PROCESSING_COMPLETED = "processing completed"
    CANCELLED = "cancelled"
    INVOICE_REQUESTED = "invoice requested"


class PaymentMethod(StrEnum):
    CREDIT_CARD = "credit card"
    DEBIT_CARD = "debit card"
    PAYMENT_ON_ACCOUNT = "payment on account"
    DIRECT_DEBIT = "direct debit"
    PREPAYMENT = "prepayment"
    PREPAID_CARD = "prepaid card"
    VOUCHER = "voucher"
    BANK_TRANSFER = "bank transfer"


class PublicationPaymentModel(StrEnum):
    ARTICLE_BASED = "article-based"
    CONTRACT_BASED = "contract-based"


class ContractPaymentModel(StrEnum):
    DEPOSIT = "deposit"
    OFFSETTING = "offsetting"
    TOKEN = "token"
    FLAT_RATE = "flat rate"
    LUMP_SUM = "lump sum"
    ADVANCE_PAYMENT = "advance payment"


class InstitutionNameType(StrEnum):
    FULL = "full"
    SHORT = "short"


class InstitutionIdType(StrEnum):
    ROR = "ror"
    ISNI = "isni"
    RINGGOLD = "ringgold"
