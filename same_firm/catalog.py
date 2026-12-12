"""Player-visible evidence only; benchmark labels live in a separate file."""

from dataclasses import dataclass
from typing import Tuple


SAME = "same"
SEPARATE = "separate"
ABSTAIN = "abstain"
DECISIONS = {
    SAME: "Same legal entity",
    SEPARATE: "Keep separate",
    ABSTAIN: "Not enough evidence",
}
REASONS = (
    "Matching legal identifier",
    "Distinct legal identifiers",
    "Related but distinct entities",
    "Evidence missing or conflicting",
    "Documented name change",
)
CATALOG_VERSION = "fictional-v1"


@dataclass(frozen=True)
class Record:
    name: str
    registry: str
    domain: str
    kind: str


@dataclass(frozen=True)
class Pair:
    pair_id: str
    left: Record
    right: Record
    clues: Tuple[str, ...]


TUTORIAL = Pair(
    "practice",
    Record("Aster Vale Finance Ltd", "DEMO-AV-101", "aster-vale.example", "Limited company"),
    Record("Aster Vale Financial Ltd", "DEMO-AV-101", "aster-vale.example", "Limited company"),
    ("Fictional registry notice: on 1 June 2025, Aster Vale Finance Ltd changed its legal name to Aster Vale Financial Ltd. Incorporation and registration number were retained.",),
)
TUTORIAL_EXPLANATION = (
    "Same legal entity. The fictional registry explicitly confirms continuity through "
    "the name change. A shared name, address or domain alone would not establish this. "
    "This practice decision is unscored."
)


PAIRS = {
    pair.pair_id: pair
    for pair in (
        Pair(
            "p-7c12",
            Record("Lumen Orchard Credit Ltd", "DEMO-LO-211", "lumen-orchard.example", "Limited company"),
            Record("Lumen Orchard Lending Ltd", "DEMO-LO-211", "lumen-orchard.example", "Limited company"),
            ("Fictional registry name-change certificate: Credit Ltd became Lending Ltd on 3 March 2025. The legal person and incorporation record continue unchanged.",),
        ),
        Pair(
            "p-a834",
            Record("Copper Finch Asset Services Limited", "DEMO-CF-312", "copper-finch.example", "Limited company"),
            Record("Copper Finch Asset Services Ltd", "DEMO-CF-312", "copper-finch.example", "Limited company"),
            ("Fictional registry extracts from the same jurisdiction and register have the identical registration number and incorporation date. The second directory abbreviates Limited to Ltd.",),
        ),
        Pair(
            "p-910b",
            Record("Tern Meadow Payments Ltd", "DEMO-TM-413", "tern-meadow.example", "Limited company"),
            Record("Tern Meadow Pay Ltd", "DEMO-TM-413", "tern-meadow-pay.example", "Limited company"),
            ("Fictional registry continuity certificate confirms a legal name change and website move on 9 September 2025, with no new incorporation.",),
        ),
        Pair(
            "p-f237",
            Record("Velvet Brook Treasury Ltd", "DEMO-VB-514", "velvet-brook.example", "Limited company"),
            Record("Velvet Brook Treasury Ltd — East Office", "DEMO-VB-514", "velvet-brook.example", "Unincorporated branch office"),
            ("Fictional registry branch schedule: East Office is an unincorporated office of Velvet Brook Treasury Ltd, with no separate legal personality or registration. The suffix is an office label.",),
        ),
        Pair(
            "p-4de1",
            Record("Sable Wren Capital Ltd", "DEMO-SW-615", "sable-wren.example", "Limited company"),
            Record("Sable Wren Capital Ltd", "DEMO-SW-616", "sablewren.example", "Limited company"),
            ("Fictional registry extracts from the same register list distinct active incorporations, distinct directors and different incorporation dates. No continuity or name-change record connects them.",),
        ),
        Pair(
            "p-b608",
            Record("Morrow Lantern Fund I LP", "DEMO-ML-717", "morrow-lantern.example", "Limited partnership"),
            Record("Morrow Lantern Management Ltd", "DEMO-ML-718", "morrow-lantern.example", "Limited company"),
            ("Fictional fund agreement identifies the LP as a separately registered fund and the company as its investment manager. They share an office and website.",),
        ),
        Pair(
            "p-26ef",
            Record("Juniper Kite Holdings Ltd", "DEMO-JK-819", "juniper-kite.example", "Holding company"),
            Record("Juniper Kite Finance Ltd", "DEMO-JK-820", "juniper-kite.example", "Finance subsidiary"),
            ("Fictional annual report identifies Holdings as 100% owner of Finance. Registry extracts confirm two separately incorporated active legal persons.",),
        ),
        Pair(
            "p-d459",
            Record("Amber Otter Credit Ltd", "DEMO-AO-921", "amber-otter.example", "Limited company"),
            Record("Amber Otter Receivables SPV Ltd", "DEMO-AO-922", "amber-otter.example", "Special purpose company"),
            ("Fictional transaction document identifies a separately incorporated receivables purchaser and its originating lender. Distinct registry records remain active after the asset transfer.",),
        ),
        Pair(
            "p-e731",
            Record("Cedar Kestrel Capital", "Unavailable", "cedar-kestrel.example", "Directory entry; legal form unknown"),
            Record("Cedar Kestrel Capital", "Unavailable", "cedarkestrel.example", "Directory entry; legal form unknown"),
            ("Two incomplete fictional directories show similar names. Neither provides an authoritative identifier or relationship record.",),
        ),
        Pair(
            "p-086a",
            Record("Ivory Heron Credit Ltd", "DEMO-IH-1031 (unverified)", "ivory-heron.example", "Limited company"),
            Record("Ivory Heron Finance Ltd", "DEMO-IH-1032 (unverified)", "ivory-heron.example", "Limited company"),
            ("A fictional press clipping says 'credit business acquired'. No registry or legal transaction document confirms whether this was a share purchase, asset transfer or legal merger.",),
        ),
        Pair(
            "p-5bd2",
            Record("Opal Reed Partners", "DEMO-OR-1141 (directory only)", "opal-reed.example", "Legal form unknown"),
            Record("Opal Reed Partners LP", "DEMO-OR-1141 (directory only)", "opal-reed.example", "Limited partnership (directory only)"),
            ("Two fictional directory copies repeat the same identifier, but one flags it as possibly copied from a manager record. No original registry extract is available.",),
        ),
        Pair(
            "p-c94f",
            Record("Willow Comet Fund II LP", "Unavailable", "willow-comet.example", "Limited partnership"),
            Record("Willow Comet Fund II — Class A", "Unavailable", "willow-comet.example", "Share class or separate vehicle; unverified"),
            ("A fictional factsheet mentions Class A but omits the legal structure and registration details. It does not establish whether the class is part of the same legal person or a separate vehicle.",),
        ),
        Pair(
            "p-8a63",
            Record("Pearl Badger Lending Ltd", "DEMO-PB-1201", "pearl-badger.example", "Limited company"),
            Record("Pearl Badger Finance Ltd", "Unavailable", "pearl-badger.example", "Limited company"),
            ("A fictional branding memo says 'our new name'. It does not identify the legal registrant or say whether a new company took over the business.",),
        ),
        Pair(
            "p-3f19",
            Record("Indigo Lark Capital Ltd", "DEMO-IL-1202", "indigo-lark.example", "Limited company"),
            Record("Indigo Lark Capital Ltd", "Unavailable", "indigolark.example", "Limited company"),
            ("Fictional directory entries share a name but show different offices. No original registration evidence is available for the second entry.",),
        ),
        Pair(
            "p-91d6",
            Record("Moss Harbor Fund LP", "DEMO-MH-1203", "moss-harbor.example", "Limited partnership"),
            Record("Moss Harbor Partners", "Unavailable", "moss-harbor.example", "Legal form unknown"),
            ("A fictional brochure uses 'Partners' for both the team and the fund. It omits the manager's legal name and registration details.",),
        ),
        Pair(
            "p-62ca",
            Record("Silver Plover Holdings Ltd", "DEMO-SP-1204", "silver-plover.example", "Holding company"),
            Record("Silver Plover Credit", "Unavailable", "silver-plover.example", "Division or subsidiary; unverified"),
            ("A fictional group chart puts Credit under Holdings, without stating whether Credit is a division or a separately incorporated subsidiary.",),
        ),
        Pair(
            "p-4ab7",
            Record("Coral Fox Treasury Ltd", "DEMO-CF-1205", "coral-fox.example", "Limited company"),
            Record("Coral Fox Treasury — West", "Unavailable", "coral-fox.example", "Branch or subsidiary; unverified"),
            ("A fictional office list uses 'West' as a regional label. No branch schedule or incorporation extract is provided.",),
        ),
        Pair(
            "p-e108",
            Record("Azure Acorn Securities Ltd", "DEMO-AA-1206 (old extract)", "azure-acorn.example", "Limited company"),
            Record("Azure Acorn Markets Ltd", "DEMO-AA-1207 (directory only)", "azure-acorn.example", "Limited company"),
            ("A fictional newsletter calls Markets a successor. The evidence does not explain whether succession means a name change, asset purchase or new incorporation.",),
        ),
        Pair(
            "p-29c5",
            Record("Ochre Crane Fund III LP", "Unavailable", "ochre-crane.example", "Limited partnership"),
            Record("Ochre Crane Fund III Feeder", "Unavailable", "ochre-crane.example", "Vehicle or product label; unverified"),
            ("A fictional investor summary labels a product 'Feeder', but includes no constitutive documents or legal identifiers.",),
        ),
        Pair(
            "p-0d82",
            Record("Beryl Otter Payments Ltd", "DEMO-BO-1208 (directory only)", "beryl-otter.example", "Limited company"),
            Record("Beryl Otter Pay Ltd", "DEMO-BO-1208 (directory only)", "beryl-otter-pay.example", "Limited company"),
            ("Two fictional directories may share a source. The repeated identifier has not been checked against a registry, and an editor flags a possible transcription error.",),
        ),
        Pair(
            "p-7f41",
            Record("Plum Falcon Capital Ltd", "DEMO-PF-1209", "plum-falcon.example", "Limited company"),
            Record("Plum Falcon Capital Services", "Unavailable", "plum-falcon.example", "Trading name or company; unverified"),
            ("A fictional invoice footer mentions Services without an identifier. No document connects that label to the registered company.",),
        ),
        Pair(
            "p-b92e",
            Record("Amber Spruce Advisors Ltd", "DEMO-AS-1210", "amber-spruce.example", "Limited company"),
            Record("Amber Spruce Advisors LLC", "Unavailable", "amber-spruce.example", "Limited liability company"),
            ("A fictional relocation announcement names both forms. No registry document confirms whether this is a legal conversion with continuity or a separate incorporation.",),
        ),
        Pair(
            "p-c135",
            Record("Topaz Quail Finance Ltd", "DEMO-TQ-1211", "topaz-quail.example", "Limited company"),
            Record("Topaz Quail Finance Holdings Ltd", "Unavailable", "topaz-quail.example", "Holding company"),
            ("A fictional restructuring note mentions a holding structure but omits the post-restructuring registration chart and legal continuity details.",),
        ),
        Pair(
            "p-568d",
            Record("Fern Ibis Opportunities LP", "Unavailable", "fern-ibis.example", "Limited partnership"),
            Record("Fern Ibis Opportunities Series B", "Unavailable", "fern-ibis.example", "Series; legal status unknown"),
            ("A fictional factsheet lists Series B without explaining whether it is a separate legal person or a unit class in the partnership.",),
        ),
    )
}
