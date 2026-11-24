from enum import StrEnum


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


class Medium(StrEnum):
    PRINT = "print"
    ELECTRONIC = "electronic"
    PRINT_AND_ELECTRONIC = "print and electronic"
    OTHER = "other"


class Scope(StrEnum):
    LOCAL = "local"
    CONSORTIAL = "consortial"


class IdentifierType(StrEnum):
    ISBN = "isbn"
    ISSN = "issn"
    EZB = "ezb"
    DOI = "doi"
    LOCAL = "local"
    OTHER = "other"


class CostType(StrEnum):
    ONE_OFF_PURCHASE = "one-off purchase"
    SINGLE_LICENSE = "single license"
    PACKAGE_PURCHASE = "package purchase"
    PACKAGE_LICENSE = "package license"
    SUBSCRIPTION = "subscription"
    PAY_PER_VIEW = "pay-per-view"
    PLEDGE = "pledge"
    PERSONAL_LICENSE = "personal license"
    SERVICE_FEE = "service fee"
    LUMP_SUM = "lump sum"
    OTHER = "other"


class InstitutionNameType(StrEnum):
    FULL = "full"
    SHORT = "short"


class InstitutionIdType(StrEnum):
    ROR = "ror"
    ISNI = "isni"
    RINGGOLD = "ringgold"
